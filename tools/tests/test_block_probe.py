#!/usr/bin/env python3
"""Tests for tools/block_probe.py (8-byte block-cipher known-plaintext
probes).  Synthetic tests need no artifacts; real-file tests skip when
the Europe artifacts are absent."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from tools import block_probe as bp

ART = os.path.join(os.path.dirname(__file__), '..', '..', 'artifacts')
ART = os.path.abspath(ART)
BE_ENC = f'{ART}/europe/benelux_enc/DBINFO.ME.enc'
BE_PT = os.path.join(ART, 'europe', 'BE-LU-NL_1560.DBINFO')
HAS_REAL = os.path.exists(BE_ENC) and os.path.exists(BE_PT)


def synthetic_affine(seed=42, npts=416, flip=False):
    """Random GF(2)-affine map + random points; optionally flip one bit
    of output row 0 of point 0 (making it non-affine)."""
    rng = random.Random(seed)
    A = [[rng.randint(0, 1) for _ in range(64)] for _ in range(64)]
    K = [rng.randint(0, 1) for _ in range(64)]

    def aff(u):
        b = bp.bits64(u)
        out = 0
        for r in range(64):
            v = K[r]
            for c in range(64):
                v ^= A[r][c] & b[c]
            out |= v << (63 - r)
        return out.to_bytes(8, 'big')

    pts = [rng.randbytes(8) for _ in range(npts)]
    tgts = [aff(p) for p in pts]
    if flip:
        t = bytearray(tgts[0])
        t[0] ^= 0x80                     # row 0 (MSB-first)
        tgts[0] = bytes(t)
    return pts, tgts


class Gf2Test(unittest.TestCase):
    def test_unique_solution(self):
        # x62 = 1, x63 ^ x62 = 1  ->  x63 = 0;  k = 0
        rows = [(0b11, 1), (0b10, 1), (1 << 64, 0)]
        rank, ok = bp.gf2_solve(rows)
        self.assertTrue(ok)
        self.assertEqual(rank, 3)          # x62, x63, k

    def test_inconsistent(self):
        rows = [(0b1, 0), (0b1, 1)]        # x63 = 0 and x63 = 1
        rank, ok = bp.gf2_solve(rows)
        self.assertFalse(ok)


class AffineTest(unittest.TestCase):
    def test_synthetic_affine_consistent(self):
        pts, tgts = synthetic_affine()
        res = bp.affine_test(pts, tgts)
        self.assertTrue(all(ok for _, ok, _ in res),
                        'synthetic affine map must be consistent')

    def test_synthetic_nonaffine_inconsistent(self):
        pts, tgts = synthetic_affine(flip=True)
        res = bp.affine_test(pts, tgts)
        self.assertTrue(any(not ok for _, ok, _ in res),
                        'one flipped output bit must break consistency')


class PairsTest(unittest.TestCase):
    @unittest.skipUnless(HAS_REAL, 'Europe artifacts absent')
    def test_be_block_counts(self):
        C, P, ks, U, W = bp.load_pairs(BE_ENC, BE_PT)
        self.assertEqual(len(C), 417)          # 3,336 B
        self.assertEqual(len(P), 417)
        self.assertEqual(ks[0].hex(), '80787f22bb1be594')
        fams = bp.families(C, P, ks, U, W)
        self.assertEqual(len(fams['cfb'][0]), 416)
        self.assertEqual(len(fams['cbc'][0]), 416)
        self.assertEqual(len(fams['pfst'][0]), 416)

    @unittest.skipUnless(HAS_REAL, 'Europe artifacts absent')
    def test_be_cbc_family_nonaffine(self):
        C, P, ks, U, W = bp.load_pairs(BE_ENC, BE_PT)
        res = bp.affine_test(U, C[1:])
        self.assertTrue(all(not ok for _, ok, _ in res),
                        'DBINFO BE must be non-affine (all 64 rows)')

    @unittest.skipUnless(HAS_REAL, 'Europe artifacts absent')
    def test_pad_convention(self):
        # BE stick 3,333 B -> PKCS#7 pad 3 -> 3,336
        C, P, ks, U, W = bp.load_pairs(BE_ENC, BE_PT)
        raw = open(BE_PT, 'rb').read()
        self.assertEqual(len(raw), 3333)
        self.assertEqual(P[-1], raw[3328:3333] + b'\x03\x03\x03')


if __name__ == '__main__':
    unittest.main()