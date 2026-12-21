#!/usr/bin/env python3
"""Tests for the DHCP codec in tools/hotspot_host.py: DISCOVER parsing,
OFFER/ACK building, pool address helper. Offline, no privileges, no radio."""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from tools import hotspot_host as h


class DhcpCodecTests(unittest.TestCase):
    def test_discover_roundtrip(self):
        req = h.build_dhcp(b"\xde\xad\xbe\xef", h.DISCOVER, "192.168.55.77",
                           {h.OPT_MASK: h.mask_to_bytes(28),
                            h.OPT_LEASE: struct.pack("!I", 600)})
        p = h.parse_dhcp(req)
        self.assertEqual(p["type"], h.DISCOVER)
        self.assertEqual(p["client_ip"], b"\xc0\xa87M")      # 192.168.55.77
        self.assertEqual(p["options"][h.OPT_MASK], h.mask_to_bytes(28))
        self.assertEqual(struct.unpack("!I", p["options"][h.OPT_LEASE])[0], 600)

    def test_offer_echoes_xid_and_carries_mask_lease_host(self):
        req = h.build_dhcp(b"\xaa\xbb\xcc\xdd", h.DISCOVER, "192.168.55.12",
                           {h.OPT_MASK: h.mask_to_bytes(24)})
        q = h.parse_dhcp(h.offer_for(h.parse_dhcp(req), 28, 600, "ihu-hotspot"))
        self.assertEqual(q["type"], h.OFFER)
        self.assertEqual(q["xid"], b"\xaa\xbb\xcc\xdd")
        self.assertEqual(struct.unpack("!I", q["options"][h.OPT_MASK])[0],
                         0xFFFFFFF0)
        self.assertEqual(struct.unpack("!I", q["options"][h.OPT_LEASE])[0], 600)
        self.assertEqual(q["options"][h.OPT_HOST].decode(), "ihu-hotspot")

    def test_ack_confirms_requested_address(self):
        req = h.build_dhcp(b"\x01\x02\x03\x04", h.REQUEST, "192.168.55.100",
                           {h.OPT_MASK: h.mask_to_bytes(28)})
        a = h.parse_dhcp(h.ack_for(h.parse_dhcp(req), 600))
        self.assertEqual(a["type"], h.ACK)
        self.assertEqual(a["options"][3], b"\xc0\xa87d")   # 192.168.55.100

    def test_parse_rejects_short_packet(self):
        self.assertIsNone(h.parse_dhcp(b"\x00\x01"))

    def test_net_addr(self):
        self.assertEqual(h.net_addr("192.168.55.1/28"), ("192.168.55.1", 28))
        self.assertEqual(h.net_addr("10.0.0.1"), ("10.0.0.1", 24))


class DhcpWatchTests(unittest.TestCase):
    def test_dhcp_ports_are_the_standard_pair(self):
        # Grounding 2026-12-16: every real lease runs 67<->68; the old
        # (211, 614) watcher never saw a standard client's DISCOVER.
        self.assertEqual(h.DHCP_PORTS, (67, 68))

    def test_tap_filter_covers_both_dhcp_legs(self):
        # Client sends 68->67, server answers 67->68: one port matches both.
        self.assertEqual(h.dhcp_tap_filter(), "udp port 67")


if __name__ == "__main__":
    unittest.main()
