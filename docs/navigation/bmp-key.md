# PICTURE.BMP.enc — 8-byte XOR key (Track C1/C2)

Companion to `docs/navigation/dbinfo-me-keystream.md` (C3/C4), `docs/navigation/sha256sums-format.md`
(Track B) and `docs/navigation/map-image-fat32.md` (Track A).

## Key

**`b4c5e4b2ac0d5250`** — 8-byte XOR, same class as the NDS-container
key `921bb96a64e019af` (per-family key; see the `tools/map_enc.py`
family table).

| File | Size |
|---|---|
| BE `PICTURE.BMP.enc` (`artifacts/map_full/PICTURE.BMP`) | 182,096 B = 22,762 × 8 |
| DE `PICTURE.BMP.enc` (`artifacts/crossregion/DE/`) | 182,096 B |

## Evidence

- Zero fraction after XOR: BE 45.2 %, DE 47.7 %; 413 zero runs ≥ 8 B
  (BE, 82,216 B total) — sparse record data.
- **head56 identical BE/DE**:
  `19f55a15 8ba996fd b29b7ebf 6b64f028 86d91f5e 76287792 b8cbf5e8
  f69bd237 322ea2e7 b26d9dea 26de5dd8 c8ed4bff ac991af0 1a9ae412`
- Geometry: (182,096 − 56) / 1,480 = **123.0 exactly** →
  [56 B prefix][123 × 1,480 B records] on the fixed grid.

## Structure (decrypted)

Six type-flag values, each on a 1,480-periodic offset series
(offsets BE / DE):

| value | BE offsets | DE offsets |
|---|---|---|
| `dd6958be` | 792 + 1,480k | 792 + 1,480k |
| `115a3b47` | 1,528 + 1,480k | 1,528 + 1,480k |
| `56ad09d6` | 3,008 (once) | 19,288 / 50,368 / 77,008 |
| `395502da` | 56,288 + 1,480k | 91,808 + 1,480k |
| `b9d52331` | 57,032 + 1,480k | 92,552 + 1,480k |
| `d3a36ba3` | 148,048 + 1,480k | 134,728 + 1,480k |

Phases: 792 = 56 + 736 (half-period); 1,528 = 56 + 1,472; the
`395502da`/`b9d52331` pair sits 744 apart in both regions.

Tails (last 32 B):

```
BE: fcf86baf a3fc8e4a | 759b7d1f daf39ff4 | 00000000 00000000 | 27dd3a41 99704cd6
DE: fcf86baf a3fc8e4a | 759b7d1f daf39ff4 | e993e2f2 8b1f5fe1 | e3860e43 98d59995
```

Filler values `e993e2f2 8b1f5fe1`, `fcf86baf a3fc8e4a`,
`759b7d1f daf39ff4` recur through the file; BE ends 8×00 +
`27dd3a41 99704cd6` (trailer-like), DE ends differently.

## Cross-region

- head56 identical; byte identity 65.0 % (sparse zeros dominate).
- **0 / 123 records identical on the fixed 1,480 grid** — region
  independence lives in the *window* alignment, not the fixed grid
  (flag phases differ across regions, e.g. `395502da` @ 56,288 BE vs
  91,808 DE). Pre-compaction window analysis found shared window
  contents for early records; not re-verified post-compaction.

## Discriminator: XOR key, not XOR-CBC

The XOR-CBC hypothesis (P_j = C_j ^ C_{j−1}, K = 0) also yields 43.5 %
zeros — but its zero runs are exactly the b4c5 zero runs shifted +8 B:
an artifact of constant-*ciphertext* runs (under XOR-CBC a constant-C
region decrypts to zero). Discriminators:

- The tail carries filler + trailer words, **no PKCS#7 pad bytes** →
  not block mode (contrast DBINFO.ME's +3/+4 pad).
- XOR-CBC would require every data region to end exactly at the run
  constant (b4c5) for all 123 records; the XOR key explains the runs
  with no chain mechanics.
- Zero-run bytes: XOR-CBC 79,242 < b4c5 82,216 — the key version
  contains the XOR-CBC version minus 8 B per run.

→ **Plain 8-byte XOR, family key `b4c5e4b2ac0d5250`.**

## Open

1. Record/window semantics (IHU preview render data — IHU-blocked; no
   second plaintext to compare against).
2. Type-flag meanings + phase differences across regions.
3. Key origin (where in the stack the family key lives).
4. The 56 B prefix fields.