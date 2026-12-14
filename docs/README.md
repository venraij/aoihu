# Sensus update docs

Documentation of the Volvo Sensus (SPA) update delivery, payload containers and IHU install behaviour.

This repo hosts several projects documenting the Volvo Sensus (SPA) update
delivery path. All documentation lives under `docs/`.

## Project docs (living)

| Doc | What |
|---|---|
| `SDK.md` | Sensus app SDK — build/package/deploy custom Qt apps (USB stick, or telnet + SMB/FTP over the IHU WiFi) |
| `EXE_ANALYSIS.md` | Analysis of the stock `Sensus Update.exe` Windows tool — manifests, CDN download path, payload `.enc` containers, map/VBF install flow |

## Research notes (`docs/research/`)

Per-question notes, each with per-claim citations:

| Note | Topic |
|---|---|
| `map-image-fat32.md` | Melco market map image (`MapImageSPA.*`) = raw FAT32 dump of the IHU's `HDD2` volume |
| `nds-container.md` | NDS-family `.enc` container: 8 B header + 4 KiB blocks + trailer (SQLite filestore) |
| `sha256sums-format.md` | SHA256SUMS manifests — Europe 577 ASCII records (installed content); Benelux 513-slot body open |
| `hb2-0x10-codec.md` | VBF `data_format_identifier=0x10` payload codec — **SOLVED**: Okumura LZSS EI=10/EJ=4 |
| `vbf-ihu-install.md` | Gracenote/speech VBF full-file analysis — blob chain, CRC16 over *decompressed* data |
| `ihu-usb-contract.md` | IHU stick detection/install matrix — proven / inferred / open per cell |

Conventions: every note cites its sources; findings marked **proven / inferred /
open**. Cross-references are repo-root-relative (`docs/...`, `tools/...`).
