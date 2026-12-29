# Updates — the update chain: toolchain, stick contract, VBF payloads, in-place vectors

The delivery path (stock tool, USB stick contract, VBF payloads) plus the
lab-only Track G material: getting at the IHU **in place**, without removing
it, and what the unit talks to on the network.

## How to use it

Delivery chain first — each doc answers the previous one's open cells:

1. `sensus-update-tool-analysis.md` — the entry point for any "what does
   Volvo's own tool do?" question (manifests, CDN path, `.enc` payloads,
   map/VBF install flow). The living analysis our `tools/` reimplement.
2. `ihu-usb-contract.md` — the stick the IHU accepts: detection & install
   matrix, **proven / inferred / open** per cell. The spec
   `sensus_update.py` must satisfy.
3. `vbf-ihu-install.md` — how Gracenote/speech VBF files are detected and
   installed on the unit (blob chain; CRC16 over *decompressed* data).
4. `vbf-0x10-codec.md` — the `0x10` payload codec: **SOLVED** as Okumura
   LZSS EI=10/EJ=4; a verified unpacker remains **open**.

Then the in-place track (Track G in `docs/PLAN.md`) — this is where
`scripts/variant-*.sh` come from:

5. `ihu-inplace-access.md` — extraction vectors WITHOUT removing the IHU:
   hotspot telnet/SMB pull, EEL-to-stick, payload pull. The variant scripts
   in `scripts/` operationalise it (see `scripts/README.md`).
6. `ihu-connected-services-dns.md` — DNS capture of the unit's connected
   services: resolved names, 0 traffic observed on the outside AP.
7. `capture-analysis.md` — machine-generated inventory of all 21 past
   captures (`tools/capture_inventory.py`): what each capture contains, the
   unit fingerprints, and the prioritized list of what is still unmined.
8. `ihu-file-export-design.md` — design of the dump path: access ladder (R1–R4),
   outbound-push design, webserver stretch, decision gate. Results land in §6
   from the car-side checkpoints.

Pair each doc with the tool that exercises its claims:

| Doc | Tool that uses/verifies it |
|---|---|
| `sensus-update-tool-analysis.md` | `tools/sensus_update.py`, `tools/sensus_gui.py`, `tools/sensus_dl.py`, `tools/packages.json` |
| `ihu-usb-contract.md` | `tools/sensus_update.py`, `tools/vbf_make.py` |
| `vbf-ihu-install.md` | `tools/vbf_inspect.py`, `tools/sensus_update.py` |
| `vbf-0x10-codec.md` | `tools/vbf_inspect.py`, `tools/vbf_lzss.c`, `tools/vbf_make.py` — offline: `tools/tests/test_vbf_inspect.py`, `tools/tests/test_vbf_make.py` |
| `ihu-inplace-access.md` | `tools/hotspot_host.py`, `tools/ihu_mitm.py`, `tools/ihu_sniff.py`, `tools/mdns_responder.py`, `tools/smb_dialect_probe.py` — offline: `tools/tests/test_mitm_dns.py`, `tools/tests/test_mdns_responder.py`, `tools/tests/round2_readiness.sh`; live: `scripts/variant-a..e` |
| `ihu-connected-services-dns.md` | `tools/ihu_mitm.py`, `tools/ihu_sniff.py` |
| `capture-analysis.md` | `tools/capture_inventory.py` — offline: `tools/tests/test_capture_inventory.py` |
| `ihu-file-export-design.md` | design doc; results land from `scripts/variant-e-bonjour-smb.sh` runs + the car-side checkpoints (§6) |
| `research-bonjour-smb-ports.md` | sources: `artifacts/research_sources/bonjour/` — verified: `tools/tests/round2_readiness.sh`, `tools/tests/smb1_capability_check.sh` (sudo) |
| `research-openihu-engmode.md` | sources: `artifacts/research_sources/openihu/` |
| `research-no-mechanical-file-export.md` | sources: `artifacts/research/no-mechanical-export/` — source-backed inventory of no-mechanical export paths: TJ 32044 EEL stick, XC40 button combo, NEW TJ 31602.9.5/TJ 31295.1.9 VIDA "IHU Export Log Files" (`extracted_logs` → USB, covers type 225 = V60 II), engineering mode via VDASH, telnet/SMB, SENSUS_APP sideload; platform split WinCE vs AAOS |
| `research-powervr-rogue-precision.md` | the Rogue profile's precision/caps ground truth: GLSL ES 1.00 spec minimums (proven), the seed table's grades, gpuinfo.org's precision gap, the R-Car H2 G6400 regrade and the OpenIHU "SGX" contradiction; adr/0005 |
| `research-ihu-files-shared-online.md` | sources: `artifacts/research/ihu-files-shared-online/` — which real IHU files exist online TODAY: Volvo delivery chain open end-to-end (bootstrap EXE → manifest → nodes → map zips + Sensus Update SPA v1.3.2), OpenIHU kit Discord-gated, Power6 HDD extraction on request, sls13n CE7 ARM SDK EXEs fetchable, bwesterb metadata-only; Sensus Connect MEGA image + ATA password |
| `research-custom-app-vbf-file-export.md` | sources: `artifacts/research/custom-app-vbf-file-export/` — feasibility of a custom Sensus app (USB stick / custom VBF) with a built-in file browser + export-to-USB; SDK apps use QDir/QFile/CreateFileW, `fileAccessability` defaults true, path resolver accepts absolute paths; OPEN crux = app USB-stick visibility/write + app install path + inbound-TCP enablement for a network browser; no file-browser precedent found |
| `research-app-install-server.md` | sources: `artifacts/research/app-install-server/` — can the Gracenote update channel change/add the app-install server: app catalog is Volvo-server-driven (Power6 tid519), documented SPA app channel = Sensus-cloud→VCM→IHU Remote Update Service (TJ 30592), IHU resolves the c3/cepdld chain (Ericsson CVC, pinned TLS); Gracenote VBF re-downloaded md5-identical with ZERO target slack (no room for an injected config entry); no public precedent of changing/adding the server; feasibility PLAUSIBLE-BUT-UNPROVEN — config locus + TLS trust are the two OPEN gates |
| `research-usb-install-package.md` | sources: `artifacts/research/usb-install-package/` — the complete stock SPA USB-stick package: all four product classes are raw files at the stick ROOT (region increment = DBINFO+zip; market image = CHECKSUM+DBINFO.ME+MapImageSPA.001..060+MelcoMapUpdateMain_SPA.dat, 63 files; speech/Gracenote = single VBF only, NO side files); writer rules PROVEN (raw-to-root, FAT32/exFAT/NTFS, never format, image XOR regional per stick, DBINFO.ME .part-last); app branch NEGATIVE outside the lab (SENSUS_APP is ours alone; acceptance OPEN); voice VBF before map on one stick PROVEN (TJ 30991); base-map-first PROVEN (TJ 36745.1.1); recommended combined package: VBF at root verbatim + SENSUS_APP/ alongside (OPEN) + CHECKSUM as our integrity adaptation (INFERRED-safe) |
| `research-ihu-dumps-executables-spa.md` | sources: `artifacts/research/ihu-dumps-executables-spa/` — SPA IHU dumps/executables reachable TODAY (2026-12-21): delivery side UNCHANGED (Sensus Update SPA still v1.3.2 byte-identical; 11 new slugs live incl. japan SPA_JP v26w46), OpenIHU gate still CLOSED (site rebuilt — full-screen CarPlay done, Discord invite leaked on swedespeed but EXPIRED), GitHub code-search + archive.org NEGATIVE for EXE blobs/dumps; NEW hardware-spec layer for objective 4 — Volvo DoC page+PDFs (IHU 3.2=NR-0V Mitsubishi Sanda MY2020+, NR-1V MY2021+), community WinCE PNs 36010346 (2018-only)/36010929-30 (8F11/8F12)/36011649/32247688 (2019+ faster); no public CPU/RAM numbers for WinCE revisions; community pass: r/CarHacking SPA thread recovered — owner-pulled HDD image confirmed (SATA-password removal), OS on on-board flash / HDD for maps, never posted; spaycetech 519 hardware matrix (P/N+HW pairs, 90GB HDD→120/128GB SSD generation change, analog→digital mics, VIN↔IHU server binding, VIDA decrypt/unpacks VBFs, clone password-protected); v-spa.net forum shut down (manifesto: VIDA [Crypt] redaction + config-match lockout warning); commercial product open Discord verified LIVE (no files); SPA SW 5.0.5; AAOS/iCUP-era findings excluded per owner decision (sources retained in artifacts) |
| `research-ihu-log-export.md` | sources: `artifacts/ihu-logs/` — first-hand IHU system logs (332 files, 31 MB) retrieved 2026-12-22 via a custom log export app; decodes the unit's ScreenShots_log 256-slot ring + CYCLICLOG/SWLOG002/HLversion300/E001 formats; identity card, HDD storage map, ~50-process list, Navi.exe access-violation crash, Volvo Connected Car Root CA, Benelux base map + FI/TR/KZ extensions, digital-mic confirmation |
| `research-community-opensource-repos.md` | sources: `artifacts/research/community-opensource/` — six newly-open-sourced community repos (OpenIHU sdk+carplay docs, sensus-ihu CE utilities, vcm-simulator, qt-toradex-wince7, SPA-Theme-Tool, vbf-usb-pack USB app packages) cross-referenced against our research; licenses + deltas + credits |

Anything **open** here is a decision point for the toolchain, not a docs
gap — and everything in the in-place track is car-dependent: re-verify
against the hardware before acting on it.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.
