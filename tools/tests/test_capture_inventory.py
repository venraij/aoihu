import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import capture_inventory as CI

CAP = os.path.join(os.path.dirname(__file__), "..", "..",
                   "artifacts", "captures", "ihu-20261213-173058.pcap")


class TestHexToIp(unittest.TestCase):
    def test_measured_vectors(self):
        # Both values appear in real answers: 3412f30b = 52.18.243.11
        # (Cloudflare IP of the c3 chain), 0a2a0001 = 10.42.0.1 (our seed).
        self.assertEqual(CI.hex_to_ip("3412f30b"), "52.18.243.11")
        self.assertEqual(CI.hex_to_ip("0a2a0001"), "10.42.0.1")
        # tshark 4.6.10 renders dns.a as dotted-quad instead.
        self.assertEqual(CI.hex_to_ip("10.42.0.1"), "10.42.0.1")

    def test_malformed_is_none(self):
        self.assertIsNone(CI.hex_to_ip("3412f3"))
        self.assertIsNone(CI.hex_to_ip("zzzzzzzz"))
        self.assertIsNone(CI.hex_to_ip("10.42.0.999"))


class TestRoleOf(unittest.TestCase):
    def test_known_roles(self):
        self.assertEqual(CI.role_of("10.42.0.1"), "laptop-ap")
        self.assertEqual(CI.role_of("10.42.0.161"), "unit-on-our-ap")

    def test_unknown_stays_unlabelled(self):
        self.assertEqual(CI.role_of("52.18.243.11"), "")


class TestFirstValue(unittest.TestCase):
    """Nested dissection (ICMP error embedding the original query) makes
    tshark comma-join outer+inner field values; the outer value comes first.
    Measured on ihu-20261213-173058.pcap frames 18/25/64/126/130/139/185."""

    def test_outer_value_wins(self):
        self.assertEqual(CI._first("1,17"), "1")
        self.assertEqual(CI._first("10.42.0.1,10.42.0.161"), "10.42.0.1")
        self.assertEqual(CI._first(""), "")


class TestParseDhcpWire(unittest.TestCase):
    def _packet(self, chaddr=bytes.fromhex("021b441112aa"),
                opts=b"\x35\x01\x01" + b"\x37\x03\x01\x03\x06"
                     + b"\x3c\x04\x57\x69\x6e\x64" + b"\xff"):
        pkt = bytearray(240)
        pkt[0] = 1                            # BOOTREQUEST
        pkt[4:8] = b"\xde\xad\xbe\xef"        # xid
        pkt[8:10] = b"\x00\x04"               # secs
        pkt[12:16] = b"\x00\x00\x00\x00"      # ciaddr
        pkt[28:34] = chaddr
        pkt[236:240] = b"\x63\x82\x53\x63"    # magic cookie
        pkt[240:] = opts
        return bytes(pkt)

    def test_discover_fingerprints(self):
        p = CI.parse_dhcp_wire(self._packet())
        self.assertIsNotNone(p)
        self.assertEqual(p["op"], 1)
        self.assertEqual(p["xid"], "deadbeef")
        self.assertEqual(p["chaddr"], "021b441112aa")
        fp = CI.fingerprint_options(p["options"])
        self.assertEqual(fp["type"], 1)                    # 53 DISCOVER
        self.assertEqual(fp["param_req"], [1, 3, 6])       # 55
        self.assertEqual(fp["vendor"], "Wind")             # 60

    def test_missing_magic_cookie_rejected(self):
        pkt = bytearray(self._packet())
        pkt[236:240] = b"\x00" * 4
        self.assertIsNone(CI.parse_dhcp_wire(bytes(pkt)))


class TestBooleanAndMultiValue(unittest.TestCase):
    def test_is_response_accepts_both_renderings(self):
        self.assertTrue(CI.is_response("1"))
        self.assertTrue(CI.is_response("True"))
        self.assertFalse(CI.is_response("0"))
        self.assertFalse(CI.is_response("False"))
        self.assertFalse(CI.is_response(""))

    def test_split_names_splits_comma_joined_questions(self):
        # Frame 85 of ihu-20261213-173058.pcap: tshark comma-joins the 7
        # mDNS questions of one frame into a single field value.
        v = ("_ftp._tcp.local,_nfs._tcp.local,_smb._tcp.local")
        self.assertEqual(CI.split_names(v),
                         ["_ftp._tcp.local", "_nfs._tcp.local",
                          "_smb._tcp.local"])
        self.assertEqual(CI.split_names(""), [])


class TestFingerprintOptions(unittest.TestCase):
    def test_identifying_options_survive(self):
        opts = {53: b"\x03",                      # REQUEST
                55: bytes([1, 3, 6, 15, 33, 44, 46, 47]),
                60: b"MSFT 5.0",
                61: bytes.fromhex("00010203aabbcc"),
                12: b"ihu-test",
                54: b"\x0a\x2a\x00\x01"}          # irrelevant code, dropped
        fp = CI.fingerprint_options(opts)
        self.assertEqual(fp["type"], 3)
        self.assertEqual(fp["param_req"], [1, 3, 6, 15, 33, 44, 46, 47])
        self.assertEqual(fp["vendor"], "MSFT 5.0")
        self.assertEqual(fp["client_id"], "00010203aabbcc")
        self.assertEqual(fp["hostname"], "ihu-test")
        self.assertNotIn(54, fp)


@unittest.skipUnless(os.path.isfile(CAP), "capture artifact not present")
class TestGoldenCapture(unittest.TestCase):
    """Golden numbers from docs/updates/ihu-inplace-access.md Q1 pass 4:
    208 UDP / 7 ICMP / 0 TCP in the 2026-12-13 join capture (222 packets
    total; the remainder is non-IP/ARP)."""

    CAP2 = os.path.join(os.path.dirname(__file__), "..", "..",
                        "artifacts", "captures", "C-20261214-204058.pcap")

    def test_protocol_counts(self):
        inv = CI.inventory_one(CAP)
        self.assertEqual(inv["packets"], 222)
        self.assertEqual(inv["protocols"].get("udp"), 208)
        self.assertEqual(inv["protocols"].get("icmp"), 7)
        self.assertEqual(inv["protocols"].get("tcp", 0), 0)

    def test_mdns_multi_question_frame(self):
        # Frame 85: ONE IPv6 mDNS frame carries SEVEN comma-joined questions
        # (measured: _ftp/_nfs/_afpovertcp/_smb/_sftp-ssh/_webdavs/_webdav).
        # Regression lock: dns.qry.name must not be _first()'d away.
        inv = CI.inventory_one(CAP)
        self.assertEqual(
            set(inv["mdns_queries"]),
            {"_ftp._tcp.local", "_nfs._tcp.local", "_afpovertcp._tcp.local",
             "_smb._tcp.local", "_sftp-ssh._tcp.local", "_webdavs._tcp.local",
             "_webdav._tcp.local"})

    def test_dns_queries_surface(self):
        # Regression lock: dns.flags.response arrives as "False", so a
        # =="0" comparison silently dropped every query (found 2026-12-16).
        inv = CI.inventory_one(CAP)
        self.assertGreater(len(inv["dns_queries"]), 0)
        self.assertIn("10.42.0.161 -> cnep.volvocars.com", inv["dns_queries"])

    def test_dns_answers_surface(self):
        # Regression lock: response frames often carry no echoed question
        # name; dns.a must be counted independently of qry.name (C-run with
        # our seeded A->10.42.0.1 answers).
        if not os.path.isfile(self.CAP2):
            self.skipTest("C-run artifact not present")
        inv = CI.inventory_one(self.CAP2)
        seeded = [k for k in inv["dns_answers"] if k.startswith("10.42.0.1 -> ")]
        self.assertTrue(seeded, inv["dns_answers"])


if __name__ == "__main__":
    unittest.main()
