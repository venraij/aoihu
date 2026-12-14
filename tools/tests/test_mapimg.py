import os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from mapimg import Fat32

BPS, SPC, RSVD, NFAT, FATSZ = 512, 8, 4, 2, 16      # 1 cluster = 4 KiB
ROOTCLUS = 2

def build_image(files):
    """files: {name83: bytes}. Root dir in cluster 2, file clusters from 3."""
    clus, fat_sz = BPS * SPC, FATSZ * BPS
    data_start = (RSVD + NFAT * FATSZ) * BPS
    n_clus = {n: (len(d) + clus - 1) // clus or 1 for n, d in files.items()}
    # root dir occupies cluster 2 at data_start; file data starts at cluster 3
    img = bytearray(b'\0' * (data_start + clus * (2 + sum(n_clus.values()))))
    # boot sector
    img[0:3] = b'\xeb\x58\x90'
    img[3:11] = b'MKTEST  '
    struct.pack_into('<H', img, 11, BPS)
    img[13] = SPC
    struct.pack_into('<H', img, 14, RSVD)
    img[16] = NFAT
    struct.pack_into('<H', img, 22, FATSZ)
    struct.pack_into('<I', img, 36, FATSZ)
    struct.pack_into('<I', img, 44, ROOTCLUS)
    img[0x36:0x3e] = b'TESTLAB '
    img[0x52:0x5a] = b'FAT32   '
    # FSInfo (sector 1)
    img[BPS:BPS+4] = b'RRaA'
    img[BPS+484:BPS+488] = b'rrAa'
    # FAT: reserved entries (real HDD2 image: F8, FF) + root cluster EOC-like,
    # then chain for each file, contiguous from cluster 3
    fat_off = RSVD * BPS
    struct.pack_into('<I', img, fat_off + 0 * 4, 0x0FFFFFF8)
    struct.pack_into('<I', img, fat_off + 1 * 4, 0x0FFFFFFF)
    struct.pack_into('<I', img, fat_off + 2 * 4, 0x0FFFFFFF)
    c = 3
    for name, data in files.items():
        nc = n_clus[name]
        for i in range(nc):
            nxt = 0x0FFFFFF8 if i == nc - 1 else c + i + 1
            struct.pack_into('<I', img, fat_off + c * 4 + i * 4, nxt)
        c += nc
    # root directory entries (SFN only)
    root_off = data_start
    c = 3
    for i, (name, data) in enumerate(files.items()):
        e = root_off + i * 32
        n = name.ljust(11, b' ')
        img[e:e+11] = n[:8] + n[8:11]
        img[e+11] = 0x20
        struct.pack_into('<H', img, e+20, 0)            # cluster hi
        struct.pack_into('<H', img, e+26, c)            # cluster lo
        struct.pack_into('<I', img, e+28, len(data))
        c += n_clus[name]
    img[root_off + len(files) * 32] = 0                  # end marker
    # file data: cluster 3 onwards (root dir cluster sits at data_start)
    off = data_start + clus
    for name, data in files.items():
        img[off:off+len(data)] = data
        off += clus * n_clus[name]
    return bytes(img)

class MapImgTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, 'img.bin')
        self.files = {b'HELLO   TXT': b'hello fat32!',
                      b'BIG     DAT': bytes(range(256)) * 30}   # 7.5 KiB
        with open(self.path, 'wb') as f:
            f.write(build_image(self.files))

    def test_bpb(self):
        with Fat32(self.path) as v:
            self.assertEqual((v.bps, v.spc, v.rsvd, v.nfats, v.fatsz),
                             (BPS, SPC, RSVD, NFAT, FATSZ))
            self.assertEqual(v.rootclus, ROOTCLUS)

    def test_ls(self):
        with Fat32(self.path) as v:
            entries = {n: (a, s) for n, a, c, s in v.listdir(v.rootclus)}
            self.assertEqual(entries[b'HELLO   TXT'], (0x20, 12))
            self.assertEqual(entries[b'BIG     DAT'], (0x20, 7680))

    def test_read_roundtrip(self):
        with Fat32(self.path) as v:
            data = v.read_path(v.rootclus, b'BIG     DAT')
            self.assertEqual(data, bytes(range(256)) * 30)

    def test_chain_end(self):
        with Fat32(self.path) as v:
            self.assertEqual(v.next_clus(2), 0x0FFFFFFF)   # root dir: single cluster, unchained in FAT

if __name__ == '__main__':
    unittest.main()