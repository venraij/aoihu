#!/usr/bin/env python3
"""Known-plaintext probes for the Sensus 8-byte-block-cipher track
(DBINFO.ME.enc family).

The stick/HDD ships `DBINFO.ME.enc` alongside its plaintext (the stick
`*.DBINFO`).  With both in hand, every 8-byte block gives a known
(input, output) pair of the block function E, under one of three mode
hypotheses (all consistent with the observed padding + feedback
structure; see docs/navigation/dbinfo-me-keystream.md):

  CFB-outer : E(C_{j-1}) = ks_j            ks_j = enc_j ^ pt_j
  CBC       : D(C_j)    = P_j ^ C_{j-1}
  P-first   : E(P_j)    = C_j ^ C_{j-1}

Subcommands
  pairs   pair families + size/ks stats
  affine  GF(2) affinity test per output row (consistent <=> affine on
          the points; a real Feistel/S-box cipher is inconsistent)
  sweep   standard-cipher candidates x key candidates:
            DES/Blowfish/CAST5  via `cryptography` (DES through the
            TripleDES-EDE K-K-K degeneracy)
            RC2/RC5/IDEA/SEED   via openssl legacy provider
  iv      IV-naturality filter: CBC gives IV = D_K(C_0) ^ P_0, CFB gives
          IV = D_K(ks_0); a correct key yields a "natural" IV.

Pad convention: PKCS#7-style, pad = 8 - (len(pt) % 8) bytes of that
value (BE 3,333 -> 3,336 = +3; DE 2,236 -> 2,240 = +4).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

PAD_UNITS = 8

# ----------------------------------------------------------------- data ---

def load_pairs(enc_path: str, pt_path: str):
    """Return (C, P, ks, U, W) block lists from ciphertext + plaintext."""
    enc = open(enc_path, 'rb').read()
    raw = open(pt_path, 'rb').read()
    pad = PAD_UNITS - (len(raw) % PAD_UNITS)
    pt = raw + bytes([pad]) * pad
    assert len(pt) == len(enc), f'{len(pt)} != {len(enc)}'
    C = [enc[i:i + PAD_UNITS] for i in range(0, len(enc), PAD_UNITS)]
    P = [pt[i:i + PAD_UNITS] for i in range(0, len(pt), PAD_UNITS)]
    ks = [bytes(a ^ b for a, b in zip(C[j], P[j])) for j in range(len(C))]
    U = [bytes(a ^ b for a, b in zip(P[j], C[j - 1]))
         for j in range(1, len(C))]          # CBC family inputs
    W = [bytes(a ^ b for a, b in zip(C[j], C[j - 1]))
         for j in range(1, len(C))]          # P-first family targets
    return C, P, ks, U, W


def families(C, P, ks, U, W):
    """name -> (inputs, targets) for the three mode hypotheses."""
    return {
        'cfb':  (C[:-1], ks[1:]),            # E(C_{j-1}) = ks_j
        'cbc':  (U, C[1:]),                  # D(u_j) = C_j
        'pfst': (P[1:], W),                  # E(P_j) = C_j ^ C_{j-1}
    }


# ------------------------------------------------------------- GF(2) -----

def bits64(b: bytes):
    """MSB-first bit list of an 8-byte block."""
    v = int.from_bytes(b, 'big')
    return [(v >> (63 - i)) & 1 for i in range(64)]


def gf2_solve(rows):
    """rows: list of (coeff_int, rhs_bit).  Returns (rank, consistent).

    inconsistent == some 0 = 1 equation survived elimination."""
    pivots = {}
    for coeff, rhs in rows:
        r, h = coeff, rhs
        while r:
            b = r.bit_length() - 1
            if b in pivots:
                pc, ph = pivots[b]
                r ^= pc
                h ^= ph
            else:
                pivots[b] = (r, h)
                break
        else:
            if h:
                return len(pivots), False
    return len(pivots), True


def affine_rows(inputs, targets, row):
    """Equations for one output row: target_j[row] = M[row].input_j ^ k."""
    rows = []
    for j, inp in enumerate(inputs):
        coeff = 0
        for c, bit in enumerate(bits64(inp)):
            if bit:
                coeff |= 1 << (63 - c)
        coeff |= 1 << 64                       # dedicated constant slot
        t = targets[j]
        rows.append((coeff, (t[row // 8] >> (7 - row % 8)) & 1))
    return rows


def affine_test(inputs, targets):
    """Per-row consistency.  Returns list of (row, consistent, rank)."""
    out = []
    for row in range(64):
        rank, ok = gf2_solve(affine_rows(inputs, targets, row))
        out.append((row, ok, rank))
    return out


# ------------------------------------------------------------- ciphers ---

def _ciphers_py():
    from cryptography.hazmat.primitives.ciphers import (
        Cipher, algorithms as algos, modes)

    def mk(aname, key, dec):
        if aname == 'DES':
            a = algos.TripleDES(key * 3)          # K-K-K degeneracy
        elif aname == 'Blowfish':
            a = algos.Blowfish(key)
        elif aname == 'CAST5':
            a = algos.CAST5(key)
        else:
            raise ValueError(aname)
        c = Cipher(a, modes.ECB())
        return c.decryptor() if dec else c.encryptor()
    return mk


def _openssl(alg, kh, data, dec=False, cnf=None):
    env = dict(os.environ)
    if cnf:
        env['OPENSSL_CONF'] = cnf
    cmd = ['openssl', 'enc', alg, '-K', kh, '-nopad']
    if dec:
        cmd.insert(1, '-d')
    r = subprocess.run(cmd, input=data, capture_output=True, env=env)
    return r.stdout


LEGACY_CNF = """openssl_conf = ossl
[ossl]
providers = p
[p]
legacy = l
[l]
activate = 1
"""


def ensure_legacy_cnf(path):
    if not os.path.exists(path):
        with open(path, 'w') as f:
            f.write(LEGACY_CNF)
    return path


# ---------------------------------------------------------------- CLI -----

def cmd_pairs(args):
    C, P, ks, U, W = load_pairs(args.enc, args.pt)
    print(f'blocks: {len(C)}  (enc {len(C) * 8} B, pt {len(C) * 8} B '
          f'after pad)')
    print(f'ks[0:8]  = {ks[0].hex()}')
    zero = sum(1 for k in ks if k == bytes(8))
    print(f'zero ks blocks: {zero}')
    for name, (inp, tgt) in families(C, P, ks, U, W).items():
        print(f'family {name}: {len(inp)} pairs')


def cmd_affine(args):
    C, P, ks, U, W = load_pairs(args.enc, args.pt)
    fams = families(C, P, ks, U, W)
    if args.family:
        fams = {args.family: fams[args.family]}
    for name, (inp, tgt) in fams.items():
        res = affine_test(inp, tgt)
        bad = [r for r, ok, _ in res if not ok]
        print(f'{name}: {len(inp)} points, {len(bad)}/64 rows '
              f'{"AFFINE" if not bad else "non-affine"}'
              + (f' (failing rows: {bad[:8]}...)' if bad else ''))


NAT_KEYS = {
    'nds-key': '921bb96a64e019af',
    'bmp-key': 'b4c5e4b2ac0d5250',
    'ks0': None,                       # filled at runtime
    'enc0': None,
    'trailer': '1688cbb06ea51fe7',
    'nds-univ': '4deb2c8fc5c61c4b',
    'nds-magic': 'fd2b1503cc064d0e',
    'fcf-magic': '22153531562ddbd3',
    'zcf-magic': 'fee22be2d139491f',
    'bmp-head': '19f55a158ba996fd',
    'bmp-tail': '27dd3a4199704cd6',
    'DBINFO.ME': '4442494e464f2e4d',
    'zero': '00' * 8, 'ff': 'ff' * 8, '0101..': '01' * 8,
    '12345678': '3132333435363738',
    'deadbeef': 'deadbeefdeadbeef',
}

DEFAULT_ALGS = ['DES', 'Blowfish', 'CAST5', 'RC2', 'RC5', 'IDEA']
OPENSSL_ALGS = ('RC2', 'RC5', 'IDEA', 'SEED')  # openssl legacy-provider ciphers


def _key_candidates(C, ks):
    """NAT_KEYS as bytes; the runtime-derived entries (ks0, enc0) filled
    from the captured pairs."""
    cands = {}
    for name, hexval in NAT_KEYS.items():
        if hexval is None:
            hexval = (ks[0] if name == 'ks0' else C[0]).hex()
        cands[name] = bytes.fromhex(hexval)
    return cands


def cmd_sweep(args):
    C, P, ks, U, W = load_pairs(args.enc, args.pt)
    cands = _key_candidates(C, ks)
    nb = args.blocks
    mk = _ciphers_py()
    cnf = ensure_legacy_cnf(args.cnf) if args.legacy else None
    algs = args.algs.split(',') if args.algs else DEFAULT_ALGS
    hits = 0
    for aname in algs:
        openssl = aname in OPENSSL_ALGS
        for cname, key in cands.items():
            for kv in (key, key + key):
                kh = kv.hex()
                okc = okf = okp = 0
                if openssl:
                    alg = f'-{aname.lower()}-ecb'
                    din = b''.join(C[j] for j in range(nb))
                    din += b''.join(P[1:nb + 1])
                    e_out = _openssl(alg, kh, din, cnf=cnf)
                    d_out = _openssl(alg, kh, b''.join(C[1:nb + 1]),
                                     dec=True, cnf=cnf)
                    if len(e_out) != nb * 16 or len(d_out) != nb * 8:
                        continue
                    for j in range(nb):
                        okf += e_out[j * 8:(j + 1) * 8] == ks[j + 1]
                        okp += e_out[(nb + j) * 8:(nb + j + 1) * 8] == W[j]
                        okc += d_out[j * 8:(j + 1) * 8] == \
                            bytes(a ^ b for a, b in zip(P[j + 1], C[j]))
                else:
                    try:
                        enc = mk(aname, kv, False)
                        dec = mk(aname, kv, True)
                        for j in range(nb):
                            okf += enc.update(C[j]) == ks[j + 1]
                        enc = mk(aname, kv, False)
                        for j in range(nb):
                            okp += enc.update(P[1 + j]) == W[j]
                        for j in range(nb):
                            okc += dec.update(C[j + 1]) == \
                                bytes(a ^ b for a, b in zip(P[j + 1], C[j]))
                    except Exception:
                        continue
                if okc or okf or okp:
                    hits += 1
                    print(f'  HIT {aname} {cname} k={len(kv)}B '
                          f'CFB {okf}/{nb} CBC {okc}/{nb} Pfst {okp}/{nb}')
    print(f'{hits} hits ({len(algs)} algs x {len(cands)} keys)')


def cmd_iv(args):
    C, P, ks, U, W = load_pairs(args.enc, args.pt)
    cands = _key_candidates(C, ks)
    cnf = ensure_legacy_cnf(args.cnf) if args.legacy else None
    mk = _ciphers_py()
    algs = args.algs.split(',') if args.algs else DEFAULT_ALGS
    hits = 0
    for aname in algs:
        openssl = aname in OPENSSL_ALGS
        for cname, key in cands.items():
            for kv in (key, key + key):
                kh = kv.hex()
                if openssl:
                    alg = f'-{aname.lower()}-ecb'
                    d_c0 = _openssl(alg, kh, C[0], dec=True, cnf=cnf)
                    d_ks0 = _openssl(alg, kh, ks[0], dec=True, cnf=cnf)
                else:
                    try:
                        d_c0 = mk(aname, kv, True).update(C[0])
                        d_ks0 = mk(aname, kv, True).update(ks[0])
                    except Exception:
                        continue
                if len(d_c0) != 8:
                    continue
                ivs = (('CBC', bytes(a ^ b for a, b in zip(d_c0, P[0]))),
                       ('CFB', d_ks0))
                for label, iv in ivs:
                    for nname, nval in NAT_KEYS.items():
                        if nval is None:
                            continue
                        if iv == bytes.fromhex(nval):
                            hits += 1
                            print(f'  IV-HIT {aname} {cname} k={len(kv)}B '
                                  f'{label}: IV = {nname} ({iv.hex()})')
    print(f'{hits} IV-naturality hits')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--enc', required=True, help='DBINFO.ME.enc path')
    ap.add_argument('--pt', required=True, help='plaintext (stick *.DBINFO)')
    ap.add_argument('--cnf', default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', '.legacy.cnf'))
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pairs')
    a = sub.add_parser('affine')
    a.add_argument('--family', choices=('cfb', 'cbc', 'pfst'))
    s = sub.add_parser('sweep')
    s.add_argument('--algs', help='comma list (DES,Blowfish,CAST5,RC2,RC5,IDEA,SEED)')
    s.add_argument('--blocks', type=int, default=6)
    s.add_argument('--legacy', action='store_true', help='use openssl for RC2/RC5/IDEA/SEED')
    v = sub.add_parser('iv')
    v.add_argument('--algs')
    v.add_argument('--legacy', action='store_true')
    args = ap.parse_args()
    {'pairs': cmd_pairs, 'affine': cmd_affine,
     'sweep': cmd_sweep, 'iv': cmd_iv}[args.cmd](args)


if __name__ == '__main__':
    main()