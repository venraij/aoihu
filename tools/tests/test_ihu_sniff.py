import argparse
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ihu_sniff as S


class TestCaptureCommand(unittest.TestCase):
    def test_capture_stays_on_tcpdump_with_bpf_filter_last(self):
        args = argparse.Namespace(iface="wlp195s0", ap="10.42.0.1")
        cmd = S.tcpdump_cmd(args, "/tmp/whatever.pcap")
        # tshark writes pcapng by default; the built-in reader only parses
        # classic pcap, so capture must stay on tcpdump.
        self.assertEqual(os.path.basename(cmd[0]), "tcpdump")
        self.assertIn("-w", cmd)
        # -Y is a read-side display filter; it once swallowed -w and broke
        # the generated capture command (2026-12-16 review).
        self.assertNotIn("-Y", cmd)
        self.assertEqual(cmd[-1], S.bpf_filter("10.42.0.1"))


class TestDhcpWatchPorts(unittest.TestCase):
    def test_bpf_keeps_dhcp_on_standard_port(self):
        bpf = S.bpf_filter("10.42.0.1")
        self.assertIn("udp port 67", bpf)
        # 211/614 were a non-collision guess; grounding on 2026-12-16 showed
        # zero packets there and every real lease on 67<->68.
        self.assertNotIn("211", bpf)
        self.assertNotIn("614", bpf)

    def test_dhcp_txt_matcher_fires_on_standard_ports(self):
        live = "IP 10.42.0.161.68 > 10.42.0.1.67: BOOTP/DHCP, Request from 0"
        self.assertIsNotNone(S.DHCP_TXT_RE.search(live))
        dead = "IP 10.42.0.161.5153 > 10.42.0.1.211: BOOTP/DHCP, Request from 0"
        self.assertIsNone(S.DHCP_TXT_RE.search(dead))


if __name__ == "__main__":
    unittest.main()
