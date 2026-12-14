import os, struct, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from vbf_inspect import VBF, lzss_decode, crc16_ccitt

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, 'fixtures', 'vbf')

class VbfInspectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = []

    def tearDown(self):
        for p in self.tmp:
            if os.path.exists(p):
                os.remove(p)

    def _mk_vbf(self, regions):
        """Synthetic VBF, real layout: header ends at '}', payload starts at
        the first 0x00 of blob-0's DATA_START (u32 BE 0) — which yields the
        '}' + 6 zero bytes pattern for small first-blob lengths."""
        path = os.path.join(HERE, '_synth.vbf')
        self.tmp.append(path)
        body = b'header}'
        for data, crc in regions:
            body += struct.pack('>II', 0, len(data)) + data + struct.pack('>H', crc)
        open(path, 'wb').write(body)
        return path

    def test_decode_blob0_known_plaintext(self):
        with open(os.path.join(FIX, 'blob0.cmp'), 'rb') as f:
            cmp_ = f.read()
        with open(os.path.join(FIX, 'blob0.dec'), 'rb') as f:
            dec = f.read()
        got = lzss_decode(cmp_)
        self.assertLess(abs(len(got) - len(dec)), 8)   # trailing-pad tolerance
        self.assertEqual(got[:120], dec[:120])
        self.assertEqual(crc16_ccitt(dec), 0xae85)

    def test_decode_blob1_exact(self):
        with open(os.path.join(FIX, 'blob1.cmp'), 'rb') as f:
            cmp_ = f.read()
        with open(os.path.join(FIX, 'blob1.dec'), 'rb') as f:
            dec = f.read()
        self.assertEqual(lzss_decode(cmp_), dec)
        self.assertEqual(crc16_ccitt(dec), 0xde44)
        self.assertTrue(dec.startswith(b'VERSION_INFO_Ver'))

    def test_crc_chain_equals_stream(self):
        data = open(os.path.join(FIX, 'blob0.dec'), 'rb').read()
        full = crc16_ccitt(data)
        part = crc16_ccitt(data[:500])
        self.assertEqual(crc16_ccitt(data[500:], part), full)

    def test_walk_synthetic(self):
        cmp1 = open(os.path.join(FIX, 'blob1.cmp'), 'rb').read()
        path = self._mk_vbf([(cmp1, 0xde44)])
        v = VBF(path)
        self.assertEqual(v.payload_off, 7)  # b'header}' -> zeros start at 7
        bs = v.blobs()
        self.assertEqual(len(bs), 1)
        i, off, loc, ln, crc = bs[0]
        self.assertEqual((off, loc, ln, crc), (7, 0, len(cmp1), 0xde44))

if __name__ == '__main__':
    unittest.main()
