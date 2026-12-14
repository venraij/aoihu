import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from sha256sums import Record, parse, slots, verify

FIX = os.path.join(os.path.dirname(__file__), 'fixtures',
                   'sha256sums_europe_head.txt')
REAL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..',
                                    'artifacts', 'europe',
                                    'SHA256SUMS_from_volume.txt'))


class ParseTest(unittest.TestCase):
    def test_head_fixture(self):
        recs = parse(FIX)
        self.assertEqual(len(recs), 8)
        r = recs[0]
        self.assertIsInstance(r, Record)
        self.assertEqual((r.tree, r.market, r.package, r.region, r.category),
                         ('MAP_DATA', 'EU', 'APL', '', ''))
        self.assertEqual(r.name, 'POIMETA2.CSV')
        self.assertEqual((r.date, r.time), ('01/17/2023', '10:35:28'))
        self.assertEqual(r.size, 4019)
        self.assertEqual(r.sha256,
                         '0ce9381ae2db1e4d16f7cfcaf9076c314a7d06775d642212ebe5ffa90c2a9518')

    @unittest.skipUnless(os.path.exists(REAL), 'europe artifact present')
    def test_real_file(self):
        recs = parse(REAL)
        self.assertEqual(len(recs), 577)
        self.assertEqual(sum(r.size for r in recs), 63_362_663_663)
        trees = {}
        for r in recs:
            trees[r.tree] = trees.get(r.tree, 0) + 1
        self.assertEqual(trees, {'MAP_DATA': 577})
        pkgs = {}
        for r in recs:
            pkgs[r.package] = pkgs.get(r.package, 0) + 1
        self.assertEqual(pkgs, {'EU_904': 560, 'WOM_900': 7, '': 6,
                                'APP_999': 3, 'APL': 1})
        ur146 = [r for r in recs if r.region == 'EU_UR146_BE-LU-NL']
        self.assertEqual(len(ur146), 47)
        # every record has a 64-hex sha256 and positive size
        for r in recs:
            self.assertEqual(len(r.sha256), 64)
            int(r.sha256, 16)
            self.assertGreater(r.size, 0)


class VerifyTest(unittest.TestCase):
    def _manifest(self, tmp, rows):
        path = os.path.join(tmp, 'SHA256SUMS.TXT')
        with open(path, 'w') as fh:
            for row in rows:
                fh.write(';'.join(row) + '\n')
        return path

    def test_verify_counts(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            good = b'good content'
            bad = b'other content'
            gh = hashlib.sha256(good).hexdigest()
            bh = hashlib.sha256(bad).hexdigest()
            open(os.path.join(tmp, 'GOOD.BIN'), 'wb').write(good)
            with open(os.path.join(tmp, 'BADSZ.BIN'), 'wb') as fh:
                fh.write(bad)   # right hash, wrong size in manifest
            with open(os.path.join(tmp, 'BADHASH.BIN'), 'wb') as fh:
                fh.write(b'x' * len(good))  # wrong hash
            m = self._manifest(tmp, [
                ('MAP_DATA', 'EU', 'APL', '', '', 'GOOD.BIN', '01/01/2023', '00:00:00',
                 str(len(good)), gh),
                ('MAP_DATA', 'EU', 'APL', '', '', 'BADSZ.BIN', '01/01/2023', '00:00:00',
                 str(len(good)), bh),
                ('MAP_DATA', 'EU', 'APL', '', '', 'BADHASH.BIN', '01/01/2023', '00:00:00',
                 str(len(good)), gh),
                ('MAP_DATA', 'EU', 'APL', '', '', 'GONE.BIN', '01/01/2023', '00:00:00',
                 '10', gh),
            ])
            matched, sz_mm, hash_mm, missing = verify(m, tmp)
            self.assertEqual(matched, 1)
            self.assertEqual(sz_mm, 1)
            self.assertEqual(hash_mm, 1)
            self.assertEqual(missing, 1)


class SlotsTest(unittest.TestCase):
    def test_slots(self):
        data = bytes(i % 256 for i in range(512 * 8 + 8))
        s = slots(data)
        self.assertEqual(len(s), 513)
        self.assertEqual(s[0], bytes(range(8)))
        self.assertEqual(s[512], bytes(i % 256 for i in range(512 * 8, 512 * 8 + 8)))

    def test_slots_partial_tail(self):
        s = slots(b'ABCDEFGH' + b'XYZ')
        self.assertEqual(len(s), 2)
        self.assertEqual(s[1], b'XYZ')


if __name__ == '__main__':
    unittest.main()