# SHA256SUMS — Sensus map manifests + `sha256sums.txt.enc`

Companion to `docs/updates/sensus-update-tool-analysis.md` §5.6–§5.7, `docs/navigation/map-image-fat32.md`
(Track A) and `docs/navigation/nds-container.md` (Track D). Tool:
`tools/sha256sums.py` (parse / verify / slots), `tools/map_enc.py`
(decrypt-zip). Artifacts: `artifacts/europe/SHA256SUMS_from_volume.txt`
(84,387 B), `artifacts/europe/sha256sums_benelux.bin` (4,104 B decrypted
body), `artifacts/map_full/` (48 decrypted members).

## 1. Europe installed-volume manifest — SOLVED

`SHA256SUMS.TXT` sits at the root of the installed Europe map volume
(Melco MUD image, `MapImageSPA.001` FAT32 part — extracted by
`tools/mapimg.py`). 84,387 bytes, **577 ASCII records**, `;`-separated,
10 fields, no header:

```
tree;market;package;region;category;name;date;time;size;sha256
```

Example (fixture `tools/tests/fixtures/sha256sums_europe_head.txt`):

```
MAP_DATA;EU;EU_904;EU_UR146_BE-LU-NL;;POI_BE-LU-NL.NDS;08/18/2026;18:19:39;7365267456;e94136a9...
```

### Field semantics (established from the full file)

| Field | Values | Meaning |
|---|---|---|
| tree | `MAP_DATA` ×577 | always MAP_DATA |
| market | `EU` | region market |
| package | `EU_904` ×560, `WOM_900` ×7, `''` ×6, `APP_999` ×3, `APL` ×1 | delivery package |
| region | `EU_UR###_##-##` ×16 values, `NUANCE` ×44, `NDS` ×4, `EXTENSION` ×3, `''` ×11 | update region / voice scope |
| category | mostly `''` | — |
| name | file name | installed file |
| date/time | `MM/DD/YYYY`, `HH:MM:SS` | build stamp |
| size | bytes | **installed** size |
| sha256 | 64 hex | **installed** content hash |

Package breakdown:

- **EU_904** (560): the Europe map package — 16 regional updates
  (EU_UR142_DE … EU_UR264_TR, 22–49 records each; e.g. UR170_AT-CH-LI ×49,
  UR146_BE-LU-NL ×47) **plus** `NUANCE` ×44 (Nuance voice files carried in
  the same package) **plus** one record with empty region.
- **WOM_900** (7): a second voice set — BMDM.NDS, BMD.NDS, DTM.NDS,
  NAME.NDS, SHARED.NDS, PRODUCT.NDS, ROOT.NDS.
- **APP_999** (3): voice extensions — JVIEWM.NDS (164,839,424 B),
  SPEECHM.NDS (337,346,560 B), PRODUCT.NDS.
- **APL** (1): POIMETA2.CSV.
- **`''`** (6): volume-root files — CTRYMETASPA.CSV, **DBINFO.ME (33,496 B)**,
  PARAM3.ME, RDNUMTBL.CSV, ROOT.NDS, SYSDFEUSPA.CSV.

### The 18 ROOT.NDS records

Every record set carries its own `ROOT.NDS` (81,920 B each): 16 per-region
(one per EU_UR### value) + WOM_900 + `''`. These are the per-region/per-
package **SQLite container roots** (Track D: `nds_container.py` — the NDS
container is a SQLite filestore).

### Records describe *installed* content, not container bytes

Total record size: **63,362,663,663 B** (~59 GiB) vs the 47 Benelux stick
members at ~1.29 GiB encrypted. The records enumerate the files as the IHU
leaves them on the volume — unpacked/converted content inside (or beside)
the SQLite containers. Corollaries:

- The stick's `sha256sums.txt.enc` is **not** a binary copy of this file:
  none of the 47 UR146 record hashes (full or truncated 8/16/24/32, forward
  or reversed) appear anywhere in the decrypted stick body (§3).
- Even DBINFO.ME differs: record = 33,496 B (installed), stick attachment
  = 3,333 B, stick `.enc` member = 3,336 B. Three sizes, three artifacts.
- Therefore member-level digest verification (`sha256sums.py verify`)
  against the *stick* members needs the install conversion first — today
  `map_enc.py decrypt-zip --verify` verifies structurally (trailer/magic,
  §4) instead.

## 2. Benelux `sha256sums.txt.enc` — PARTIAL (slot format open)

Zip member `sha256sums.txt.enc`, 4,112 B. NDS-family XOR key
`921bb96a64e019af` applies cleanly (trailer check OK — the family's
"probable" status is now confirmed). Decrypted shape:

```
[4,104 B body = 513 × 8-byte slots][8 B trailer = 1688cbb06ea51fe7]
```

- slot[0]   = `8201d1359fac2e18`
- slot[511] = `071f1c4262aaf735`
- slot[512] = `a40a699f57d2db40` (sentinel? count? — not a known hash of
  body/zip head)
- 497 distinct values among 513 slots; **12 values repeat** (19 occurrences):

| value | ×| slots | deltas |
|---|---|---|---|
| `7690445a0542f928` | 5 | 196, 254, 299, 369, 438 | 58, 45, 70, 69 |
| `733ca87093cc44c8` | 3 | 187, 290, 360 | 103, 70 |
| `69377220204deeee` | 2 | 8, 19 | 11 |
| `a62645f014455012` | 2 | 30, 41 | 11 |
| `ea5042b38a946dc3` | 2 | 163, 208 | 45 |
| `5be6144e9239bc07` | 2 | 174, 219 | 45 |
| `604ef64a68b2ee40` | 2 | 185, 345 | 160 |
| `a8410d3b6ef54860` | 2 | 231, 333 | 102 |
| `ee69d32eafbe736b` | 2 | 232, 334 | 102 |
| `4d1429f915a02ec1` | 2 | 243, 288 | 45 |
| `68dfcd5507a9f053` | 2 | 321, 357 | 36 |
| `cc1b0a409f8320cc` | 2 | 416, 450 | 34 |

Deltas {11, 34, 36, 45, 58, 69, 70, 102, 103, 160} — no single period.
The two delta-11 pairs are adjacent slots (8 and 19 = 11 apart); the
`a8410d3b…`/`ee69d32e…` pair repeats as a consecutive 16-byte block.

### Negative results (all 0 hits, exhaustive)

| # | Hypothesis | Test | Result |
|---|---|---|---|
| 1 | ASCII text / record serialization | printable ratio, field scan | 39.5% printable, no structure |
| 2 | member digests of the 35 zip members | pt / pt−8 / ct, sha256 full + reversed, truncated 8/16/24/32 | 0 hits |
| 3 | installed-content digests (47 UR146 records) | same matrix | 0 hits |
| 4 | sizes / offsets | u32 + u64 LE/BE of all member sizes | 0 hits |
| 5 | chunk CRC32s | all 309 zip-chunk CRC32s, LE/BE | 0 hits |
| 6 | raw codecs | zlib/lzma/bz2/deflate header scan | none |
| 7 | Okumura LZSS text decode | tools/sensus_update decode track | sparse table output, not text |
| 8 | repeating-key XOR | diff-image zero counts at every delta; per-residue (P=88, 176) byte frequency | flat — top residue byte only 2–3/47 |
| 9 | CRC-32 / ADLER-32 pairs | u32 LE/BE of all member variants | 0 hits |
| 10 | CRC-64 (ECMA-182, XZ, WE, ISO params) | over stick DBINFO | 0 hits |
| 11 | repeats present in volume manifest | hex search of the 8 repeated values | 0 hits |
| 12 | block-hash index | sha256[:8] / md5[:8] of each 4 KiB block of the zip head vs all 513 slots | 0 hits |
| 13 | tail = self-hash | sha256/md5 prefixes of body, tail, zip head | 0 hits |

### What the body is *not* / remaining leads

- Not a repeating-key XOR of text (hypothesis 8 kills the §5.6-style
  per-family XOR story for this file — the key decrypts the container
  wrapper, the body is a second layer).
- The 19 repeated 8-byte blocks at 8-byte granularity smell like **block-
  cipher ECB leakage** (8-byte block = DES family) or a keyed transform of
  repeated inputs — but no key candidate is in hand.
- 513 = 0x201 slots: 512 + 1 sentinel fits a fixed-size table (hash index,
  bucket map). Inputs not guessable from available artifacts.
- **Decisive next step is IHU-side (F2)**: find the code that reads
  `sha256sums.txt` during install — the consumer reveals the slot format.
- Comparative: other regions' sticks (germany/france zips are already
  downloadable) would show whether slot counts/values scale with member
  count — cheap discriminating experiment if the format stays opaque.

## 3. Tool

```
sha256sums.py parse FILE      # records + tree/package/region summary
sha256sums.py verify FILE DIR # check files in DIR against records
sha256sums.py slots FILE      # 8-byte slot view of a .enc body
```

Tests: `tools/tests/test_sha256sums.py` — fixture round-trip, full-file
parse (577 records, 63,362,663,663 B total, package/region counts), verify
counts (match/size/hash/missing), slots geometry. The full-file test runs
against the artifact and skips when absent.

## 4. Container family table (from the B3 full run)

`map_enc.py decrypt-zip` on the Benelux zip → 48 members, 1.29 GiB, 8 s.
Structural profile of the decrypted tree:

| family | ext | n | header (decrypted, first 16 B) | trailer | zerorun |
|---|---|---|---|---|---|
| NDS | `.NDS` | 18 | `fd2b1503cc064d0e f31a61ce70bb3243` | `1688cbb06ea51fe7` | 16,376 |
| NDS-db | `.db` | 3 | same magic | `1688cbb06ea51fe7` | 624–888 |
| ZCF | `.zcf` | 6 | `fee22be2d139491f` + per-file u64 | per-file (`c4fba6ac…` ×2, others ×1) | 16,376 |
| FCF | `.fcf` | 13 | `22153531562ddbd3` + per-file u64 | mixed: `1688cbb0…` ×1, `aa7de3b8…` ×6, `67b2168d…` ×5, per-file ×2 | 0–32 |
| bare | `sha256sums.txt` | 1 | — | `1688cbb06ea51fe7` | 0 |
| open | `PICTURE.BMP`, `DBINFO.ME` | 2 | — (keys open) | — | 0 |

Verification tally: **trailer OK 23/48, magic OK 21, raw copies 2**
(PICTURE.BMP, DBINFO.ME copied un-decrypted pending keys).

Notes:

- The ZCF/FCF second u64 varies per file (per-file field — size? index?).
  The shared 8-byte prefixes `fee22be2d139491f` / `22153531562ddbd3` are
  family magics distinct from the NDS magic.
- ZCF zeroruns equal the NDS 16,376 B (4 × 4,096 zero blocks after the
  header) — the NDS key is right for ZCF too; only the trailer convention
  differs.
- FCF trailers are mixed: FREQ_LUX_GED carries the NDS trailer while six
  siblings carry `aa7de3b89f85a16f` and five carry `67b2168d37d54301`.
  (That value also recurs across the stick-side trailer clustering in
  docs/updates/sensus-update-tool-analysis.md §5.6.)
- `sha256sums.txt` is a **bare** file: no container magic, trailer only —
  same shape class as the `.fcf` members, and 4,112 B ≡ 16 (mod 4,096)
  breaks the NDS geometry rule, confirming it is not an NDS container.

## 5. Open questions

1. Benelux slot format (§2) — IHU consumer code (F2) or cross-region
   comparison.
2. PICTURE.BMP + DBINFO.ME keys — two BMP candidates + the longer
   DBINFO keystream (docs/updates/sensus-update-tool-analysis.md §5.6); IHU-side keys or more known
   plaintext.
3. Install conversion: record hash ↔ container content mapping (Track D
   C-track) — gates `sha256sums.py verify` on stick members.