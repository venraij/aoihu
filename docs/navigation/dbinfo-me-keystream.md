# DBINFO.ME.enc — 8-byte block-cipher track (C3/C4)

Companion to `docs/navigation/sha256sums-format.md` (Track B), `docs/navigation/map-image-fat32.md`
(Track A), `docs/navigation/bmp-key.md` (Track C1/C2) and `docs/updates/sensus-update-tool-analysis.md` §5.6–5.7.
Tool: `tools/block_probe.py` (+ `tools/tests/test_block_probe.py`).

## Files

| Artifact | Size | Blocks |
|---|---|---|
| BE stick `DBINFO.ME.enc` (`artifacts/europe/benelux_enc/`) | 3,336 B | 417 |
| BE stick plaintext `EU_UR146_BE-LU-NL_1560.DBINFO` | 3,333 B | +3 pad |
| DE `DBINFO.ME.enc` (`artifacts/crossregion/DE/`) | 2,240 B | 280 |
| DE stick plaintext `EU_UR142_DE_1560.DBINFO` | 2,236 B | +4 pad |

Plaintext = DBINFO records: `DBINFO.ME` header + locale list
(`Name_zh-TW=…`, `Name_cs-CZ=Benelux\r\n`, … — 20-byte lines for the
'Bonelux' values, longer for zh-TW/Greek/Japanese/Thai values).

## Mode determination — CBC-like, 8-byte block, fixed IV, PKCS#7 pad

1. **ks[0:8] = `80787f22bb1be594` identical BE/DE** — blocks 0–7 cover
   the shared `DBINFO.ME` header text; divergence starts at byte 64
   (locale list). Same cipher + same IV across regions; the keystream
   is plaintext-dependent beyond the header.
2. **Re-convergence 0.4%** (BE-vs-DE keystream byte matches outside
   blocks 0–7 ≈ noise) → feedback mode. OFB/CTR excluded: their
   keystream is plaintext-independent and would match everywhere.
3. **40-byte ks clusters** (`ks[j] = ks[j+40]`) track the text-periodic
   locale lines (20-byte `Name_XX=Benelux\r\n` × 2); clusters break
   exactly at value-length changes (zh-TW 9-byte value, Greek, ja, th).
   → plaintext-periodic *ciphertext* feedback (CBC-like), not
   keystream-structural.
4. **Padding**: BE 3,333 → 3,336 (+3), DE 2,236 → 2,240 (+4) = PKCS#7
   to an 8-byte boundary → block mode.
5. **XOR-CBC (E(x) = x ^ K) excluded**: K_j = P_j ^ C_j ^ C_{j−1} gives
   407 distinct values over 416 blocks.

## Affinity test (GF(2)) — E is non-affine

Three pair families, one per mode hypothesis (all computable from
enc + plaintext; 416 pairs BE):

| family | pair |
|---|---|
| `cfb`  | E(C_{j−1}) = ks_j, ks_j = enc_j ^ pt_j |
| `cbc`  | D(C_j) = P_j ^ C_{j−1} |
| `pfst` | E(P_j) = C_j ^ C_{j−1} |

Per output row r: a 65-unknown GF(2) system (row-r dot product plus a
constant slot) over all pairs. Harness validated: synthetic affine map
→ 64/64 rows consistent; one flipped output bit → inconsistent.

**Result: 64/64 rows inconsistent in all three families** — robust
when the padded last block is dropped (415 points). → **E is a genuine
non-linear block cipher** (Feistel/S-box class), not affine-linear.

## Cipher sweep — 0 hits

| Engine | Algorithms | Notes |
|---|---|---|
| `cryptography` | DES, Blowfish, CAST5 | DES via the TripleDES-EDE K·K·K degeneracy |
| openssl legacy | RC2, RC5, IDEA, SEED | `OPENSSL_CONF` legacy.cnf; SEED is a 16-byte block (size-excluded) |

20 key candidates (family keys + magics + ASCII): `921bb96a64e019af`
(NDS), `b4c5e4b2ac0d5250` (BMP), ks[0:8], C[0], C[1], `1688cbb0…`
(hash trailer), `4deb2c8fc5c61c4b` (NDS universal), `fd2b1503cc064d0e`
(NDS magic), `22153531562ddbd3` (FCF), `fee22be2d139491f` (ZCF),
`19f55a158ba996fd` (BMP head), `27dd3a4199704cd6` (BMP tail),
`DBINFO.ME`, `DBINFOME`, 00×8, ff×8, 01×8, 1f×8, `12345678`,
deadbeef. Key lengths 8 and 16 B. Three families × 6 blocks each.

**Result: 0 hits.** IV-naturality filter (CBC: IV = D_K(C_0) ^ P_0;
CFB: IV = D_K(ks_0); tested against the same natural constants):
**0 hits**.

## Verdict

`DBINFO.ME.enc` = **CBC-like mode, 8-byte block cipher E, fixed IV
(identical across regions), PKCS#7 padding**. E is non-affine and not
DES/Blowfish/CAST5/RC2/RC5/IDEA under any of the 20 family-key
candidates. 416 known-plaintext pairs are ready for whatever comes
next (`tools/block_probe.py`).

Open:

1. **IHU reverse engineering** — locate the decrypt routine
   (QtArbiter.exe / map stack / IVIExtension.dll) → E, key, IV.
   Primary path.
2. **More known plaintexts** — the installed Europe volume carries a
   plaintext `DBINFO.ME` (33,496 B, Track A); its `.enc` counterpart
   plus structural attack on E with extra pairs.
3. Constrained key brute-force — only if a key-space restriction
   surfaces (e.g. from the IHU RE).

## Repro

```
python3 tools/block_probe.py \
  --enc artifacts/europe/benelux_enc/DBINFO.ME.enc \
  --pt <stick DBINFO> pairs
python3 tools/block_probe.py … affine [--family cfb|cbc|pfst]
python3 tools/block_probe.py … sweep --legacy
python3 tools/block_probe.py … iv --legacy
```