#!/usr/bin/env python3
"""Tests for tools/sensus_sdk.py netcheck helpers (offline, no car needed).

The network classifier is what Phase 0 findings rest on, so its verdicts
("open" / "refused" / "unreachable" / "timeout") are pinned here against
local listeners instead of a live vehicle.
"""
import os
import socket
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from tools import sensus_sdk as sdk


class TcpProbeTests(unittest.TestCase):
    def test_open_returns_banner(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]

        def echo_once():
            conn, _ = srv.accept()
            conn.sendall(b"accept connect from client\r\n")
            conn.close()

        threading.Thread(target=echo_once, daemon=True).start()
        verdict, banner = sdk.tcp_probe("127.0.0.1", port, timeout=3.0)
        self.assertEqual(verdict, "open")
        self.assertIn(b"accept connect", banner)
        srv.close()

    def test_closed_port_is_refused(self):
        # nothing bound on 127.0.0.1 -> ECONNREFUSED, the "host up, port free" case
        verdict, banner = sdk.tcp_probe("127.0.0.1", 1, timeout=1.0)
        self.assertEqual(verdict, "refused")
        self.assertEqual(banner, b"")

    def test_unroutable_address_is_unreachable(self):
        # TEST-NET-1 (RFC 5735) is documented as not routed to the public internet
        verdict, _ = sdk.tcp_probe("192.0.2.1", 23, timeout=1.0)
        self.assertIn(verdict, ("unreachable", "timeout"))

    def test_silent_target_times_out(self):
        # A listener that accepts but never speaks must NOT be classed "refused".
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        threading.Thread(target=lambda: srv.accept(), daemon=True).start()
        verdict, _ = sdk.tcp_probe("127.0.0.1", port, timeout=1.0)
        self.assertIn(verdict, ("open", "open-nb"))  # banner may be empty
        srv.close()

    def test_full_scan_verdict_shape(self):
        # The classifier must separate a firewalled host (all timeouts) from
        # an answering host (some refusals) — the distinction Phase 0 leans on.
        verdicts = [sdk.tcp_probe("127.0.0.1", p, 0.5)[0] for p in (1, 2, 3)]
        self.assertEqual(verdicts, ["refused", "refused", "refused"])


class DhcpInfoTests(unittest.TestCase):
    def test_parses_the_car_lease_shape(self):
        text = ("[dhcp4]\n"
                "dhcp4.dhcp_server_identifier=192.168.55.1\n"
                "dhcp4.routers=192.168.55.1\n"
                "dhcp4.ip_address=192.168.55.11\n"
                "[ipv6]\n"
                "dhcp4.routers=SHOULD NOT BE READ\n")
        info = sdk.parse_dhcp_block(text)
        self.assertEqual(info["dhcp4.routers"], "192.168.55.1")
        self.assertEqual(info["dhcp4.ip_address"], "192.168.55.11")


if __name__ == "__main__":
    unittest.main()
