#!/usr/bin/env python3
"""
ihu_sniff.py — passive capture of the car's network traffic, laptop-side.

This is useful now because the unit joined OUR AP (docs/updates/ihu-inplace-access.md
Q1 pass 3): its LAN route and its DNS server are this laptop, so what the Software
Center asks for passes through this interface. Empty capture = the unit used its
own LTE path instead, which is a finding too.

Read-only. tcpdump listens; nothing is sent to the car, nothing is written to it.
Captures land in artifacts/captures/.

`capture` runs tcpdump, which writes classic .pcap — the format the built-in
reader below parses (tshark writes pcapng by default, so it is not used here).
Analysis also has a built-in pcap reader: it pulls src/dst IPs from each packet's
IPv4 header, tries the DHCP codec from hotspot_host.py on UDP payloads, and
walks DNS question labels. UDP packets in IPv4 carry no port field, so protocol
identity is inferred from payload shape — the decoded strings are the evidence,
not the classification.

Commands:
    plan     print the tcpdump command, no privileges
    capture  record + stream live (needs sudo)
    parse    analyse a pcap (no privileges, stdlib only)
"""

import argparse
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPDIR = os.path.join(REPO, "artifacts", "captures")
IFACE = "wlp195s0"
AP_ADDR = "10.42.0.1"          # NM's hotspot default; override with --ap

# Classic pcap wire format (read_pcap).
PCAP_HEADER_LEN = 24           # global header size
PCAP_RECORD_LEN = 16           # per-packet record header size
PCAP_MAGIC_USEC = 0xA1B2C3D4   # microsecond timestamps, big-endian fields
PCAP_MAGIC_USEC_SWAPPED = 0xD4C3B2A1  # byte-swapped: little-endian fields
PCAP_MAGIC_NSEC_A = 0xA1B2     # 0xA1B23CEF >> 16 — nanosecond variant
PCAP_MAGIC_NSEC_B = 0x3CEFA1B2 # nanosecond variant (both unsupported)
PCAP_TSRES_OFF = 16            # timestamp-resolution field in the header
PCAP_TSRES_END = 20
USEC_PER_SEC = 1_000_000       # default resolution (microseconds)

# IPv4 header layout (parse_ip_header) + protocol numbers (cmd_parse).
IPPROTO_TCP = 6
IPPROTO_UDP = 17
SLL_HEADER_LEN = 14            # Linux cooked prefix; fallback offset
IPV4_MIN_HEADER = 20
IP_VERSION = 4
IP_PROTO_OFF = 9
IP_SRC_OFF = 12
IP_SRC_END = 16
IP_DST_OFF = 16
IP_DST_END = 20

# DNS question layout (dns_question_name).
DNS_HEADER_LEN = 12            # 12 B header, then label-prefixed question
DNS_ID_OFF = 4                 # query id + flags at bytes 4:8
DNS_ID_END = 8
DNS_LABEL_MAX = 63             # DNS labels run at most 63 octets

# tcpdump stop grace period (seconds).
STOP_TIMEOUT = 5

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- pcap reading

def read_pcap(path):
    """Minimal pcap parser: global header, then (ts, usec, wire, payload)."""
    with open(path, "rb") as fh:
        head = fh.read(PCAP_HEADER_LEN)
        if len(head) < PCAP_HEADER_LEN:
            raise SystemExit(f"{path}: too short to be a pcap")
        magic = struct.unpack("!I", head[0:4])[0]
        if magic == PCAP_MAGIC_USEC:
            end = ">"                                   # fields are big-endian
        elif magic == PCAP_MAGIC_USEC_SWAPPED:
            end = "<"                                   # byte-swapped: little-endian
        elif magic in (PCAP_MAGIC_NSEC_A, PCAP_MAGIC_NSEC_B):
            raise SystemExit(f"{path}: nanosecond pcap magic, not supported here")
        else:
            raise SystemExit(f"{path}: not a classic pcap (magic {magic:#x}); "
                             "pcapng needs tshark/capinfos")
        tsres = struct.unpack(f"{end}I",
                              head[PCAP_TSRES_OFF:PCAP_TSRES_END])[0]
        tsres = tsres or USEC_PER_SEC
        while True:
            rec = fh.read(PCAP_RECORD_LEN)
            if len(rec) < PCAP_RECORD_LEN:
                return
            tv_sec, tv_usec, wire, _trunc = struct.unpack(f"{end}IIII", rec)
            payload = fh.read(wire)
            if len(payload) < wire:
                return
            yield (tv_sec + tv_usec / float(tsres), payload)


def parse_ip_header(payload):
    """IPv4 header inside the capture: protocol + src/dst IPs.

    Linux cooked captures prefix 14 B of SLL metadata only for LINK-LEVEL readers;
    tcpdump writes the payload starting at the IP header, so try offset 0 first
    and fall back to 14 if that doesn't look like IPv4.
    """
    for off in (0, SLL_HEADER_LEN):
        if len(payload) < off + IPV4_MIN_HEADER:
            continue
        b0 = payload[off]
        if (b0 >> 4) != IP_VERSION:              # version nibble must be 4
            continue
        proto = payload[off + IP_PROTO_OFF]
        src = ".".join(str(x)
                        for x in payload[off + IP_SRC_OFF:off + IP_SRC_END])
        dst = ".".join(str(x)
                        for x in payload[off + IP_DST_OFF:off + IP_DST_END])
        return proto, src, dst, payload[off + (payload[off] & 0x0F) * 4:]
    return None


def dns_question_name(data):
    """DNS query: 12 B header then label-length-prefixed question name."""
    if len(data) < DNS_HEADER_LEN + 1:
        return None
    try:
        q, a = struct.unpack("!HH", data[DNS_ID_OFF:DNS_ID_END])
        if q == 0 and a == 0:
            return None
        i, labels = DNS_HEADER_LEN, []
        while i < len(data):
            n = data[i]
            if n == 0:
                break
            if n > DNS_LABEL_MAX:
                return None
            labels.append(data[i + 1:i + 1 + n].decode("idna", errors="replace"))
            i += 1 + n
        if not labels:
            return None
        return ".".join(labels)
    except (IndexError, UnicodeError):
        return None


def dhcp_message(data):
    """Reuse the Phase-0 codec so DHCP packets identify themselves."""
    try:
        from hotspot_host import parse_dhcp, DISCOVER, OFFER, REQUEST, ACK
        req = parse_dhcp(data)
    except ImportError:
        return None
    if not req:
        return None
    name = {DISCOVER: "DISCOVER", OFFER: "OFFER",
            REQUEST: "REQUEST", ACK: "ACK"}.get(req["type"], "?")
    return {"type": name, "client": socket.inet_ntoa(req["client_ip"]),
            "xid": req["xid"].hex()}


# ---------------------------------------------------------------- commands

def bpf_filter(ap):
    """Skip this laptop's own chatter; keep DNS (the payoff) no matter what."""
    return (f"(udp port 53 or udp port 67 or icmp or arp) or "
            f"(not (src host {ap} or dst host {ap}))")


def tcpdump_cmd(args, out):
    binp = shutil.which("tcpdump")
    if not binp:
        raise SystemExit("tcpdump not installed (sudo dnf install tcpdump)")
    return [binp, "-n", "-nn", "-l", "-tttt", "-vvv", "-i", args.iface,
            "-s", "0", "-w", out, bpf_filter(args.ap)]


def cmd_plan(args):
    out = os.path.join(CAPDIR, time.strftime("ihu-%Y%m%d-%H%M%S.pcap"))
    print("# read-only capture; nothing is sent to the car\n")
    print(" ".join(["sudo"] + tcpdump_cmd(args, out)))
    print(f"# stop with Ctrl-C, then analyse (no privileges):")
    print(f"python3 tools/ihu_sniff.py parse --out {out}")
    print("# richer dissection if you want it: sudo dnf install wireshark")
    return 0


def cmd_capture(args):
    if os.geteuid() != 0:
        raise SystemExit("capture needs privileges: "
                         "sudo python3 tools/ihu_sniff.py capture")
    os.makedirs(CAPDIR, exist_ok=True)
    out = args.out or os.path.join(CAPDIR, time.strftime("ihu-%Y%m%d-%H%M%S.pcap"))
    cmd = tcpdump_cmd(args, out)
    print("capturing:", " ".join(cmd), flush=True)
    print(f"SSID side: our AP is {args.ap}; the car showed up at 10.42.0.161 in "
          "the last session — watch for whatever address it takes now", flush=True)
    print("drive the Software Center now; Ctrl-C to stop\n", flush=True)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, bufsize=1)
    try:
        for line in p.stdout or []:
            print(line.rstrip(), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        p.send_signal(getattr(signal, "SIGINT", signal.SIGTERM)
                      if hasattr(signal, "SIGINT") else signal.SIGTERM)
        try:
            p.wait(timeout=STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            p.kill()
    print(f"\nstopping; analysing {out}", flush=True)
    return cmd_parse(argparse.Namespace(out=out, ap=args.ap, iface=args.iface,
                                        show=args.show))


def parse_tcp_hint(body):
    """TCP payload first printable run — catches HTTP request lines/hosts."""
    runs = re.findall(rb"[ -~]{8,}", body[:600])
    return runs[0].decode("ascii", "replace") if runs else None


def tcp_lines(path):
    """tcpdump's own dissection of the capture — the authority for names/ports."""
    binp = shutil.which("tcpdump")
    if not binp:
        return []
    r = subprocess.run([binp, "-r", path, "-nn", "-vvv"], capture_output=True, text=True)
    return r.stdout.splitlines()


DNS_TXT_RE = re.compile(r"\b[ANS]{1,4}\?\s+([A-Za-z0-9._*-]+\.[A-Za-z0-9._*-]+)")
DHCP_TXT_RE = re.compile(r"\.(?:67|68):")


def cmd_parse(args):
    out = args.out
    if not os.path.isfile(out):
        raise SystemExit(f"no such pcap: {out}")
    pairs, dns, dhcp, protos, tcp, odd = {}, {}, {}, {}, [], 0
    for _ts, payload in read_pcap(out):
        parsed = parse_ip_header(payload)
        if not parsed:
            odd += 1
            continue
        proto, src, dst, body = parsed
        protos[proto] = protos.get(proto, 0) + 1
        if src != args.ap:                     # car -> anywhere
            pairs.setdefault(src, set()).add(dst)
        if proto == IPPROTO_UDP:               # UDP: DNS first (DHCP shape is loose)
            name = dns_question_name(body)
            if name:
                dns.setdefault(name, []).append((src, dst))
                continue
            d = dhcp_message(body)
            if d:
                dhcp.setdefault(d["type"], []).append(d["client"])
                continue
            odd += 1
        elif proto == IPPROTO_TCP:             # TCP
            tcp.append((src, dst, parse_tcp_hint(body)))
    # Fragmented DNS packets defeat the offset parser, so tcpdump's own
    # dissection is the authority for names and ports.
    tlines = tcp_lines(out)
    tdns, tdhcp = {}, []
    for line in tlines:
        m = DNS_TXT_RE.search(line)
        if m:
            tdns.setdefault(m.group(1).rstrip("."), []).append(line)
        if DHCP_TXT_RE.search(line):
            tdhcp.append(line.strip())
    print(f"packets: {sum(protos.values())} parsed ({odd} unrecognised)")
    print("proto field counts (6=TCP 17=UDP 1=ICMP 58=ICMP6):",
          ", ".join(f"{p}={n}" for p, n in sorted(protos.items())) or "none")
    print("\nDNS names the unit asked for:")
    for name in sorted(tdns):
        print(f"  {name:<45} {len(tdns[name]):>4} packets")
    print("\nname servers it tried:")
    for s in sorted({m.group(1) for l in tlines for m in
                     re.finditer(r">\s+(\d+\.\d+\.\d+\.\d+)", l)},
                    key=lambda x: [int(p) for p in x.split(".")]):
        print(f"  {s}")
    print(f"\nDHCP-port packets: {len(tdhcp)}")
    for l in tdhcp[:10]:
        print(f"  {l[:110]}")
    print(f"\nTCP packets: {len(tcp)}")
    for row in tcp[:15]:
        print(f"  {row[0]} -> {row[1]}  {row[2] or '(no printable run)'}")
    print("\nhosts the car talked to (other than us):")
    for src in sorted(pairs):
        print(f"  {src} -> {', '.join(sorted(pairs[src], key=lambda h: h[:16]))}")
    if getattr(args, "show", 0):
        print("\nfirst packets, raw:")
        for n, (_ts, payload) in enumerate(read_pcap(out)):
            print(f"  [{n}] {payload[:48].hex()}")
            if n + 1 >= args.show:
                break
    return 0


def main(argv=None):
    # Options go on a shared parent so `parse --out X` works as people type it.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--iface", default=argparse.SUPPRESS)
    common.add_argument("--ap", default=argparse.SUPPRESS)
    common.add_argument("--out", default=argparse.SUPPRESS)
    common.add_argument("--show", type=int, default=argparse.SUPPRESS)
    p = argparse.ArgumentParser()
    p.set_defaults(iface=IFACE, ap=AP_ADDR, out=None, show=0)
    sub = p.add_subparsers(dest="cmd")
    for name, fn, help_text in (("plan", cmd_plan, "print the tcpdump command"),
                                ("capture", cmd_capture, "record + stream live"),
                                ("parse", cmd_parse, "analyse a pcap, stdlib only")):
        q = sub.add_parser(name, parents=[common], help=help_text)
        q.set_defaults(fn=fn)
    args = p.parse_args(argv)
    if not getattr(args, "fn", None):
        p.print_help()
        return 2
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
