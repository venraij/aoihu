import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import udp_probe as U


class TestPacketBuilders(unittest.TestCase):
    def test_dns_query_shape(self):
        q = U.dns_query("cnep.volvocars.com")
        # tid + flags 0x0100 (RD) + QDCOUNT 1 + AN/NS/AR 0
        self.assertEqual(q[:12], struct.pack("!HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0))
        self.assertIn(b"\x04cnep", q)
        self.assertIn(b"\x09volvocars", q)
        self.assertTrue(q.endswith(struct.pack("!HH", 1, 1)))  # QTYPE A, QCLASS IN

    def test_mdns_query_shape(self):
        q = U.mdns_query("_smb")
        self.assertEqual(q[:12], struct.pack("!HHHHHH", 0x0000, 0x0000, 1, 0, 0, 0))
        self.assertIn(b"\x04_smb", q)
        self.assertIn(b"\x04_tcp", q)
        self.assertIn(b"\x05local", q)
        # The unit's boot scan uses PTR with the cache-flush QM class 0x0001
        # (docs/updates/research-bonjour-smb-ports.md).
        self.assertTrue(q.endswith(struct.pack("!HH", 0x0C, 0x0001)))

    def test_ntp_query_shape(self):
        q = U.ntp_query()
        self.assertEqual(len(q), 48)
        self.assertEqual(q[0], 0x23)  # LI=0, VN=3, Mode=3 (client request)


if __name__ == "__main__":
    unittest.main()