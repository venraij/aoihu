# Sensus docs

Documentation of the Volvo Sensus (SPA) update delivery, payload containers and IHU
install behaviour, grouped by IHU domain.

This repo hosts several projects documenting the Volvo Sensus (SPA) update
delivery path. All documentation lives under `docs/`; the master plan and the
research writeup sit at `docs/` root.

## Project docs (living)

| Doc | What |
|---|---|
| `PLAN.md` | Master plan — the Sensus IHU development platform (tooling, environment, knowledge base); capability pillars, the fullscreen-CarPlay example project, Track G (in-place IHU extraction, no removal) |
| `RESEARCH.md` | Research writeup behind the plan (2026-12-08, status: research complete) |
| `ARCHITECTURE.md` | IHU system architecture (living) — hardware, WinCE runtime, app platform, network behaviour, update chain; canonical consolidation superseding the RESEARCH.md architecture section |

## `docs/navigation/` — HERE map delivery, containers, installed map volume

Reading order and tool map: `docs/navigation/README.md`.

| Doc | Kind | What |
|---|---|---|
| `map-image-fat32.md` | research | Melco market map image (`MapImageSPA.*`) = raw FAT32 dump of the IHU's `HDD2` volume |
| `nds-container.md` | research | NDS-family `.enc` container: 8 B header + 4 KiB blocks + trailer (SQLite filestore) |
| `sha256sums-format.md` | research | SHA256SUMS manifests — Europe 577 ASCII records (installed content); Benelux 513-slot body open |
| `dbinfo-me-keystream.md` | research | DBINFO.ME keystream — 57 B recovered via known plaintext; block-cipher probes |
| `bmp-key.md` | research | PICTURE.BMP — two candidate XOR keys, both fail (open) |

## `docs/updates/` — the update chain: toolchain, stick contract, VBF payloads, in-place vectors

Reading order and tool map: `docs/updates/README.md`.

| Doc | Kind | What |
|---|---|---|
| `sensus-update-tool-analysis.md` | living | Analysis of the stock `Sensus Update.exe` Windows tool — manifests, CDN download path, payload `.enc` containers, map/VBF install flow |
| `ihu-usb-contract.md` | research | IHU stick detection/install matrix — proven / inferred / open per cell |
| `vbf-ihu-install.md` | research | Gracenote/speech VBF full-file analysis — blob chain, CRC16 over *decompressed* data |
| `vbf-0x10-codec.md` | research | VBF `data_format_identifier=0x10` payload codec — **SOLVED**: Okumura LZSS EI=10/EJ=4 |
| `ihu-bonjour-smb-discovery.md` | research | IHU boot-time Bonjour scan (`_smb._tcp` + 6 service types, RFC1035-compressed packet), PROVEN answer wire format, SMB session port 139; unit's follow-through = **open** |
| `research-bonjour-smb-ports.md` | research | Source notes behind `ihu-bonjour-smb-discovery.md` — who speaks Bonjour and why; SMB port 139 evidence |
| `research-powervr-rogue-precision.md` | research | Precision/caps truth behind the Rogue GL profile — Rogue lowp is fp16 per IMG (proven), the unit's own DDK rows open; adr/0005 |
| `ihu-inplace-access.md` | research | In-place IHU extraction vectors — hotspot telnet/SMB pull, EEL-to-stick, payload pull |
| `ihu-connected-services-dns.md` | research | Connected-services DNS capture — resolved names, 0 traffic on the outside AP |
| `capture-analysis.md` | research | What every past capture contains; unit fingerprints; what is left to extract |
| `ihu-file-export-design.md` | research | Design of the IHU file-export path — access ladder, push design, webserver stretch, decision gate |
| `research-openihu-engmode.md` | research | Public OpenIHU / engineering-mode / `192.168.10.127` enablement material — what exists publicly and what doesn't |
| `research-no-mechanical-file-export.md` | research | Source-backed inventory of no-mechanical export paths: EEL stick, button combo, VIDA "IHU Export Log Files", telnet/SMB, sideload; platform split WinCE vs AAOS |
| `research-ihu-files-shared-online.md` | research | Which real IHU files exist online today — Volvo delivery chain open end-to-end; OpenIHU kit Discord-gated; Power6 HDD extraction on request |
| `research-custom-app-vbf-file-export.md` | research | Feasibility of a custom Sensus app with a built-in file browser + export-to-USB (USB stick / custom VBF) |
| `research-app-install-server.md` | research | Can the Gracenote update channel change/add the app-install server — config locus + TLS trust are the two OPEN gates |
| `research-usb-install-package.md` | research | The complete SPA USB-stick install package — exact stick-root layout per product class, detection/acceptance rules, recommended combined layout |
| `research-ihu-dumps-executables-spa.md` | research | SPA IHU dumps/executables reachable today (2026-12-21) — delivery side unchanged, OpenIHU gate closed, NEW hardware-spec layer (Volvo DoC IHU 3.2/3.1, community WinCE PNs); no public CPU/RAM figures |
| `research-ihu-log-export.md` | research | First-hand IHU system logs — the unit's ScreenShots_log capture ring, log file formats, identity card, storage map, process list, Navi.exe crash, Volvo Connected Car Root CA; car-identifying values omitted |
| `research-community-opensource-repos.md` | research | Six newly-open-sourced community repos cross-referenced — OpenIHU sdk (MIT) + carplay-fullscreen docs, sensus-ihu CE utilities, vcm-simulator protocol, qt-toradex-wince7 build, SPA-Theme-Tool VBF themes, vbf-usb-pack USB app packages (MIT); licenses + deltas + credits |
| `research-ihu-cpu-configuration.md` | research | What a WinCE Sensus guest can see or measure about its CPU — MIDR `0x413FC0F2` proven; ≥3 main-CPU cores inferred from the system's own CPU accounting (3-vs-4 open); main-CPU/sub-CPU processor split with the emulation boundary; SoC identification tension; QEMU property census (`midr`/`cntfrq` settable, `ctr`/`mpidr` not exposed) |

## `docs/apps/` — custom Qt apps on the IHU

Reading order and tool map: `docs/apps/README.md`.

| Doc | Kind | What |
|---|---|---|
| `sensus-app-sdk.md` | living | Sensus app SDK — build/package/deploy custom Qt apps (USB stick, or telnet + SMB/FTP over the IHU WiFi) |

Conventions: every note cites its sources; findings are marked **proven / inferred /
open**. Cross-references are repo-root-relative (`docs/...`, `tools/...`).
