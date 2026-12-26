#!/usr/bin/env python3
"""
capture_inventory.py — machine-readable inventory of every capture pcap.

One tshark pass per pcap; aggregates in Python. Read-only. Prints per-file
summary lines and optionally writes the full JSON document (--json).

    python3 tools/capture_inventory.py --all
    python3 tools/capture_inventory.py --file artifacts/captures/ihu-20261213-173058.pcap
    python3 tools/capture_inventory.py --all --json artifacts/analysis/inventory.json

Roles in KNOWN_ROLES are INFERENCE from measured leases/MACs (see
docs/updates/ihu-inplace-access.md), not proof of identity — an unannotated
IP is simply unannotated, not "internet".

DHCP option fingerprints reuse the shared codecs: ihu_sniff.read_pcap /
parse_ip_header and hotspot_host.parse_dhcp (DRY — do not reimplement).

IPv6 frames are counted wholesale under "ipv6" (no ip.src but an ipv6.src);
next-header dissection is deliberately out of scope. TCP flag names overlap
(SYN counts inside SYN-ACK etc.) — this is an inventory, not a state machine.
"""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPDIR = os.path.join(REPO, "artifacts", "captures")
TSHARK = "/usr/sbin/tshark"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ihu_sniff import read_pcap, parse_ip_header

# NOTE: hotspot_host.parse_dhcp is NOT reused here — it speaks a synthetic
# dialect (its own build_dhcp layout: xid/flags/seconds/client_ip then
# options) that does not match RFC 2131 wire packets (op/htype/hlen/hops/
# xid/secs/flags/ciaddr.../magic@236/options@240). Verified against the real
# car's DISCOVER in E-20261215-212340.pcap. Hence the local standard parser.

DHCP_MAGIC = b"\x63\x82\x53\x63"

# RFC 2131/2132 wire layout (parse_dhcp_wire, _dhcp_options,
# fingerprint_options).
DHCP_MIN_LEN = 241          # op..magic (240 B) + at least one option byte
DHCP_XID_OFF = 4            # xid at bytes 4:8
DHCP_XID_END = 8
DHCP_CIADDR_OFF = 12        # ciaddr at bytes 12:16
DHCP_CIADDR_END = 16
DHCP_YIADDR_OFF = 16        # yiaddr at bytes 16:20
DHCP_YIADDR_END = 20
DHCP_CHADDR_OFF = 28        # chaddr MAC at bytes 28:34
DHCP_CHADDR_END = 34
DHCP_MAGIC_OFFSET = 236     # magic cookie at bytes 236:240
DHCP_OPTIONS_OFFSET = 240   # option TLVs start at byte 240
DHCP_OPT_END = 255          # option code: End
# Identification-relevant option codes (kept by fingerprint_options):
DHCP_OPT_HOST_NAME = 12
DHCP_OPT_MSG_TYPE = 53
DHCP_OPT_PARAM_REQ = 55
DHCP_OPT_VENDOR_CLASS = 60
DHCP_OPT_CLIENT_ID = 61
DHCP_PORT_SERVER = 67       # UDP ports DHCP uses
DHCP_PORT_CLIENT = 68

# IP/UDP wire facts (parse_ip_header feeds these).
IPPROTO_UDP = 17
UDP_SPORT_OFF = 0           # UDP header: sport at 0:2, dport at 2:4
UDP_SPORT_END = 2
UDP_DPORT_OFF = 2
UDP_DPORT_END = 4
UDP_HEADER_LEN = 8

# Address-rendering facts (hex_to_ip, _count_tcp_flow).
IPV4_OCTETS = 4             # a dotted quad has 4 octets
IPV4_OCTET_MAX = 255
IPV4_HEX_LEN = 8            # 4 octets rendered as 8 hex digits
IPV4_HEX_PAIR_STARTS = (0, 2, 4, 6)
HEX_BASE = 16

KNOWN_ROLES = {
    "10.42.0.1": "laptop-ap",          # our NM hotspot address
    "10.42.0.161": "unit-on-our-ap",   # car lease on our AP (measured)
    "192.168.55.1": "car-hotspot-router",
    "172.20.10.1": "iphone-gateway",
    "198.51.100.42": "honeypot-pin",
    "192.0.32.9": "ftp-placeholder",   # TEST-NET-1 boot SYN target
}

# One tshark pass: fields come back tab-separated, empty where absent.
FIELDS = [
    "frame.time_epoch", "ip.src", "ip.dst", "ip.proto",
    "ipv6.src", "ipv6.dst",
    "tcp.srcport", "tcp.dstport", "tcp.len", "tcp.flags",
    "udp.dstport", "dns.qry.name", "dns.flags.response", "dns.a",
    "tls.handshake.type", "tls.handshake.extensions_server_name",
]

PROTO_NAMES = {"1": "icmp", "6": "tcp", "17": "udp"}

# tshark fields that must be read as single values: nested dissection (e.g. an
# ICMP error embedding the original query) makes tshark comma-join outer+inner
# values ("1,17", "10.42.0.1,10.42.0.161"); the OUTER value comes first.
# dns.qry.name is deliberately NOT here: multi-question mDNS frames carry
# comma-joined question lists that the query branch splits itself.
SINGLE_FIELDS = ("ip.src", "ip.dst", "ip.proto", "ipv6.src", "ipv6.dst",
                 "tcp.srcport", "tcp.dstport", "tcp.len", "tcp.flags",
                 "udp.dstport", "dns.flags.response",
                 "tls.handshake.type")


def _first(v):
    return v.split(",")[0] if v else ""


def is_response(v):
    """tshark renders FT_BOOLEAN as True/False on some paths and 1/0 on
    others; dns.flags.response arrives as 'False'/'True' (measured on
    frame 85 of ihu-20261213-173058.pcap)."""
    return v in ("1", "True")


def split_names(v):
    """tshark comma-joins multi-question (mDNS) and multi-value fields."""
    return [n for n in v.split(",") if n]


def role_of(ip):
    """Known-role label for a measured address, or "" (no inference)."""
    return KNOWN_ROLES.get(ip, "")


def hex_to_ip(v):
    """DNS 'A' answer value -> dotted quad, else None.

    tshark 4.6.10 renders dns.a as dotted-quad; older paths emitted hex
    bytes (3412f30b = 52.18.243.11). Accept both.
    """
    v = v.strip()
    if "." in v:
        parts = v.split(".")
        if len(parts) == IPV4_OCTETS and all(p.isdigit()
                and 0 <= int(p) <= IPV4_OCTET_MAX for p in parts):
            return v
        return None
    h = v.replace(":", "")
    if len(h) != IPV4_HEX_LEN:
        return None
    try:
        return ".".join(str(int(h[i:i + 2], HEX_BASE)) for i in IPV4_HEX_PAIR_STARTS)
    except ValueError:
        return None


def fingerprint_options(opts):
    """DHCP options dict (code -> raw bytes) -> readable fingerprint.

    Keeps only identification-relevant codes: 53 message type, 55 parameter
    request list, 60 vendor class, 61 client identifier, 12 host name.
    """
    fp = {}
    if DHCP_OPT_MSG_TYPE in opts:
        fp["type"] = opts[DHCP_OPT_MSG_TYPE][0]
    if DHCP_OPT_PARAM_REQ in opts:
        fp["param_req"] = list(opts[DHCP_OPT_PARAM_REQ])
    if DHCP_OPT_VENDOR_CLASS in opts:
        fp["vendor"] = opts[DHCP_OPT_VENDOR_CLASS].decode("ascii", "replace")
    if DHCP_OPT_CLIENT_ID in opts:
        fp["client_id"] = opts[DHCP_OPT_CLIENT_ID].hex()
    if DHCP_OPT_HOST_NAME in opts:
        fp["hostname"] = opts[DHCP_OPT_HOST_NAME].decode("ascii", "replace")
    return fp


def _dhcp_options(payload):
    """Walk RFC 2131 option TLVs from byte 240; stop at End (255) or truncation."""
    opts, i = {}, DHCP_OPTIONS_OFFSET
    while i < len(payload):
        code = payload[i]
        if code == DHCP_OPT_END:
            break
        if i + 2 > len(payload):
            break
        length = payload[i + 1]
        value = payload[i + 2:i + 2 + length]
        if len(value) != length:
            break
        opts[code] = value
        i += 2 + length
    return opts


def parse_dhcp_wire(payload):
    """RFC 2131 wire parser: op(0) xid(4:8) secs(8:10) flags(10:12)
    ciaddr(12:16) yiaddr(16:20) chaddr(28:34) magic(236:240) options(240+).
    Returns None when the magic cookie is absent (not a DHCP payload)."""
    if len(payload) < DHCP_MIN_LEN or payload[0] not in (1, 2):
        return None
    if payload[DHCP_MAGIC_OFFSET:DHCP_OPTIONS_OFFSET] != DHCP_MAGIC:
        return None
    return {"op": payload[0],
            "xid": payload[DHCP_XID_OFF:DHCP_XID_END].hex(),
            "ciaddr": ".".join(str(b)
                               for b in payload[DHCP_CIADDR_OFF:DHCP_CIADDR_END]),
            "yiaddr": ".".join(str(b)
                               for b in payload[DHCP_YIADDR_OFF:DHCP_YIADDR_END]),
            "chaddr": payload[DHCP_CHADDR_OFF:DHCP_CHADDR_END].hex(),
            "options": _dhcp_options(payload)}


def dhcp_fingerprints(path):
    """Walk the pcap directly (shared reader); fingerprint every DHCP packet
    on ports 67/68 in either direction (standard wire format)."""
    out = []
    for ts, payload in read_pcap(path):
        ip = parse_ip_header(payload)
        if not ip:
            continue
        proto, src, dst, rest = ip
        if proto != IPPROTO_UDP or len(rest) < UDP_HEADER_LEN + 2:
            continue
        sport = int.from_bytes(rest[UDP_SPORT_OFF:UDP_SPORT_END], "big")
        dport = int.from_bytes(rest[UDP_DPORT_OFF:UDP_DPORT_END], "big")
        if (sport not in (DHCP_PORT_SERVER, DHCP_PORT_CLIENT)
                or dport not in (DHCP_PORT_SERVER, DHCP_PORT_CLIENT)):
            continue
        req = parse_dhcp_wire(rest[UDP_HEADER_LEN:])
        if not req:
            continue
        fp = fingerprint_options(req["options"])
        out.append({"ts": ts, "src": src, "dst": dst,
                    "op": req["op"], "xid": req["xid"],
                    "chaddr": req["chaddr"], "ciaddr": req["ciaddr"],
                    "type": fp.get("type"), "options": fp})
    return out


def _tshark_output(path):
    """One tshark pass over the pcap; raw tab-separated fields output."""
    cmd = [TSHARK, "-r", path, "-T", "fields"]
    for f in FIELDS:
        cmd += ["-e", f]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def _row(line):
    """One tshark output line -> field dict, single-value fields normalized."""
    row = dict(zip(FIELDS, line.split("\t")))
    for name in SINGLE_FIELDS:
        row[name] = _first(row[name])
    return row


def _proto_name(row, src):
    if row["ip.proto"]:
        return PROTO_NAMES.get(row["ip.proto"], f"proto-{row['ip.proto']}")
    if src:
        return "ipv6"
    return "non-ip"


def _count_dns(row, src, dns_q, dns_a, mdns_q):
    if row["dns.qry.name"]:
        response = is_response(row["dns.flags.response"])
        if not response:
            for name in split_names(row["dns.qry.name"]):
                dns_q[(src, name)] += 1
                if row["udp.dstport"] == "5353":
                    mdns_q[name] += 1
    # dns.a lives on response frames, which often carry NO echoed
    # question name — keep this independent of the qry.name gate.
    if row["dns.a"] and is_response(row["dns.flags.response"]):
        for h in split_names(row["dns.a"]):
            ip = hex_to_ip(h)
            if ip:
                dns_a[(src, ip)] += 1


def _count_tcp_flow(row, src, dst, flows):
    if row["ip.proto"] == "6" and row["tcp.dstport"]:
        key = f"{src}:{row['tcp.srcport']} -> {dst}:{row['tcp.dstport']}"
        f = flows.setdefault(key, {"n": 0, "bytes": 0, "flags": Counter()})
        f["n"] += 1
        f["bytes"] += int(row["tcp.len"] or 0)
        flags = int(row["tcp.flags"] or "0", HEX_BASE)
        for bit, name in (("0x02", "SYN"), ("0x10", "ACK"), ("0x04", "RST"),
                          ("0x18", "PSH-ACK"), ("0x11", "FIN-ACK")):
            if flags & int(bit, HEX_BASE) == int(bit, HEX_BASE):
                f["flags"][name] += 1


def _record_hello(row, src, dst, hellos):
    if row["ip.proto"] == "6" and row["tls.handshake.type"] == "1":
        hellos.append({"src": src, "dst": dst,
                       "dstport": row["tcp.dstport"],
                       "sni": row["tls.handshake.extensions_server_name"],
                       "tcp.len": int(row["tcp.len"] or 0)})


def inventory_one(path):
    protos, talkers, listeners = Counter(), Counter(), Counter()
    dns_q, dns_a, mdns_q = Counter(), Counter(), Counter()
    flows = {}
    hellos = []
    n = 0
    first = last = None
    for line in _tshark_output(path).splitlines():
        if not line.strip():
            continue
        row = _row(line)
        n += 1
        t = float(row["frame.time_epoch"] or 0)
        first = t if first is None else min(first, t)
        last = t if last is None else max(last, t)
        src = row["ip.src"] or row["ipv6.src"]
        dst = row["ip.dst"] or row["ipv6.dst"]
        protos[_proto_name(row, src)] += 1
        if src:
            talkers[src] += 1
        if dst:
            listeners[dst] += 1
        _count_dns(row, src, dns_q, dns_a, mdns_q)
        _count_tcp_flow(row, src, dst, flows)
        _record_hello(row, src, dst, hellos)
    return {
        "file": os.path.basename(path),
        "path": path,
        "packets": n,
        "first_epoch": first,
        "last_epoch": last,
        "protocols": dict(protos),
        "talkers": {ip: {"n": c, "role": role_of(ip)}
                    for ip, c in talkers.most_common()},
        "listeners": {ip: {"n": c, "role": role_of(ip)}
                      for ip, c in listeners.most_common()},
        "dns_queries": {f"{src} -> {name}": c
                        for (src, name), c in dns_q.most_common()},
        "dns_answers": {f"{src} -> {ip}": c
                        for (src, ip), c in dns_a.most_common()},
        "mdns_queries": dict(mdns_q.most_common()),
        "tcp_flows": {k: {"n": v["n"], "bytes": v["bytes"], "flags": dict(v["flags"])}
                      for k, v in sorted(flows.items(), key=lambda kv: -kv[1]["n"])},
        "tls_client_hellos": hellos,
        "dhcp": dhcp_fingerprints(path),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", help="one pcap path")
    ap.add_argument("--all", action="store_true",
                    help="every *.pcap in artifacts/captures")
    ap.add_argument("--json", help="write the full inventory JSON to this path")
    args = ap.parse_args()
    if args.file:
        paths = [args.file]
    else:
        paths = sorted(os.path.join(CAPDIR, f)
                       for f in os.listdir(CAPDIR) if f.endswith(".pcap"))
    inv = [inventory_one(p) for p in paths]
    for one in inv:
        print(f"{one['file']}: {one['packets']} pkts, protos={one['protocols']}, "
              f"talkers={len(one['talkers'])}, tcp_flows={len(one['tcp_flows'])}, "
              f"tls_hellos={len(one['tls_client_hellos'])}, dhcp={len(one['dhcp'])}")
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w") as fh:
            json.dump({"captures": inv}, fh, indent=1)
        print(f"json: {args.json}")


if __name__ == "__main__":
    main()
