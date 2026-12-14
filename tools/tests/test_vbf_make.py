import os, random, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from vbf_make import lzss_encode, make_vbf
from vbf_inspect import lzss_decode, crc16_ccitt, VBF

class VbfMakeTest(unittest.TestCase):
    def test_roundtrip_random(self):
        rnd = random.Random(1234)
        data = bytes(rnd.randrange(256) for _ in range(4096))
        self.assertEqual(lzss_decode(lzss_encode(data)), data)

    def test_roundtrip_structured_compresses(self):
        data = (b'SQLite format 3\x00' + b'\x1f\x2e\x3d' * 900 +
                b'gdb_version1.1.1.1363' * 40)
        enc = lzss_encode(data)
        self.assertEqual(lzss_decode(enc), data)
        self.assertLess(len(enc), len(data))

    def test_roundtrip_1024_clash(self):
        # match at distance exactly 1024 -> position field 0 -> terminator clash;
        # encoder must emit literal there instead
        data = bytes(range(256)) * 4 + b'\xAA' * 16
        self.assertEqual(lzss_decode(lzss_encode(data)), data)

    def test_roundtrip_empty_small(self):
        for n in (0, 1, 7, 100):
            data = b'x' * n
            self.assertEqual(lzss_decode(lzss_encode(data)), data)

    def test_make_verify_container(self):
        import tempfile
        payload = (b'PAYLOAD-VBF-TEST ' + os.urandom(0) + b'ABC' * 500)
        blob = make_vbf(payload, '31667039', 'AA', 0x48)
        with tempfile.NamedTemporaryFile(suffix='.vbf', delete=False) as tf:
            tf.write(blob)
        path = tf.name
        self.addCleanup(os.remove, path)
        v = VBF(path)
        self.assertEqual(v.fields['sw_part_number'], '"31667039"')
        bs = v.blobs()
        self.assertEqual(len(bs), 2)
        i, off, loc, ln, want = bs[1]
        self.assertEqual(loc, 0x48)
        raw = open(path, 'rb').read()
        dec = lzss_decode(raw[off + 8: off + 8 + ln])
        self.assertEqual(dec, payload)
        self.assertEqual(crc16_ccitt(dec), want)
        info_dec = lzss_decode(raw[bs[0][1] + 8: bs[0][1] + 8 + bs[0][3]])
        self.assertIn(b'file_checksum = 0x00000000', info_dec)
        self.assertEqual(crc16_ccitt(info_dec), bs[0][4])
        import zlib
        got = zlib.crc32(raw[v.payload_off:]) & 0xFFFFFFFF
        self.assertEqual(int(v.fields['file_checksum'], 16), got)

if __name__ == '__main__':
    unittest.main()
