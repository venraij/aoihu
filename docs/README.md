# Sensus docs

Documentation of the Volvo Sensus (SPA) update delivery, payload containers and IHU
install behaviour, grouped by IHU domain.

This repo hosts several projects documenting the Volvo Sensus (SPA) update
delivery path. All documentation lives under `docs/`.

## `docs/navigation/` — HERE map delivery, containers, installed map volume

| Doc | Kind | What |
|---|---|---|
| `map-image-fat32.md` | research | Melco market map image (`MapImageSPA.*`) = raw FAT32 dump of the IHU's `HDD2` volume |
| `nds-container.md` | research | NDS-family `.enc` container: 8 B header + 4 KiB blocks + trailer (SQLite filestore) |
| `sha256sums-format.md` | research | SHA256SUMS manifests — Europe 577 ASCII records (installed content); Benelux 513-slot body open |

## `docs/updates/` — the update chain itself: toolchain, stick contract, VBF payloads

| Doc | Kind | What |
|---|---|---|
| `sensus-update-tool-analysis.md` | living | Analysis of the stock `Sensus Update.exe` Windows tool — manifests, CDN download path, payload `.enc` containers, map/VBF install flow |
| `ihu-usb-contract.md` | research | IHU stick detection/install matrix — proven / inferred / open per cell |
| `vbf-ihu-install.md` | research | Gracenote/speech VBF full-file analysis — blob chain, CRC16 over *decompressed* data |
| `vbf-0x10-codec.md` | research | VBF `data_format_identifier=0x10` payload codec — **SOLVED**: Okumura LZSS EI=10/EJ=4 |

## `docs/apps/` — custom Qt apps on the IHU

| Doc | Kind | What |
|---|---|---|
| `sensus-app-sdk.md` | living | Sensus app SDK — build/package/deploy custom Qt apps (USB stick, or telnet + SMB/FTP over the IHU WiFi) |

## Planned buckets (no content yet)

`docs/speech/` and `docs/media/` are reserved for speech-UI and media/radio findings;
neither has a note yet, so neither directory exists. Add the folder with its first
note — git cannot store an empty directory, and a placeholder file would rot.

Conventions: every note cites its sources; findings are marked **proven / inferred /
open**. Cross-references are repo-root-relative (`docs/...`, `tools/...`).
