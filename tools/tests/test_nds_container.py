import os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from nds_container import (MAGIC, MAGIC2, TYPE_NDS, TYPE_DB, UNIVERSAL_TAIL,
                           TRAILER, DB_FIELD48, parse, NdsContainer)

ART = os.path.join(os.path.dirname(__file__), '..', '..', 'artifacts')
MAP_DEC = os.path.join(ART, 'map_full')


def build_container(type_word, file_id, group, n_blocks, field48=b'\0' * 8,
                    trailer=TRAILER):
    """Synthetic container: 8 B file header + n_blocks × 4 KiB blocks.

    The 64 B header spans the file header plus the first 56 B of block 1.
    """
    header = (MAGIC + MAGIC2 + type_word + file_id + b'\0' * 8 + group
              + field48 + UNIVERSAL_TAIL)
    body = bytearray(b'\xAA' * (n_blocks * 4096))
    body[:56] = header[8:]
    if trailer:
        body[-8:] = trailer
    return header[:8] + bytes(body)


class NdsContainerTest(unittest.TestCase):
    def test_nds_synthetic(self):
        path = self._write(build_container(
            TYPE_NDS, bytes.fromhex('ef39d0c76c75f73e'),
            bytes.fromhex('ab6ae3411e43ca12'), 2))
        c = parse(path)
        self.assertTrue(c.header.magic_ok)
        self.assertTrue(c.header.magic2_ok)
        self.assertEqual(c.header.type_name, 'NDS')
        self.assertEqual(c.header.file_id, bytes.fromhex('ef39d0c76c75f73e'))
        self.assertEqual(c.header.group, bytes.fromhex('ab6ae3411e43ca12'))
        self.assertTrue(c.header.universal_ok)
        self.assertEqual(c.size, 8 + 2 * 4096)
        self.assertEqual(c.blocks, 2)
        self.assertEqual(c.geometry, '8+4096N')
        self.assertTrue(c.trailer_ok)

    def test_db_synthetic(self):
        path = self._write(build_container(
            TYPE_DB, bytes.fromhex('ea5bbb3a28b4dac5'),
            bytes.fromhex('7f5a06b9639e3344'), 3, field48=DB_FIELD48))
        c = parse(path)
        self.assertEqual(c.header.type_name, 'db')
        self.assertEqual(c.header.field48, DB_FIELD48)
        self.assertEqual(c.blocks, 3)
        self.assertTrue(c.trailer_ok)

    def test_bad_trailer(self):
        path = self._write(build_container(
            TYPE_NDS, b'\0' * 8, b'\0' * 8, 1, trailer=b'\0' * 8))
        c = parse(path)
        self.assertFalse(c.trailer_ok)

    def test_too_small(self):
        path = self._write(b'\0' * 64)
        with self.assertRaises(ValueError):
            parse(path)

    def _write(self, data):
        import tempfile
        self.dir = getattr(self, 'dir', None) or tempfile.mkdtemp()
        self.path = os.path.join(self.dir, f'c{len(data)}.bin')
        with open(self.path, 'wb') as f:
            f.write(data)
        return self.path


@unittest.skipUnless(os.path.isdir(MAP_DEC), 'map_dec artifacts not present')
class NdsContainerArtifactsTest(unittest.TestCase):
    """Every decrypted delivery member must parse with magic + trailer OK."""

    def test_all_members(self):
        names = sorted(n for n in os.listdir(MAP_DEC)
                       if n.endswith(('.NDS', '.db')))
        self.assertGreaterEqual(len(names), 6)
        for name in names:
            with self.subTest(name=name):
                c = parse(os.path.join(MAP_DEC, name))
                self.assertTrue(c.header.magic_ok, name)
                self.assertTrue(c.header.universal_ok, name)
                self.assertTrue(c.trailer_ok, name)
                if c.geometry == '8+4096N':
                    self.assertEqual(c.blocks, (c.size - 8) // 4096, name)


if __name__ == '__main__':
    unittest.main()