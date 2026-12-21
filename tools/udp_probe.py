#!/usr/bin/env python3
"""
udp_probe.py — protocol-specific UDP probe against the joined unit.

Closes the bounded gap in docs/updates/ihu-inplace-access.md Q1 pass 6: generic-UDP
silence does not rule out services that answer well-formed queries. Sends real
queries on a CONNECTED socket per probe (ECONNREFUSED on recv = ICMP
port-unreachable = closed-but-alive).

    python3 tools/udp_probe.py --ip 10.42.0.161 --timeout 5

Verdicts per port: reply | unreachable | timeout. Read-only toward the unit;
needs the car joined to our AP (variant scripts) first.
"""

import argparse
import errno
import socket
import struct


def dns_query(name, tid=0x1234):
    """RFC1035 query: header + one question (type A, class IN)."""
    q = struct.pack("!HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    for label in name.split("."):
        q += bytes([len(label)]) + label.encode("ascii")
    return q + struct.pack("!HH", 1, 1)


def mdns_query(service, tid=0x0000):
    """mDNS question for <service>._tcp.local, PTR — the shape the unit's boot
    scan uses (TYPE 0x0c, CLASS 0x0001)."""
    q = struct.pack("!HHHHHH", tid, 0x0000, 1, 0, 0, 0)
    full = f"{service}._tcp.local"
    head, _, tail = full.partition(".")
    q += bytes([len(head)]) + head.encode("ascii")
    for label in tail.split("."):
        q += bytes([len(label)]) + label.encode("ascii")
    return q + struct.pack("!HH", 0x0C, 0x0001)


def ntp_query():
    """48 B NTP client packet, LI/VN/Mode = 0/3/3 (byte 0x23)."""
    return struct.pack("!BBBB", 0x23, 0, 0, 0) + b"\x00" * 44


PROBES = [("dns", 53, dns_query("cnep.volvocars.com")),
          ("mdns", 5353, mdns_query("_smb")),
          ("ntp", 123, ntp_query())]


def probe(ip, port, packet, timeout):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((ip, port))
    s.settimeout(timeout)
    try:
        s.send(packet)
        data = s.recv(2048)
        return f"reply ({len(data)} B)"
    except ConnectionRefusedError:
        return "unreachable (ICMP port-unreachable => closed-but-alive)"
    except (socket.timeout, TimeoutError):
        return "timeout (filtered or silent)"
    except OSError as e:
        if e.errno == errno.EHOSTUNREACH:
            return "unreachable (ICMP host-unreachable => no ARP/route)"
        return f"error ({e})"
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ip", default="10.42.0.161")
    ap.add_argument("--timeout", type=float, default=5.0)
    args = ap.parse_args()
    for name, port, packet in PROBES:
        print(f"{name} :{port} -> {probe(args.ip, port, packet, args.timeout)}")


if __name__ == "__main__":
    main()