import struct
import unittest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mdns_responder as M

def labels(name):
    out = b""
    for lab in name.split("."):
        out += bytes([len(lab)]) + lab.encode()
    return out + b"\x00"

def build_query(names, qd):
    # uncompressed query variant (synthetic) — rd bit set like bonjour QM;
    # each question record carries the 4 B tail (TYPE 0x000c + 00 01) the
    # car emits (byte layout verified from the pcap DNS messages 2026-12-15)
    return (b"\x124" + struct.pack("!HHHHH", 0x0080, qd, 0, 0, 0) +
            b"".join(labels(n) + b"\x0c\x00\x01" for n in names))

# the car's ACTUAL question packet (UDP DNS payload), bytes verified raw from
# artifacts/captures/ihu-20261213-173058.pcap 2026-12-15: 7 questions, RFC1035
# message compression (only _ftp._tcp.local spelled out, the rest first-label
# + 2-byte 0xC0 pointer); each record = NAME TERM TYPE(2) + 0x0001.
CAR_QM = bytes.fromhex(
 "000000000007000000000000"
 "045f667470045f746370056c6f63616c00" "0c0001"
 "045f6e6673c011" "00" "0c0001"
 "0b5f6166706f766572746370c011" "00" "0c0001"
 "045f736d62c011" "00" "0c0001"
 "095f736674702d737368c011" "00" "0c0001"
 "085f77656264617673c011" "00" "0c0001"
 "075f776562646176c011" "00" "0c0001")


class TestWalk(unittest.TestCase):
    def test_real_car_query_walks(self):
        qs = [q for q, _ in M.walk_questions(CAR_QM)]
        self.assertEqual(len(qs), 7)
        self.assertEqual(qs[0], "_ftp._tcp.local")
        self.assertIn("_smb._tcp.local", qs)
        self.assertIn("_webdav._tcp.local", qs)

    def test_build_answer_fires_on_real_bytes(self):
        pkt, an = M.build_answer(CAR_QM, b"\x00\x00", "IHUShare",
                                 ["_smb._tcp.local"])
        self.assertIsNotNone(pkt)
        self.assertEqual(an, 3)
        flags, qd, ans = struct.unpack("!3H", pkt[2:8])
        self.assertEqual(flags, 0x8400)         # AA|RD, real avahi answer header
        self.assertEqual(qd, 0)
        self.assertEqual(ans, 3)

    def test_uncompressed_synth_query_matches_too(self):
        q = build_query(["_smb._tcp.local", "_ftp._tcp.local"], 2)
        pkt, an = M.build_answer(q, b"\x124", "IHUShare", ["_smb._tcp.local"])
        self.assertIsNotNone(pkt)

    def test_no_match(self):
        q = build_query(["_http._tcp.local"], 1)
        pkt, recs = M.build_answer(q, b"\x0001", "X", ["_smb._tcp.local"])
        self.assertIsNone(pkt)

    def test_answer_records_parse_back(self):
        pkt, an = M.build_answer(CAR_QM, b"\x00\x00", "IHUShare",
                                 ["_smb._tcp.local"])
        i = 12
        recs = []
        for _ in range(3):
            labs = []
            while pkt[i]:
                ln = pkt[i]
                labs.append(pkt[i + 1:i + 1 + ln].decode())
                i += 1 + ln
            i += 1
            typ = pkt[i]                                  # TYPE(1)
            cls = int.from_bytes(pkt[i + 1:i + 3], "big")  # CLASS(2)
            ttl = int.from_bytes(pkt[i + 3:i + 7], "big")  # TTL(4)
            rdlen = int.from_bytes(pkt[i + 7:i + 9], "big")
            rdata = pkt[i + 9:i + 9 + rdlen]
            recs.append((".".join(labs), typ, cls, ttl, rdata))
            i += 9 + rdlen
        self.assertEqual(recs[0][0], "_smb._tcp.local")
        self.assertEqual(recs[0][1], 0x21)                        # PTR
        self.assertEqual(recs[0][3], 120)
        self.assertEqual(recs[0][4].rstrip(b"\x00"),
                         b"\x08IHUShare\x04_smb\x04_tcp\x05local")
        self.assertEqual(recs[1][0], "IHUShare._smb._tcp.local")
        self.assertEqual(recs[1][1], 0x0c)                         # TXT
        self.assertIn(b"port=139", recs[1][4])
        self.assertIn(b"path=/", recs[2][4])
        self.assertEqual(i, len(pkt))    # walk lands exactly at EOF


if __name__ == "__main__":
    unittest.main()
