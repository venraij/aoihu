import io, os, subprocess, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from map_enc import KEY_NDS, NDS_MAGIC, TRAILER, check_struct, family, xor, xor_stream

TOOL = os.path.join(os.path.dirname(__file__), '..', 'map_enc.py')


class XorStreamTest(unittest.TestCase):
    def test_matches_bytewise(self):
        data = bytes((i * 31 + 7) % 256 for i in range(1000))
        for off in (0, 1, 5):
            got = io.BytesIO()
            xor_stream(io.BytesIO(data), got, KEY_NDS, off=off)
            want = bytes(b ^ KEY_NDS[(off + i) % 8] for i, b in enumerate(data))
            self.assertEqual(got.getvalue(), want, f'off={off}')

    def test_multichunk(self):
        data = bytes((i * 13) % 256 for i in range(10_000))
        got = io.BytesIO()
        xor_stream(io.BytesIO(data), got, KEY_NDS, chunk=64)
        want = bytes(b ^ KEY_NDS[i % 8] for i, b in enumerate(data))
        self.assertEqual(got.getvalue(), want)


class FamilyTest(unittest.TestCase):
    def test_families(self):
        self.assertEqual(family('ROOT.NDS.enc')[0], 'nds')
        self.assertEqual(family('MAP_DATA.NDS.enc')[0], 'nds')
        self.assertEqual(family('x/y/FOO.ZCF.enc')[0], 'nds')
        self.assertEqual(family('FREQ_LUX_GED.FCF.enc')[0], 'nds')
        self.assertEqual(family('sha256sums.txt.enc')[0], 'nds')
        self.assertEqual(family('PICTURE.BMP.enc')[0], 'bmp')
        self.assertEqual(family('DBINFO.ME.enc')[0], 'dbinfo')
        self.assertEqual(family('RANDOM.BIN.enc')[0], 'unknown')


class CheckStructTest(unittest.TestCase):
    def test_trailer_and_magic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, 'ROOT.NDS')
            with open(p, 'wb') as fh:
                fh.write(NDS_MAGIC + b'x' * 100 + TRAILER)
            self.assertEqual(check_struct(p, 'nds'), (True, True))
            with open(p, 'wb') as fh:
                fh.write(NDS_MAGIC + b'x' * 100 + b'\0' * 8)
            self.assertEqual(check_struct(p, 'nds'), (False, True))
            with open(p, 'wb') as fh:
                fh.write(NDS_MAGIC + b'x' * 100 + TRAILER)
            self.assertEqual(check_struct(p, 'dbinfo'), (True, None))


class DecryptZipTest(unittest.TestCase):
    def test_decrypt_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            # synthetic NDS member: magic + payload + trailer, XOR'd
            pt = NDS_MAGIC + b'hello map world' + b'\0' * 20 + TRAILER
            enc = xor(pt, KEY_NDS)
            zpath = os.path.join(tmp, 'test.zip')
            with zipfile.ZipFile(zpath, 'w') as zf:
                zf.writestr('ROOT.NDS.enc', enc)
                zf.writestr('PICTURE.BMP.enc', b'\xa5' * 64)   # no key -> raw
                zf.writestr('NOTES.TXT', b'ignored')            # not .enc
            outdir = os.path.join(tmp, 'out')
            r = subprocess.run(
                [sys.executable, TOOL, 'decrypt-zip', zpath, '-o', outdir,
                 '--verify'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('trailer OK 1/2', r.stdout)
            self.assertIn('raw copies 1', r.stdout)
            self.assertEqual(open(os.path.join(outdir, 'ROOT.NDS'), 'rb').read(), pt)
            self.assertEqual(open(os.path.join(outdir, 'PICTURE.BMP'), 'rb').read(),
                             b'\xa5' * 64)
            self.assertFalse(os.path.exists(os.path.join(outdir, 'NOTES.TXT')))

    def test_encrypt_roundtrip_cli(self):
        pt = (NDS_MAGIC + b'self-made payload' + b'\0' * 24 + TRAILER)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, 'MYFILE.NDS')
            open(src, 'wb').write(pt)
            r = subprocess.run([sys.executable, TOOL, 'encrypt', src],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            ct = open(src + '.enc', 'rb').read()
            self.assertEqual(ct, xor(pt, KEY_NDS))
            r = subprocess.run([sys.executable, TOOL, 'decrypt', src + '.enc'],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(open(src + '.enc'[: -4], 'rb').read(), pt)

    def test_encrypt_no_key_family_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, 'PICTURE.BMP')
            open(src, 'wb').write(b'BM' + b'\0' * 62)
            r = subprocess.run([sys.executable, TOOL, 'encrypt', src],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('no key', r.stderr)

    def test_pack_zip_roundtrip(self):
        pt1 = NDS_MAGIC + b'my custom tiles' + b'\0' * 8 + TRAILER
        pt2 = b'0123456789abcdef' * 4   # sha256sums.txt
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, 'payload')
            os.makedirs(src)
            open(os.path.join(src, 'MYTILES.NDS'), 'wb').write(pt1)
            open(os.path.join(src, 'sha256sums.txt'), 'wb').write(pt2)
            zpath = os.path.join(tmp, 'mine.zip')
            r = subprocess.run([sys.executable, TOOL, 'pack-zip', src, '-o', zpath],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('2 member(s)', r.stdout)
            with zipfile.ZipFile(zpath) as zf:
                self.assertEqual(sorted(zf.namelist()),
                                 ['MYTILES.NDS.enc', 'sha256sums.txt.enc'])
                self.assertEqual(zf.read('MYTILES.NDS.enc'), xor(pt1, KEY_NDS))
            back = os.path.join(tmp, 'back')
            r = subprocess.run([sys.executable, TOOL, 'decrypt-zip', zpath,
                                '-o', back, '--verify'],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(open(os.path.join(back, 'MYTILES.NDS'), 'rb').read(), pt1)
            self.assertEqual(open(os.path.join(back, 'sha256sums.txt'), 'rb').read(), pt2)
            self.assertIn('trailer OK 1/2', r.stdout)

    def test_pack_zip_no_key_family_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, 'payload')
            os.makedirs(src)
            open(os.path.join(src, 'PICTURE.BMP'), 'wb').write(b'BM' + b'\0' * 62)
            zpath = os.path.join(tmp, 'mine.zip')
            r = subprocess.run([sys.executable, TOOL, 'pack-zip', src, '-o', zpath],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('no key', r.stderr)


if __name__ == '__main__':
    unittest.main()