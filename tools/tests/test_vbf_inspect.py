import os, struct, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from vbf_inspect import VBF, lzss_decode, crc16_ccitt, eof_exact, parse_description, filemap_report

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, 'fixtures', 'vbf')

def lzss_literal_store(data):
    """All-literal LZSS stream (flag=1 + 8-bit byte per literal), MSB-first.
    Valid input for lzss_decode (its EOF handling terminates the stream).
    Test fixtures only."""
    bits = []
    for byte in data:
        bits.append(1)
        bits.extend((byte >> s) & 1 for s in range(7, -1, -1))
    out = bytearray()
    for i in range(0, len(bits), 8):
        b = 0
        for bit in bits[i:i + 8]:
            b = (b << 1) | bit
        out.append(b)
    return bytes(out)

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
        with open(os.path.join(FIX, 'blob0.txt'), 'rb') as f:
            dec = f.read()
        got = lzss_decode(cmp_)
        self.assertLess(abs(len(got) - len(dec)), 8)   # trailing-pad tolerance
        self.assertEqual(got[:120], dec[:120])
        self.assertEqual(crc16_ccitt(dec), 0xae85)

    def test_decode_blob1_exact(self):
        with open(os.path.join(FIX, 'blob1.cmp'), 'rb') as f:
            cmp_ = f.read()
        with open(os.path.join(FIX, 'blob1.ini'), 'rb') as f:
            dec = f.read()
        self.assertEqual(lzss_decode(cmp_), dec)
        self.assertEqual(crc16_ccitt(dec), 0xde44)
        self.assertTrue(dec.startswith(b'VERSION_INFO_Ver'))

    def test_crc_chain_equals_stream(self):
        data = open(os.path.join(FIX, 'blob0.txt'), 'rb').read()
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

    def test_eof_exact_true_on_synth(self):
        path = self._mk_vbf([(b'hello', 0)])
        self.assertTrue(eof_exact(VBF(path)))

    def test_eof_exact_false_with_trailing_bytes(self):
        path = self._mk_vbf([(b'hello', 0)])
        with open(path, 'ab') as f:
            f.write(b'\x00\x00')
        self.assertFalse(eof_exact(VBF(path)))

    def test_eof_exact_false_when_truncated(self):
        path = self._mk_vbf([(b'hello', 0), (b'world', 0)])
        size = os.path.getsize(path)
        with open(path, 'r+b') as f:
            f.truncate(size - 1)
        self.assertFalse(eof_exact(VBF(path)))

    def test_parse_description_joins_split_chunks(self):
        # chunk boundaries split a value mid-token (A=0C000|000) exactly as the
        # real IHU 3.0 description blocks do; the parser must concatenate the
        # quoted chunks raw before splitting on commas.
        text = ('vbf_version = 2.5;\r\nheader {\r\n'
                '    description = {\r\n'
                '        "TEST_PRODUCT",\r\n'
                '        "M=01,Z=00000064,W=001,V=123,S=01,N=00000001,'
                'B=Blk0,L=0000000A,A=0C000"\r\n'
                '        "000,C=AAAAAAAA,P=,F=f0.bin,a=00000000,'
                'l=0000000A,i=00000000"\r\n'
                '    };\r\n'
                '    sw_part_number = "99999999";\r\n'
                '}\r\n')
        product, header, blocks, files = parse_description(text)
        self.assertEqual(product, "TEST_PRODUCT")
        self.assertEqual(header["M"], "01")
        self.assertEqual(blocks[0]["B"], "Blk0")
        self.assertEqual(blocks[0]["L"], "0000000A")
        self.assertEqual(blocks[0]["A"], "0C000000")   # mid-token join reassembled
        self.assertEqual(files[0]["F"], "f0.bin")
        self.assertEqual(files[0]["l"], "0000000A")    # lowercase l, not uppercase L
        self.assertEqual(files[0]["i"], "00000000")

    def test_filemap_report_on_synthetic(self):
        desc = ('vbf_version = 2.5;\r\nheader {\r\n'
                '    description = {\r\n'
                '        "TEST_PRODUCT",\r\n'
                '        "M=01,Z=0000000A,W=001,V=0,S=01,N=00000001,'
                'B=Blk0,L=0000000A,A=00000000,C=00000000,P=,F=f0.bin,"\r\n'
                '        "a=00000000,l=0000000A,i=00000000"\r\n'
                '    };\r\n'
                '}\r\n').encode('latin1')
        comp0 = lzss_literal_store(desc)
        path = self._mk_vbf([(comp0, crc16_ccitt(desc)), (b'X' * 10, 0)])
        v = VBF(path)
        product, header, blocks, files = filemap_report(v)
        self.assertEqual(product, "TEST_PRODUCT")
        self.assertEqual(blocks[0]["B"], "Blk0")
        self.assertEqual(files[0]["F"], "f0.bin")

if __name__ == '__main__':
    unittest.main()
