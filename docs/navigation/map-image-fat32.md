# Map image — FAT32 volume track (running notes)

Europe package `546a1287ef91100850d3e1c3` (EU_904, v1560): 63 files —
`CHECKSUM` (540 B), `DBINFO.ME` (33,496 B), `MelcoMapUpdateMain_SPA.dat`
(184 B), `MapImageSPA.001..059` (1,073,741,824 B each) + `.060` (54,673,408 B).
`Compress=0`, all-zero `//Signature`. Total 63,405,441,024 B = 59.05 GiB.

MUD file (`MelcoMapUpdateMain_SPA.dat`) verbatim:

```
MelcoMUD_Ver.A
//Identifier
EU_904
//Signature
0000000000000000000000000000000000000000
//CRC
ad5e9d6b
//Total Size(byte)
63405441024
//Divide Size(MB)
1024
//File Num
60
//Compress
0
```

## A1 — part 001 download + verification (2026-12-10)

- Size: 1,073,741,824 B exactly. ✓
- MD5: `6106e0b54d7e9af072d4d08e9b4137d5` — matches the manifest. ✓ (authoritative)
- `zlib.crc32(part 001)` = `0aabc48d` — **does not match** CHECKSUM line 1
  (`fb00a43c`). Variants tried, all miss: bswap32 `8dc4ab0a`, 16-bit swap
  `c48d0aab`, `~crc` `f5543b72`, first 256 KiB `8884939f`, skip-boot-sector
  `0a09226e`. So the CHECKSUM lines are **not** CRC-32 (IEEE) of the raw
  downloaded part in any byte order. Open: may cover the part as re-laid-out
  on the volume, a different CRC variant, or a different range. (Risk #2:
  manifest MD5 is authoritative; do not burn time.)
- `//CRC ad5e9d6b` scope candidates, all miss: CRC-32 of `CHECKSUM`
  (`cfcac573`), of the MUD file (`f1090959`), of `DBINFO.ME` (`626048c6`),
  each also bswap32/swap16. Open — likely covers something else (image
  descriptor? per-part table? IHU-side recomputation over the reassembled
  volume?).

## A2/A3 — volume geometry + root tree (mapimg.py)

BPB (part 001, plaintext boot sector):

| field | value |
|---|---|
| OEM | `MSWIN4.1` |
| bytes/sector | 512 |
| sectors/cluster | 64 (32 KiB clusters) |
| reserved sectors | 32 |
| number of FATs | 2 |
| FATSz32 | 30,976 sectors (15.3 MiB per FAT) |
| TotSec32 | 253,755,392 (**121.0 GiB volume**) |
| root cluster | 2 |
| FSInfo | sector 1; FAT1 at 0x4000; data_start 0x1E44000 |
| volume label | `HDD2` |

Root directory (SFN walk of cluster 2):

```
DIR  clus=3        $RECYCLEBIN
FILE clus=0        HDD2        (volume-label entry)
DIR  clus=5        SYSTEM~1    (SYSTEM)
DIR  clus=8        MAP_DATA
FILE clus=174      SHA256~1TXT (SHA256SUMS.TXT, 84,387 B)
```

- `SYSTEM/`: `INDEXE~1` (76 B), `WPSETT~1DAT` (12 B) — Windows-ish leftovers.
- `MAP_DATA/`: single subdirectory `EU` (cluster 9).
- SHA256SUMS.TXT data offset = 0x1E44000 + (174−2)·32768 = 37,371,904 — inside
  part 001. Extracted cleanly (matches the 84,387 B dir-entry size).

## A3b — SHA256SUMS.TXT format (decoded 2026-12-10)

**ASCII text, LF-separated, 577 records, 10 `;`-fields each:**

```
path;market;product;region/extension;;filename;date;time;size;sha256
```

Example records:

```
MAP_DATA;EU;APL;;;POIMETA2.CSV;01/17/2023;10:35:28;4019;0ce9381a…9518
MAP_DATA;EU;APP_999;EXTENSION;;JVIEWM.NDS;08/18/2026;18:19:17;164839424;63f164b1…
MAP_DATA;EU;EU_904;EU_UR146_BE-LU-NL;NDS;FTS.NDS;08/18/2026;18:20:30;539295744;…
MAP_DATA;EU;EU_904;EU_UR146_BE-LU-NL;;DBINFO.ME;08/18/2026;18:20:24;3333;…
MAP_DATA;EU;;;;DBINFO.ME;08/18/2026;18:19:17;33496;…      (base DBINFO)
```

Structure:

- `path` always `MAP_DATA`; `market` always `EU`.
- `product` ∈ {`EU_904` (560), `WOM_900` (7), `APP_999` (3), `APL` (1), `''` (6)}.
- Field 4 = region increment (`EU_UR142_DE` … `EU_UR264_TR`, 21 increments incl.
  `EU_UR200_FI`) or sub-kind (`EXTENSION`, `NDS`, `NUANCE`, `''`).
- Every region increment carries the same file set: 6 EXTENSION NDS
  (BMDM/ROUTINGM/SHAREDM/SPEECHM/THREEDM/TIM), 10 NDS (BMD/DTM/FTS/NAME/POI/
  ROUTING/SHARED/SPEECH/TI), NUANCEM.NDS (49,152 B), DBINFO.ME, PICTURE.BMP
  (**182,094 B in every region** — generic preview image), PRODUCT.NDS,
  ROOT.NDS (81,920 B).
- `APP_999` = global extensions: JVIEWM.NDS (164,839,424), SPEECHM.NDS
  (337,346,560), PRODUCT.NDS (311,296).
- Sum of all sizes = 63,362,663,663 B = 59.01 GiB ≈ image size. ✓
- Dates 08/18/2026 = hmiver `260818` — same build generation as the Benelux
  stick zip (`hmiver=EUROPE SPA 1560 260818.00`).

This is the **installed-volume manifest** (the IHU writes it after install).
The Benelux delivery zip's `sha256sums.txt.enc` (4,112 B) is a *different*,
per-package delivery manifest — body 4,104 B, binary-record-looking (B1).

## A4 — volume geometry resolved (FAT walk of part 001)

Part 001 holds the whole 30.4 MiB of FATs (both copies) — the FAT walk needs
no other part.

- Volume: 253,755,392 sectors / 64 = **3,964,928 clusters** (cluster 0/1
  reserved; data clusters 2..3,964,927).
- Allocated (FAT entry ≠ 0): **1,934,012** clusters.
- Max allocated cluster: **1,934,013** = 2 + 1,934,012 − 1 → the allocated set
  is **exactly clusters 2..1,934,013, contiguous, no holes**.
- 1,934,012 × 32 KiB = 59.02 GiB of file data.
- Chains: 673 distinct chains (files heavily fragmented inside the packed
  region: length histogram dominated by 1–12-cluster chains) — written,
  deleted, rewritten over the volume's life.
- FSInfo: CountFreeClusters = 2,029,950 (vs 2,030,914 zero-entries counted —
  ~964 stale entries; FSInfo not fully updated after the trim).

**Conclusion (model b):** the 60 parts are the **front 63,405,441,024 B of the
121 GiB volume** — boot+reserved region, both FATs, then the data region packed
full from cluster 2 through 1,934,013, plus a small tail slack in part 060
(54,673,408 B > the 1,934,013-cluster boundary at 63,373,312,256 B +
31,767,552 B reserved = 63,405,079,808 B; parts overshoot by ~361 KB of
unallocated tail). The trailing ~61.9 GiB of *unallocated* volume is trimmed.
Consequences:

- Cluster→offset is a pure function (`clus_off`), identical across parts.
- `cat MapImageSPA.0* > map.img` + `truncate -s 121GiB` (sparse) + loop-mount
  **should work**; A5 verifies.
- FAT-walk extraction (mapimg.py) works regardless.

## A6 preview — delivery vs installed sizes (decrypted Benelux members)

Decrypted delivery members (`$SCRATCH/map_dec/`, NDS key) vs the installed
manifest's EU_UR146_BE-LU-NL entries:

| file | delivery (decrypted) | installed | Δ |
|---|---|---|---|
| ROOT.NDS | 81,928 | 81,920 | **8** |
| SHARED.NDS | 344,072 | 344,064 | **8** |
| SHAREDM.NDS | 65,544 | 65,536 | **8** |
| PRODUCT.NDS | 376,840 | 376,832 | **8** |
| NUANCEM.NDS | 49,160 | 49,152 | **8** |
| PICTURE.BMP | 182,096 | 182,094 | **2** |

SHA-256 cross-check against the installed manifest: no hits yet (expected —
the manifest hashes installed content; need the installed bytes from the image,
A5, or the content differs per build). The uniform +8 B says the delivery
container appends an 8-byte trailer (the `1688cbb06ea51fe7` family) that the
installer strips — or the 64 B wrapper layout differs by 8 B. PICTURE.BMP's
+2 B is separate (raw file, not container geometry). **A6 on the full image
settles wrapper-vs-installed byte-exactly.**

## Open items

- [x] A1 md5 ✓; CHECKSUM CRC semantics (mismatch recorded).
- [x] A4 geometry (model b, contiguous front).
- [ ] A5: full download running → loop-mount test, MAP_DATA tree walk,
      installed NDS/BMP/DBINFO bytes for A6.
- [ ] B1: Benelux delivery-manifest body format (binary records, 4,104 B).
- [ ] C1: PICTURE.BMP key (installed 182,094 B identical across all 21
      regions — if content is region-independent, one known-plaintext source
      suffices).