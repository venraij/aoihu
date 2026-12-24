#!/usr/bin/env python3
"""
ihu_mitm.py — stand where the car expects the internet to be.

Why this is cheap (docs/updates/ihu-connected-services-dns.md): in the
2026-12-13 capture the unit's DNS traffic arrived AT our host and WE answered
`unreachable` (209 UDP / 7 ICMP / 0 TCP, plus ARP and one mDNS PTR query).
The unit is not on a hidden network; it is on ours, and we chose to break it.
Levers:

    dns     answer the unit's DNS queries ourselves, with A records pointing
            at THIS laptop. That decides where its application traffic lands.
    http    log every request the unit makes; serve local content only when
            the install gate is on.
    report  summarise the structured logs.
    stage   print the sysctl/iptables rules that make interception possible.

Mechanism for `dns`: the unit's packets to external resolvers (198.41.0.4 etc.)
reach us as the router and die there, so a NAT PREROUTING DNAT on `-s <our net>
--dport 53` rewrites them to <addr>:53 BEFORE delivery — we receive them. Our
reply then leaves from <addr>, not from the resolver the unit asked; whether
this build accepts that is unproven (docs/updates/ihu-connected-services-dns.md
lists it as the key open item, with the 8 answers already sent from 10.42.0.1:53
as the evidence for why it is likely).

READ-ONLY BY CONSTRUCTION: `dns` and `http` receive, log, and answer. `http`
refuses install-triggering paths (manifest/nodelist/package trees) unless
--allow-install is passed explicitly; laptop-side firewall rules in `stage` are
the only thing changed outside this process.

Known endpoints worth answering for (docs/updates/sensus-update-tool-analysis.md §4, docs/apps/sensus-app-sdk.md):
    cache.manifests.reloadedtech.com  (nodelist + package manifests, http://)
    <nodeHost>/packages/<partnerId>/<packageId>/<versionId>/<path>
    cnep.volvocars.com  1.cep.eu.prod.c3.volvocars.com  cepsig...
"""

import argparse
import ipaddress
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIDDIR = os.path.join(REPO, "artifacts", "mitm")
AP_ADDR = "10.42.0.1"          # our AP address (the router)
AP_NET = "10.42.0.0/24"
DEFAULT_TTL = 300

# names worth pre-answering; extend with --rules FILE
SEED = [
    "cnep.volvocars.com",
    "1.cep.eu.prod.c3.volvocars.com",
    "cepsig.eu.prod.c3.volvocars.com",
    "cache.manifests.reloadedtech.com",
    "events.analytics.reloadedtech.com",
    "transfers.analytics.reloadedtech.com",
]

# paths that would make the unit download/install something. Refused unless
# --allow-install is passed; keep this list in sync with docs/updates/sensus-update-tool-analysis.md §4.
INSTALL_PATHS = re.compile(
    r"(/packages?/|/manifests?/|/nodes/|current\.xml|\.enc$|\.vbf$|\.7z$|"
    r"\.exe$|/nodelist)", re.I)

CONTENT_TYPES = {
    ".xml": "text/xml", ".json": "application/json", ".html": "text/html",
    ".txt": "text/plain", ".bin": "application/octet-stream",
}


# ---------------------------------------------------------------- DNS codec

def parse_query(data):
    """Return (tid, qname_str, qname_raw, qcount) for a DNS query, else None."""
    if len(data) < 13:
        return None
    tid = data[0:2]
    try:
        q, a, ns, ar = struct.unpack("!4H", data[4:12])
    except struct.error:
        return None
    if q == 0 and a == 0 and ns == 0 and ar == 0:
        return None
    i, labels = 12, []
    while i < len(data):
        n = data[i]
        if n == 0:
            return tid, ".".join(labels).lower(), data[12:i + 1], q
        if n > 63:
            return None
        try:
            labels.append(data[i + 1:i + 1 + n].decode("ascii"))
        except UnicodeError:
            return None
        i += 1 + n
    return None


def rr(name, addr, ttl=DEFAULT_TTL, qtype=1):
    """One RR: A record (qtype 1) or AAAA (qtype 28) for `addr` under `name`."""
    labels = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".") if p)
    if qtype == 1:
        rdata = socket.inet_aton(addr)
    elif qtype == 28:
        rdata = ipaddress.ip_address(addr).packed
    else:
        raise ValueError(f"unsupported qtype {qtype} (1=A, 28=AAAA)")
    return (labels + b"\x00" + struct.pack("!HHHH", 1, qtype, ttl, len(rdata))
            + rdata)


def build_answer(tid, qname_raw, rdata_list, qcount=1):
    """Answer packet: QR set; TC set only if records had to be dropped for 512 B."""
    def assemble(reclist, trunc):
        octet3 = 0x80 | (0x20 if trunc else 0x00)
        pkt = (tid + struct.pack("!BB", octet3, 0x00)
               + struct.pack("!4H", qcount, len(reclist), 0, 0) + qname_raw)
        for r in reclist:
            pkt += r
        return pkt

    pkt = assemble(rdata_list, False)
    if len(pkt) > 512:
        keep = []
        while len(keep) < len(rdata_list) and \
            len(assemble(keep + [rdata_list[len(keep)]], True)) <= 512:
            keep.append(rdata_list[len(keep)])
        pkt = assemble(keep, True)
    return pkt


def nxdomain(tid, qname_raw, qcount=1):
    """rcode=3 (NXDOMAIN): the unit's resolver gives up on that name.

    rcode spans octet 3's low nibble (high bits) + octet 4 (low bits); 3 fits
    entirely in octet 4, so octet 3 stays plain QR.
    """
    return (tid + struct.pack("!BB", 0x80, 0x03)
            + struct.pack("!4H", qcount, 0, 0, 0) + qname_raw)


# ---------------------------------------------------------------- rules

def load_rules(path):
    """FILE lines: '<name> 1 <ip> [ttl]' | '<name> 28 <ipv6> [ttl]' | '<name> refuse'.

    Malformed lines raise with the line number — silently dropping a rule would
    answer a name we meant to control, which is worse than refusing to start.
    """
    rules = {}
    if not path:
        return rules
    if not os.path.isfile(path):
        raise SystemExit(f"--rules: no such file {path}")
    with open(path) as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.split("#")[0].strip()
            if not line:
                continue
            parts = line.split()
            name = parts[0].lower()
            if len(parts) == 2 and parts[1] == "refuse":
                rules[name] = None
                continue
            if len(parts) not in (3, 4):
                raise SystemExit(
                    f"{path}:{lineno}: expected '<name> <qtype> <addr> [ttl]' "
                    f"or '<name> refuse', got: {line}")
            try:
                qt = int(parts[1])
                ttl = int(parts[3]) if len(parts) == 4 else DEFAULT_TTL
                rr(name, parts[2], ttl, qt)      # validates the address too
            except (ValueError, TypeError, OSError) as e:
                raise SystemExit(f"{path}:{lineno}: bad rule {line!r}: {e}")
            rules[name] = [parts[1], parts[2]] + ([str(ttl)] if len(parts) == 4 else [])
    return rules


class DnsServer:
    def __init__(self, addr, port, rules, logpath, default_ip):
        self.rules, self.logpath, self.default_ip = rules, logpath, default_ip
        self.port = port
        self.hits = {}
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.udp.bind((addr, port))
            self.tcp.bind((addr, port))
        except OSError as e:
            raise SystemExit(
                f"cannot bind {addr}:{port} ({e}). Something already answers "
                f"DNS there — the 2026-12-13 capture shows 8 UDP answers sent "
                f"from 10.42.0.1:53, so check `ss -lunp sport = 53` and stop it "
                f"before starting this.")
        # accept() on a socket that never called listen() raises EINVAL —
        # that killed the entire DNS server 2026-12-14 (the UDP round-trip
        # test does not exercise tcp_loop).
        self.tcp.listen(100)

    def note(self, who, qname, verdict, detail):
        self.hits[qname] = self.hits.get(qname, 0) + 1
        with open(self.logpath, "a") as fh:
            fh.write(f"dns\t{time.time():.3f}\t{who}\t{qname}\t{verdict}\t{detail}\n")

    def answer_for(self, qname):
        rule = self.rules.get(qname, "default")
        if rule is None:
            return "refused", []
        if rule == "default":
            return "A->self", [rr(qname, self.default_ip)]
        qt, val, ttl = int(rule[0]), rule[1], int(rule[2])
        return f"A{qt}->{val}", [rr(qname, val, ttl, qt)]

    def handle(self, data, who):
        parsed = parse_query(data)
        if not parsed:
            self.note(who, "(unparsable)", "ignored", f"{len(data)} B")
            return None
        tid, qname, raw, qcount = parsed
        verdict, records = self.answer_for(qname)
        pkt = (nxdomain(tid, raw, qcount) if not records
               else build_answer(tid, raw, records, qcount))
        self.note(who, qname, verdict, f"{len(records)} rr, {len(pkt)} B")
        return pkt

    def udp_loop(self):
        while True:
            try:
                data, (ip, port) = self.udp.recvfrom(4096)
                pkt = self.handle(data, f"{ip}:{port}")
                if pkt:
                    # back to the sender's own socket: recvfrom gives the
                    # resolver's ephemeral port, which is its answer buffer
                    self.udp.sendto(pkt, (ip, port))
            except OSError as e:
                print(f"udp: {e}", file=sys.stderr, flush=True)
            except Exception as e:                      # never kill the loop
                print(f"udp handle: {e}", file=sys.stderr, flush=True)

    def tcp_loop(self):
        while True:
            try:
                conn, peer = self.tcp.accept()
            except OSError as e:
                print(f"tcp accept: {e} - TCP side off, UDP keeps serving",
                      file=sys.stderr, flush=True)
                return
            try:
                blob = conn.recv(6)
                if len(blob) >= 2:
                    n = struct.unpack("!H", blob[:2])[0]
                    data = blob[2:]
                    while len(data) < n:
                        chunk = conn.recv(n - len(data))
                        if not chunk:
                            break
                        data += chunk
                    pkt = self.handle(data, f"{peer[0]}:tcp")
                    if pkt:
                        conn.sendall(struct.pack("!H", len(pkt)) + pkt)
            except OSError:
                pass
            finally:
                conn.close()

    def serve(self):
        threading.Thread(target=self.udp_loop, daemon=True).start()
        self.tcp_loop()


# ---------------------------------------------------------------- HTTP log

class HttpLogger(BaseHTTPRequestHandler):
    root = os.path.join(MIDDIR, "webroot")
    logpath = os.path.join(MIDDIR, "http.log")
    allow_install = False

    def resolve(self):
        """Path -> (file|None, reason). Containment is checked, not assumed."""
        path = self.path.split("?")[0].rstrip("/")
        if not path or path == "/":
            return None, "index"
        root = os.path.realpath(self.root)
        cand = os.path.realpath(os.path.join(root, path.lstrip("/")))
        if not (cand == root or cand.startswith(root + os.sep)):
            return None, "escapes-webroot"
        if os.path.isdir(cand):
            cand = os.path.join(cand, "index.html")
        if not os.path.isfile(cand):
            return None, "missing"
        return cand, "file"

    def do_GET(self):
        self.respond(body=True)

    def do_HEAD(self):
        self.respond(body=False)

    def respond(self, body):
        f, reason = self.resolve()
        if INSTALL_PATHS.search(self.path) and not self.allow_install:
            code, extra = 403, "install-path blocked (add --allow-install)"
        elif f:
            code, extra = 200, f
        else:
            code, extra = 404, reason
        self.send_response(code)
        if code == 200:
            data = open(f, "rb").read()
            ctype = CONTENT_TYPES.get(os.path.splitext(f)[1],
                                      "application/octet-stream")
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if code == 200 and body:
            self.wfile.write(data)
        ua = self.headers.get("User-Agent") or "-"
        with open(self.logpath, "a") as fh:
            fh.write(f"http\t{time.time():.3f}\t{self.command}\t{self.path}\t"
                     f"{code}\t{extra}\t{ua}\n")
        print(f"{self.command} {self.path} -> {code} ({extra}) from "
              f"{self.client_address[0]} [{ua}]", flush=True)

    def log_message(self, format, *args):
        pass


# ---------------------------------------------------------------- commands

def cmd_stage(args):
    addr, net = args.addr, AP_NET          # NM hotspot always takes 10.42.0.0/24
    rules = [
        f"sysctl -w net.ipv4.conf.all.forwarding=1",
        f"iptables -t nat -A PREROUTING -p udp -s {net} --dport 53 "
        f"-j DNAT --to-destination {addr}:53",
        f"iptables -t nat -A PREROUTING -p tcp -s {net} --dport 53 "
        f"-j DNAT --to-destination {addr}:53",
    ]
    undo = [
        f"iptables -t nat -D PREROUTING -p udp -s {net} --dport 53 "
        f"-j DNAT --to-destination {addr}:53",
        f"iptables -t nat -D PREROUTING -p tcp -s {net} --dport 53 "
        f"-j DNAT --to-destination {addr}:53",
        # forwarding is a global the rules need; leaving it on changes behaviour
        # for every other network on this box, so undo restores it.
        "sysctl -w net.ipv4.conf.all.forwarding=0",
    ]
    if args.undo:
        print("\n".join(undo))
        return 0
    print("# laptop-side only: makes the island intercept instead of refuse.")
    print("# -s filters the car's OWN packets (their destination is an external")
    print("#  resolver, not our net); DNAT rewrites the destination before delivery.")
    for r in rules:
        print(r)
    print("# then, as root, in separate terminals (AP must be up: hotspot_host.py up):")
    print(f"python3 tools/ihu_mitm.py dns --addr {addr} --seed")
    print(f"python3 tools/ihu_mitm.py http --port 80")
    print("# https needs a TLS listener + a cert the unit trusts: unproven, do not")
    print("#  assume a plain http listener on 443 will satisfy it.")
    print("# undo (delete by spec, not index — NM installs its own NAT rules):")
    for u in undo:
        print(u)
    if args.apply:
        for r in rules:
            print(f"$ {r}", file=sys.stderr, flush=True)
            subprocess.run(r.split(), check=False)
        return 0
    return 0


def cmd_dns(args):
    os.makedirs(MIDDIR, exist_ok=True)
    rules = load_rules(args.rules)
    if args.seed:
        for n in SEED:
            rules.setdefault(n, ["1", args.listen_ip, str(DEFAULT_TTL)])
    srv = DnsServer(args.addr, args.port, rules,
                    os.path.join(MIDDIR, "dns.log"), args.listen_ip)
    print(f"dns intercept on {args.addr}:{args.port} (udp+tcp); unlisted names "
          f"answered 'A -> {args.listen_ip}'; log {MIDDIR}/dns.log", flush=True)
    print("Ctrl-C to stop\n", flush=True)
    try:
        srv.serve()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


def cmd_http(args):
    root = args.root or os.path.join(MIDDIR, "webroot")
    os.makedirs(root, exist_ok=True)
    HttpLogger.root = root
    HttpLogger.logpath = os.path.join(MIDDIR, "http.log")
    HttpLogger.allow_install = bool(args.allow_install)
    try:
        srv = ThreadingHTTPServer((args.listen_ip, args.port), HttpLogger)
    except OSError as e:
        raise SystemExit(
            f"cannot listen on {args.listen_ip}:{args.port} ({e}); ports below "
            f"1000 need root, and a clash means another logger is already up")
    print(f"http logger on {args.listen_ip}:{args.port}, root {root}", flush=True)
    print("install-triggering paths:",
          "ALLOWED" if args.allow_install else
          "BLOCKED (403) — add --allow-install to serve them", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


def cmd_uplink(args):
    """Three ways to give the car real internet while we still see its packets.

    Why not "hotspot + home wifi at once": one 802.11 radio carries exactly one
    configuration, so bringing the hotspot up on wlp195s0 drops the home Wi-Fi
    (NM confirms: 802-11-wireless is per-interface). But the laptop also has a
    WIRED uplink (enp196s0f0 -> 192.168.1.1), so the island can be routed.
    """
    net = getattr(args, "net", AP_NET)
    print("""
== A. both car and laptop join the PHONE hotspot (no AP, no iptables) ==
The car and the laptop become two clients of the phone's network, so the car
gets real internet; the laptop's tcpdump sees the car only if the phone does
NOT isolate clients. Android hotspots are usually NetworkManager too, and NM
hotspot networks commonly DO isolate — check before believing it:
  sudo tcpdump -i wlp195s0 -nn -e arp        # car shows up -> visibility OK
  arp -a                                  # ARP CACHE only - stale entries, not a sensor
If the car's packets never appear, isolation is on: fall back to B or C.
At home the same idea uses your home network, whose PSK is yours to type in.

== B. keep our AP, give the island an uplink through the cable ==
UNTESTED candidate (needs the island routed out; not exercised here):
  sudo sysctl -w net.ipv4.conf.all.forwarding=1
  sudo ip -f inet route add default via 10.42.0.1 dev wlp195s0
  sudo iptables -t nat -A POSTROUTING -s 10.42.0.0/24 \\
      -j SNAT --to-source 192.168.1.80
Undo:
  sudo ip -f inet route del default via 10.42.0.1 dev wlp195s0
  sudo iptables -t nat -D POSTROUTING -s 10.42.0.0/24 \\
      -j SNAT --to-source 192.168.1.80
IN THE CAR there is no cable. One radio cannot be AP *and* client, so B needs
a SECOND radio: a USB WiFi dongle joins the phone's hotspot (that is the uplink,
SNAT --to-source <dongle address>) while the internal card keeps hosting the
AP for the car. Without a dongle, B is impossible in the car — C is the fallback.
Risk: every packet the unit sends now leaves via the wired path, so this is the
"real servers" experiment — pair it with `ihu_sniff.py capture` and expect
DNS + TLS ClientHellos to volvocars.com / reloadedtech.com hosts.

== C. AP + our own answers (docs/updates/ihu-connected-services-dns.md) ==
  sudo python3 tools/ihu_mitm.py stage --apply      # then dns / http
""")
    return 0


def cmd_report(args):
    for name, key in (("dns.log", "name"), ("http.log", "path")):
        p = os.path.join(MIDDIR, name)
        if not os.path.isfile(p):
            print(f"{name}: absent")
            continue
        counts, codes = {}, {}
        with open(p) as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 5:
                    continue
                k = parts[3]
                counts[k] = counts.get(k, 0) + 1
                codes.setdefault(k, set()).add(parts[4] if name == "http.log"
                                               else parts[4])
        print(f"\n== {name}: {sum(counts.values())} events, "
              f"{len(counts)} distinct ==")
        for k in sorted(counts, key=lambda x: (-counts[x], x)):
            print(f"  {counts[k]:>4}  {k:<45} {sorted(codes[k])}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    for name, fn, help_text in (("stage", cmd_stage, "print intercept rules"),
                                ("uplink", cmd_uplink, "3 ways to give the car real internet"),
                                ("dns", cmd_dns, "DNS interception server"),
                                ("http", cmd_http, "request logger + server"),
                                ("report", cmd_report, "summarise the logs")):
        q = sub.add_parser(name, help=help_text)
        q.add_argument("--addr", default=AP_ADDR, help="router/laptop address")
        q.add_argument("--listen-ip", default=AP_ADDR,
                       help="address A records return")
        q.add_argument("--port", type=int,
                       default=53 if name == "dns" else 80,
                       help="DNS listens on 53, http on 80 by default")
        q.add_argument("--rules", default=None,
                       help="'name qtype addr [ttl]' or 'name refuse' lines")
        q.add_argument("--seed", action="store_true",
                       help="pre-answer the known names")
        q.add_argument("--root", default=None, help="local tree to serve")
        q.add_argument("--allow-install", action="store_true",
                       help="serve install-triggering paths (off by default)")
        q.add_argument("--undo", action="store_true", help="print remove rules")
        q.add_argument("--apply", action="store_true", help="run the rules now")
        q.set_defaults(fn=fn)
    args = p.parse_args(argv)
    if not getattr(args, "fn", None):
        p.print_help()
        return 2
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
