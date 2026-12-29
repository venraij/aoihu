# Updates — the update chain: toolchain, stick contract, VBF payloads, in-place vectors

This folder covers the update delivery itself: what Volvo's stock Windows
tool does, what the IHU accepts on a USB stick, and how VBF payloads are
packed and installed — plus the in-place track: getting at the IHU
**without removing it**, and what the unit talks to on the network.

## How to use it

Delivery chain first — each doc answers the previous one's open cells:

1. `sensus-update-tool-analysis.md` — the entry point for any "what does
   Volvo's own tool do?" question (manifests, CDN path, `.enc` payloads,
   map/VBF install flow). The living analysis our `tools/` reimplement.
2. `ihu-usb-contract.md` — the stick the IHU actually accepts: detection
   & install matrix, labelled **proven / inferred / open** per cell. This
   is the spec `sensus_update.py` must satisfy.
3. `vbf-ihu-install.md` — how Gracenote/speech VBF files get detected and
   installed on the unit (blob chain; CRC16 over *decompressed* data).
4. `vbf-0x10-codec.md` — the `data_format_identifier=0x10` payload codec:
   **SOLVED** as Okumura LZSS EI=10/EJ=4; a verified unpacker is still
   **open**. Read last; it is the deepest layer of the VBF chain.
5. `ihu-bonjour-smb-discovery.md` — off-stick delivery: the unit scans
   Bonjour service types itself at boot (`_smb._tcp.local` included); the
   answer wire format is byte-proven, the unit's follow-through on it is
   **open**. Relevant to the WiFi deploy path in
   `docs/apps/sensus-app-sdk.md` §5.1. Raw source notes:
   `research-bonjour-smb-ports.md`.

Then the in-place track (Track G in `docs/PLAN.md`) — this is where
`scripts/variant-*.sh` come from:

6. `ihu-inplace-access.md` — extraction vectors WITHOUT removing the IHU:
   hotspot telnet/SMB pull, EEL-to-stick, payload pull. The variant scripts
   in `scripts/` operationalise it (see `scripts/README.md`).
7. `ihu-connected-services-dns.md` — DNS capture of the unit's connected
   services: resolved names, 0 traffic observed on the outside AP.
8. `capture-analysis.md` — machine-generated inventory of all 21 past
   captures (`tools/capture_inventory.py`): what each capture contains, the
   unit fingerprints, and the prioritized list of what is still unmined.
9. `ihu-file-export-design.md` — design of the dump path: access ladder (R1–R4),
   outbound-push design, webserver stretch, decision gate. Results land in §6
   from the car-side checkpoints.

Source-backed research notes (read after the notes above when you need the
raw sources): `research-no-mechanical-file-export.md`,
`research-ihu-files-shared-online.md`, `research-custom-app-vbf-file-export.md`,
`research-app-install-server.md`, `research-usb-install-package.md`,
`research-openihu-engmode.md`, `research-ihu-dumps-executables-spa.md`,
`research-ihu-log-export.md`,
`research-community-opensource-repos.md`.

Pair each doc with the tool that exercises its claims:

| Doc | Tool that uses/verifies it |
|---|---|
| `sensus-update-tool-analysis.md` | `tools/sensus_update.py`, `tools/sensus_gui.py`, `tools/sensus_dl.py`, `tools/packages.json` |
| `ihu-usb-contract.md` | `tools/sensus_update.py` (produces sticks to this contract), `tools/vbf_make.py` (payload side) |
| `vbf-ihu-install.md` | `tools/vbf_inspect.py`, `tools/sensus_update.py` |
| `vbf-0x10-codec.md` | `tools/vbf_inspect.py`, `tools/vbf_lzss.c`, `tools/vbf_make.py` — codec covered offline by `tools/tests/test_vbf_inspect.py`, `tools/tests/test_vbf_make.py` |
| `ihu-bonjour-smb-discovery.md` | `tools/mdns_responder.py` (raw Bonjour responder) — wire format covered offline by `tools/tests/test_mdns_responder.py` against the unit's captured packet bytes |
| `research-bonjour-smb-ports.md` | sources: `artifacts/research_sources/bonjour/` — verified: `tools/tests/round2_readiness.sh` |
| `ihu-inplace-access.md` | `tools/hotspot_host.py`, `tools/ihu_mitm.py`, `tools/ihu_sniff.py`, `tools/mdns_responder.py`, `tools/smb_dialect_probe.py` — offline: `tools/tests/test_mitm_dns.py`, `tools/tests/test_mdns_responder.py`, `tools/tests/round2_readiness.sh`; live: `scripts/variant-a..e` |
| `ihu-connected-services-dns.md` | `tools/ihu_mitm.py`, `tools/ihu_sniff.py` |
| `capture-analysis.md` | `tools/capture_inventory.py` — offline: `tools/tests/test_capture_inventory.py` |
| `ihu-file-export-design.md` | design doc; results land from `scripts/variant-e-bonjour-smb.sh` runs + the car-side checkpoints (§6) |
| `research-openihu-engmode.md` | sources: `artifacts/research_sources/openihu/` |
| `research-no-mechanical-file-export.md` | sources: `artifacts/research/no-mechanical-export/` — source-backed inventory of no-mechanical export paths: TJ 32044 EEL stick, XC40 button combo, VIDA "IHU Export Log Files", engineering mode via VDASH, telnet/SMB, SENSUS_APP sideload; platform split WinCE vs AAOS |
| `research-powervr-rogue-precision.md` | the Rogue profile's precision/caps ground truth: spec minimums (proven), Rogue lowp = fp16 per IMG (proven), the unit's DDK rows open; adr/0005 |
| `research-ihu-files-shared-online.md` | sources: `artifacts/research/ihu-files-shared-online/` — which real IHU files exist online TODAY: Volvo delivery chain open end-to-end, OpenIHU kit Discord-gated, Power6 HDD extraction on request, sls13n CE7 ARM SDK EXEs fetchable |
| `research-custom-app-vbf-file-export.md` | sources: `artifacts/research/custom-app-vbf-file-export/` — feasibility of a custom Sensus app with a built-in file browser + export-to-USB; OPEN crux = app USB-stick visibility/write + app install path + inbound-TCP enablement |
| `research-app-install-server.md` | sources: `artifacts/research/app-install-server/` — can the Gracenote update channel change/add the app-install server; config locus + TLS trust are the two OPEN gates |
| `research-usb-install-package.md` | sources: `artifacts/research/usb-install-package/` — the complete stock SPA USB-stick package: all four product classes are raw files at the stick ROOT (region increment = DBINFO+zip; market image = CHECKSUM+DBINFO.ME+MapImageSPA.001..060+MelcoMapUpdateMain_SPA.dat, 63 files; speech/Gracenote = single VBF only, NO side files); writer rules PROVEN (raw-to-root, FAT32/exFAT/NTFS, never format, image XOR regional per stick, DBINFO.ME .part-last); app branch NEGATIVE outside the lab (SENSUS_APP is ours alone; acceptance OPEN); voice VBF before map on one stick PROVEN (TJ 30991); base-map-first PROVEN (TJ 36745.1.1); recommended combined package: VBF at root verbatim + SENSUS_APP/ alongside (OPEN) + CHECKSUM as our integrity adaptation (INFERRED-safe) |
| `research-ihu-dumps-executables-spa.md` | sources: `artifacts/research/ihu-dumps-executables-spa/` — SPA IHU dumps/executables reachable TODAY (2026-12-21): delivery side UNCHANGED (Sensus Update SPA still v1.3.2 byte-identical; 11 new slugs live incl. japan SPA_JP v26w46), OpenIHU gate still CLOSED (site rebuilt — full-screen CarPlay done, Discord invite leaked on swedespeed but EXPIRED), GitHub code-search + archive.org NEGATIVE for EXE blobs/dumps; NEW hardware-spec layer for objective 4 — Volvo DoC page+PDFs (IHU 3.2=NR-0V Mitsubishi Sanda MY2020+, NR-1V MY2021+), community WinCE PNs 36010346 (2018-only)/36010929-30 (8F11/8F12)/36011649/32247688 (2019+ faster); no public CPU/RAM numbers for WinCE revisions; community pass: r/CarHacking SPA thread recovered — owner-pulled HDD image confirmed (SATA-password removal), OS on on-board flash / HDD for maps, never posted; spaycetech 519 hardware matrix (P/N+HW pairs, 90GB HDD→120/128GB SSD generation change, analog→digital mics, VIN↔IHU server binding, VIDA decrypt/unpacks VBFs, clone password-protected); v-spa.net forum shut down (manifesto: VIDA [Crypt] redaction + config-match lockout warning); commercial product open Discord verified LIVE (no files); SPA SW 5.0.5; AAOS/iCUP-era findings excluded per owner decision (sources retained in artifacts) |
| `research-ihu-log-export.md` | sources: first-hand IHU system-log export (332 files) — decodes the unit's ScreenShots_log 256-slot ring + CYCLICLOG/SWLOG002/HLversion300/E001 formats; identity card, HDD storage map, ~50-process list, Navi.exe access-violation crash, Volvo Connected Car Root CA, Benelux base map + FI/TR/KZ extensions, digital-mic confirmation |
| `research-community-opensource-repos.md` | Six newly-open-sourced community repos cross-referenced — OpenIHU sdk (MIT) + carplay-fullscreen docs, sensus-ihu CE utilities, vcm-simulator protocol, qt-toradex-wince7 build, SPA-Theme-Tool VBF themes, vbf-usb-pack USB app packages (MIT); licenses + deltas + credits |
| `research-ihu-cpu-configuration.md` | what a WinCE Sensus guest can see or measure about its CPU: MIDR `0x413FC0F2` proven; ≥3 main-CPU cores inferred from the system's own CPU accounting (per-core logging disabled — 3-vs-4 open); main-CPU/sub-CPU processor split with the emulation boundary; SoC identification tension (inferred-weakened); QEMU 11.1.4 property census — `midr`/`cntfrq` settable, `ctr`/`mpidr`/`clidr`/`csselr` not exposed |

Anything labelled **open** here is a decision point for the toolchain, not
a gap in the docs — check the labels before building on a claim.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.
