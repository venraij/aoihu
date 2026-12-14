# IHU USB/stick contract — detection & install matrix (Track F1)

Assembled 2026-12-13 from artifacts in hand only (no car). Each cell marked
**proven** (observed in artifacts), **inferred** (from public ecosystem
behaviour), or **open** (needs the IHU binaries — the G-track dump / OpenIHU
image). Companion sections: docs/updates/sensus-update-tool-analysis.md §5.1/§5.3/§5.4/§5.5.1/§5.5.4/§5.6–5.7,
`tools/sensus_update.py` (stick writer), `docs/navigation/map-image-fat32.md`,
`docs/updates/vbf-ihu-install.md`, `docs/updates/vbf-0x10-codec.md`.

## 1. What the IHU looks for on a stick

| Stick content | Product class | Detected by | Evidence | Status |
|---|---|---|---|---|
| `<…>.DBINFO` + `<…>.zip` (all `.enc` members) | region map increment | DBINFO `MAP-PN`/RegionID; zip members = `.enc` containers (8 B header + 4 KiB blocks + trailer) | docs/updates/sensus-update-tool-analysis.md §5.1/§5.3, `tools/map_enc.py` family table | **proven** (scan + parse), acceptance rule open |
| `MelcoMapUpdateMain_SPA.dat` + `CHECKSUM` + `DBINFO.ME` + `MapImageSPA.001..060` | market map image | MUD file identifier (`EU_904`), `Compress=0`, 40-hex `//Signature` all-zero, per-part CRC32 (CHECKSUM line 1 `fb00a43c`) | §5.4 + Track A1/A3 (part 001 = FAT32 `HDD2` volume, MAP_DATA tree) | **proven** on descriptors; reassembly-on-volume open (A4) |
| single `<part>.vbf` (`sw_part_type=EXE`, `data_format_identifier=0x10`, `ecu_address=0x1201`) | system software (speech/Gracenote) | plaintext VBF v2.5 header (fields incl. `file_checksum` CRC-32 over blob region) | §5.5.1/§5.5.4 + `tools/vbf_inspect.py` walk (EOF-exact, 11/11 blobs CRC16 OK on both stock VBFs) | **proven** container; `ecu_address`→module mapping open |
| `SENSUS_APP/` / unknown PackageIDs | custom app (Phase 5) | — | docs/apps/sensus-app-sdk.md §9.4, `tools/sensus_sdk.py` deploy | **open** — sideload acceptance unproven |

## 2. Stick-side writer behaviour (proven)

- `bwesterb/volvo-sensus16-maps` `stick.go` writes the downloaded files **raw** to
  the stick — the IHU-side consumer reads them as-is, no repack step (clone
  `$SCRATCH/bw_maps/`).
- Map payload `.enc` members: repeating 8-byte XOR per family (NDS-family key
  `921bb96a64e019af` proven; PICTURE.BMP + DBINFO.ME = open keystreams, §5.6/§5.7).
  `tools/map_enc.py decrypt-zip --verify`: 48 members, trailer OK 23/48, magic OK 21.
- The all-zero `//Signature` in the MUD file + no signature fields anywhere on the
  SPA path → **no signature enforcement observed on the map path** (proven absence
  in artifacts; system-software path still unproven — F2.2).
- `DBINFO.ME` (Europe, plaintext on stick) = `DBINFO.ME_EU_Ver1.0` INI:
  `Display<Market>`, FilePath map (`PARAM3=PARAM3.ME`…), `SW-ID`,
  `MAP-PN=32433752 AA`, `hmiver=EUROPE SPA 1560 260818.00` — template for C3/C4
  and for our own market-image packages.
- Installed side of a market image = FAT32 volume (label `HDD2`): root
  `$RECYCLEBIN/`, `SYSTEM~1/`, `MAP_DATA/`, `SHA256SUMS.TXT` (84,387 B, 577
  records) — read via `tools/mapimg.py` (Track A).

## 3. VBF install contract (from artifacts, 2026-12-13)

- Container: text header ends at `}`; payload = blob chain
  `[loc u32][len u32][data][crc16 u16]` from 0x246, EOF-exact. `file_checksum` =
  CRC-32 IEEE over the whole blob region. `crc16` = CCITT-FALSE (poly 0x1021)
  over the **decompressed** blob data — 11/11 blobs verified on both stock files.
- Payload = Okumura LZSS EI=10/EJ=4 (`tools/vbf_inspect.py` + `tools/vbf_lzss.c`);
  encoder in `tools/vbf_make.py` — round-trip tests green, generated
  `my_custom.vbf` self-verifies (verify OK on all three checks).
- Blob semantics now known from full decode: Gracenote = 5 chained SQLite DBs
  (CDDB: album_storage 198,295; contrib 215,868; track_table 1,119,145;
  images_300x300 114,537) forming one contiguous `loc` chain; speech = MSDOS5.0
  FAT volume (ASR/SDS/TTS tree, Nuance-style data) + SDS zip + version INI.

## 4. Our own files — what is mechanically possible today

- **Map increment**: author plaintext payload dir → `tools/map_enc.py
  pack-zip [--deflate]` → `.enc` zip; proven **46/46 members byte-identical** to
  the stock Benelux zip when repacking its decrypted contents
  (`repack_def.zip` 1,294,517,943 B vs stock 1,294,528,841 B — container deflate
  variance only). IHU acceptance: open (F2.4).
- **Market image**: parts are raw FAT32 volume dump; we can build/extract with
  `mapimg.py` — creating our own image package needs the A4 geometry answer +
  MUD/DBINFO.ME/CHECKSUM fields (all documented above) — mechanically ready,
  acceptance open.
- **System software (VBF)**: generator complete (`vbf_make.py`) — a homebrew
  VBF with our own payload is structurally valid; acceptance by MapUpdate/OTAManager
  is the F2/F1 open question.

## 5. F2 — the blocked list (ready to execute on the G-track dump)

1. **USB scanner** — find MapUpdate.exe/OTAManager.exe in the HDD image (strings:
   `DBINFO`, `MapImageSPA`, `MelcoMapUpdateMain`, `.vbf`, `CHECKSUM`, `EU_904`,
   `SHA256SUMS`, USB mount points); detection order map vs VBF vs app.
2. **Signature/verification rules per product class** — closes docs/apps/sensus-app-sdk.md §5.3 "system
   software" gap (VBT sha256 vs our VBF's crc16 vs MUD `//Signature`).
3. **VBF install path** — blob write targets from `loc`/`ecu_address=0x1201`;
   the 0x10 decoder (now a reference in hand — confirmation only, was E2.3/E3/F2.3).
4. **Map install path** — zip → decrypt → NDS write; how the Europe parts reassemble
   onto the 121 GiB volume (A4 answer from the IHU side).
5. **Sideload acceptance** — QtArbiter/updater vs `SENSUS_APP/` or unknown
   PackageIDs (Phase 5 packaging).

Tools: REA 7.0 / Hopper `--armv7` per docs/apps/sensus-app-sdk.md §7; verification = reproduce the
documented behavior on the car (G-track L1: telnet 192.168.10.127 / SMB share pull).
