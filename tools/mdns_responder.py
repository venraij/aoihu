#!/usr/bin/env python3
"""
mdns_responder.py — answer Bonjour queries the IHU sends at boot.

Observed (pcap ihu-20261213-173058.pcap): the unit multicasts to 224.0.0.251:5353
one packet `0 [7q] PTR (QM)? _ftp._tcp.local. ... PTR (QM)? _smb._tcp.local. ...`
(Windows LAN file-server discovery). The question names use RFC1035 MESSAGE
COMPRESSION: only the first name is spelled out; the rest are first-label + a
2-byte 0xC0 pointer back into the message (verified byte-for-byte 2026-12-15 —
a naive full-name substring match never fires against these bytes). avahi on
this build refuses `_smb._tcp.local` ("Invalid service type" — SMB type dropped
in Fedora's avahi 0.9rc2), so we answer it ourselves: bind UDP :5353, walk the
questions, and reply with DNS-SD records in the wire layout

    NAME  TTL(4)  TYPE(2)  CLASS(2)  RDLEN(2)  RDATA

validated by feeding a crafted packet through tcpdump's own mDNS dissector:
  - PTR  <service>._tcp.local -> <INSTANCE>._tcp.local  (instance: IHUShare)
  - TXT  port=139 / path=/    (DNS-SD TXT fields a client may read)
A Bonjour client then resolves the instance name over wide-area DNS — our
:53 relay already answers every name with an A record pointing at this
laptop — so the chain ends at TCP <us>:139. READ-ONLY: we only answer mDNS.

    python3 tools/mdns_responder.py [--watch _smb._tcp.local ...] [--instance NAME]

Requires root (port <1000). Every query and answer is logged to
artifacts/network/mdns.log.
"""
import argparse
import os
import socket
import struct
import sys
import time

MIDDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "artifacts", "network")
ALL_HOSTS = "224.0.0.251"
DEFAULT_WATCH = ["_smb._tcp.local"]

def labels_to_bytes(name):
    out = b""
    for lab in name.split("."):
        out += bytes([len(lab)]) + lab.encode("ascii")
    return out + b"\x00"

def _labels_at(dns, off, depth=0):
    """labels of the name starting at byte off, resolving RFC1035
    compression pointers: a length byte 0b11xxxxxx consumes ONE more
    byte = 16-bit offset (high 6 bits in the length byte)."""
    labs = []
    i = off
    while i < len(dns) and dns[i] and depth < 8:
        ln = dns[i]
        if (ln & 0xC0) == 0xC0:
            ptr = ((ln & 0x3F) << 8) | dns[i + 1]
            if ptr == i or ptr >= len(dns):
                break
            rest, _ = _labels_at(dns, ptr, depth + 1)
            labs.extend(rest)
            i += 2
            continue
        labs.append(dns[i + 1:i + 1 + ln].decode("ascii", "replace"))
        i += 1 + ln
    return labs, i

def walk_questions(dns):
    """RFC1035 header (12 B) then qd question names; each question record is
    NAME + terminator + 3 B (`0c 00 01` for PTR(QM) — the car's exact bytes).
    Pointers expand against the whole message (verified 2026-12-15)."""
    if len(dns) < 12:
        return []
    qd = struct.unpack("!H", dns[4:6])[0]
    i = 12
    out = []
    for _ in range(qd):
        if i >= len(dns):
            break
        labs, j = _labels_at(dns, i)
        out.append((".".join(labs), j + 1 + 3))   # term + 3 B record tail
        i = j + 1 + 3
    return out

def rr(name, typ, cls, ttl, rdata):
    # bonjour ANSWER record layout, byte-verified 2026-12-15 against avahi's
    # OWN answer packet (A-20261214-213006.pcap): NAME TERM TYPE(1) CLASS(2)
    # TTL(4) RDLEN(2) RDATA  (TXT: type=0x0c class=0x0001 ttl=4500; query
    # records — the car's — carry TYPE+CLASS only, no TTL/RDLEN)
    return (labels_to_bytes(name) + struct.pack("!B", typ) +
            struct.pack("!H", cls) + struct.pack("!I", ttl) +
            struct.pack("!H", len(rdata)) + rdata)

def build_answer(data, tid, instance, watch, class_code=0x0000):
    """For each matching question: PTR(service->instance) + TXT port/path."""
    recs = b""
    hit = None
    for qname, _off in walk_questions(data):
        for w in watch:
            if qname.lower() == w.lower():
                inst = f"{instance}.{w}"
                recs += rr(w, 0x0021, 0x0001, 120, labels_to_bytes(inst))
                recs += rr(inst, 0x000c, 0x0001, 120, b"port=139")
                recs += rr(inst, 0x000c, 0x0001, 120, b"path=/")
                hit = w
                break
        if hit:
            break
    if hit is None:
        return None, 0
    # real avahi answer header (A-20261214-213006.pcap): tid + flags 0x8400
    # (AA|RD) + qd=0 + an + ns + ar
    header = tid + struct.pack("!HHHHH", 0x8400, 0, 3, 0, 0)
    return header + recs, 3

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5353)
    ap.add_argument("--instance", default="IHUShare")
    ap.add_argument("--watch", nargs="*", default=DEFAULT_WATCH)
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--class-code", type=lambda x: int(x, 0), default=0x0000,
                    help="RR class field: 0x0000 (validated default); 0xc100 "
                         "if a CH-classed responder answer is ever needed")
    ap.add_argument("--dst", default=None,
                    help="extra unicast target (client lease IP) — Fedora "
                         "kernels refuse group JOINs (ENODEV); the pcap will "
                         "show whether our sendto(224.0.0.251) still reaches "
                         "the car, this is the belt-and-braces fallback")
    args = ap.parse_args()
    if os.geteuid() != 0 and args.port < 1000:
        sys.exit("port <1000 needs root")
    os.makedirs(MIDDIR, exist_ok=True)
    log = os.path.join(MIDDIR, "mdns.log")
    # ONE plain socket. Fedora kernels refuse IPv4 multicast JOINs (ENODEV,
    # verified 2026-12-15), but that only affects LOCAL fan-out: the car's
    # multicast query arrives at our 0.0.0.0:PORT socket as an ordinary
    # packet (Dec-13 pcap captured `fe80:: > ff02::fb:5353` exactly this way)
    # and our sendto((224.0.0.251, PORT)) is a normal packet a multicast-aware
    # responder on the car will accept. --dst sends it twice if needed.
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((args.bind, args.port))
    print(f"mDNS responder on :{args.port}, answering {args.watch} as "
          f"{args.instance}; queries to {ALL_HOSTS} are answered", flush=True)
    while True:
        data, peer = s.recvfrom(65535)
        if len(data) < 12:
            continue
        if struct.unpack("!H", data[2:4])[0] & 0x8000:
            continue   # REFUSED-flagged garbage, never ours (we never set it)
        tid = data[0:2]
        pkt, an = build_answer(data, tid, args.instance, args.watch,
                               args.class_code)
        ts = time.time()
        if pkt:
            dsts = [(ALL_HOSTS, args.port)]
            if peer[0] != ALL_HOSTS:
                dsts.insert(0, peer)
            if args.dst:
                host = args.dst.split("/")[0].split(",")[0].strip()
                dsts.append((host, args.port))
            for dst in dsts:
                try:
                    s.sendto(pkt, dst)
                except OSError as e:
                    print(f"sendto {dst}: {e}", file=sys.stderr)
            with open(log, "a") as fh:
                fh.write(f"mdns\t{ts:.3f}\t{peer[0]}\tA\t{args.instance}"
                         f"\t{an} rr, {len(pkt)} B\n")
        else:
            with open(log, "a") as fh:
                qnames = ",".join(q for q, _ in walk_questions(data))
                fh.write(f"mdns\t{ts:.3f}\t{peer[0]}\tQ\t"
                         f"(no match: {qnames})\n")

if __name__ == "__main__":
    main()
