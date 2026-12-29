---
name: sensus-development
description: Use when building Sensus apps, mods, packages or the bench.
version: 1.0.0
author: VenRaij
license: MIT
metadata:
  hermes:
    tags: [sensus, apps, vbf, build, emulation]
    related_skills: [aoihu-lab, reverse-engineer-anything]
---

# Sensus development — apps, modifications, packaging, emulation bench

Build, package, deploy and verify Qt applications for the Volvo Sensus IHU (SPA
platform, WinCE 7), carry data modifications through stock-updater VBF reloads,
and run the car-free emulation bench. Reference vehicle: a MY2020 Volvo V60 with
WinCE Sensus (SPA, type 225) — WinCE paths apply to it; Android-Automotive
Sensus (MY2022–23+) does not. All paths are relative to the repository root
(the directory holding `tools/`, `emulation/`, `apps/`); this file carries the
workflow and the one-line rules — the depth lives in this skill's `references/`.

## 1. When to Use / When Not

Use for: writing, scaffolding or building a Sensus SPA app (Qt 5.1.x on WinCE 7
ARM); packaging it (manifest, package tree, APP/DATA VBF, USB stick delivery);
deploying to the unit or the bench and verifying on device; carrying data
modifications via VBF containers; inspecting Volvo containers (VBF, NDS, map
images, `.enc`); creating and driving the emulation VMs (build box, bench).

Not for (→ the `aoihu-lab` skill): network/capture experiments, hotspot
work, TLS/DNS forensics, on-unit log export, secret scrubbing, VM disk
inspection. In the private lab workspace load `aoihu-lab` too — it carries
workspace-specific directives this skill deliberately omits.

## 2. Decision tree

- "I want to write an app" → Phases 0–5 below.
- "I want to carry a data modification" → §9 Modifications.
- "I want to test without the car" → Phase 0 (build VM) + Phase 5 (bench).
- "I want to inspect a VBF or another container" → §10 RE tooling, plus §9 for
  the VBF decode/encode pair.
- "I want it on a USB stick" → Phase 3 (delivery routes).
- "I want it on the unit" → Phase 4 (deploy).
- "I want to touch the vehicle's network" → stop; that is `aoihu-lab` territory.

## 3. Phase 0 — Environment

Toolchain prerequisites — none ship in a package feed; one-time manual install
(install/repair recipe: `references/sensus-app-build.md`):

1. **Visual Studio 2008 (vC9)** — provides `nmake` + the MSVC toolset. The stock
   `vcvarsall.bat`/`vcvars32.bat` can exit 0 while leaving PATH untouched
   ("vcvarsall lies") — set PATH/INCLUDE/LIB with a custom env script and
   verify `where cl` before building.
2. **Qt 5.1.x for WinCE 7 ARM** (Toradex CE7 build) — the WinCE `qmake.exe` +
   the `Qt5*.lib/.dll` set. Confirm `qmake -query QMAKE_XSPEC` reports a
   **wince** spec, not a desktop one (`QMAKE_SPEC` may report the host
   `win32-msvc2008`; use `QMAKE_XSPEC` and the ARM link flags).
3. **Windows CE 7 SDK / Platform Builder** — provides the armv4i cross
   compiler.

- `check-toolchain.ps1` (lab-only build-box script) detects all three and exits
  0 only when all are present.
- `SENSUS_SDK` must point at the directory containing `spa\sensus_spa.pri`
  (in this repo: `vendor/sensus-sdk/sdk`).
- The Qt WEC7 runtime comes from SOURCE via the Toradex recipe (Qt 5.1.0 was
  never officially built for WEC7); build loop + confirmed error→fix catalog:
  `references/qt-wec7-porting.md`.
- Gotchas that cost sessions (both PROVEN): after the Qt build completes, run
  `nmake install` in the build tree to populate the `-prefix` dir — a completed
  build alone leaves the prefix qmake dead (`Unknown module(s) in QT: quick
  qml`); and build apps with the PREFIX qmake, not the build-tree qmake (the
  build tree's `qtbase\bin\qt.conf` carries `Prefix=..`).

Build-VM creation (`emulation/` layout): `emulation/install-build-vm.py <Windows.iso>`
installs Windows + every compiler + Qt + the app package unattended (~60 GB disk,
8 GB RAM, 3–4 h; the WEC7 product key and the licence prompts are human input);
`emulation/install-all.py <iso>` adds the WinCE bench VM, `install-wince-vm.py`
the bench alone. Setup guide + tested status: `emulation/README.md`.

## 4. Phase 1 — Scaffold

```
python3 tools/sensus_sdk.py new <name> [--dir DIR] [--display-name NAME] [--package-id 0xNNNNNNNN]
```

- Layout produced: `app/` (`ManifestFile.ini`, `qml/main.qml`, `icon.png`, `tile.png`,
  `languages/`), `project/<name>.pro`, `src/main.cpp`, `data/LocalSettings.ini`;
  manifest carries `FormatVersion = 4` + `QtVersionRequirement = 511`; the package
  ID must fall in the third-party range 1..0x000000FF (scaffold default `0x00000080`).
- **`.pro` path rule**: qmake resolves `SOURCES`/`HEADERS` relative to the `.pro`
  file's directory, not the CWD — with the `.pro` in `project/` and sources in a
  sibling `src/`, entries must be `../src/main.cpp`. Before trusting a scaffold's
  paths, diff them against a working SDK example (`examples/transparent_hole_app`).
- **Own `main.cpp` ⇒ `SENSUS_SPA_NO_DEFAULT_MAIN = 1`** in the `.pro`, set
  BEFORE `include($$(SENSUS_SDK)/spa/sensus_spa.pri)` — otherwise the SDK's
  default `SensusSpaAppMain.cpp` duplicates `main`.
- `registerSpaApplicationViewerQmlType()` needs
  `#include "SpaApplicationViewer.h"`.
- Worked example: `apps/FileExport_app` — QDir file browser + USB-export probe +
  minimal HTTP server, logging every volume/mount/write/bind to
  `\Temp\FileExport.log` so a session answers its questions even when UI/network fail.

## 5. Phase 2 — Build

```
set SENSUS_SDK=<dir containing spa\sensus_spa.pri>
cd project && qmake <name>.pro && nmake    # EXE lands in ..\app\ (DESTDIR = ../app)
```

- For a CE7-ARM build, set `VCInstallDir` before qmake (or run qmake from the same
  cmd environment as vcvarsall); for nmake, start from the custom vcvars-env script
  and prepend the WEC7 cross-compiler PATH plus the SDK INCLUDE/LIB dirs — the
  generated makefile's PATH/INCLUDE/LIB macros alone do not establish the child
  compiler environment (`references/sensus-app-build.md` §Build).
- MSVC2008/vC9 source limits (all PROVEN): NO C++11 raw string literals — use
  `QString::fromLatin1("...")`; `QByteArray = QString` has no `operator=` —
  append `.toUtf8()`; `QDir` has no `info()` — use `QFileInfo(p).isWritable()`.
- **Import lib ≠ runtime DLL**: `lib/ce7-arm/IVIExtension.lib` in the SDK
  bundle is a STUB — regenerate import libs from the real IHU DLLs for a real
  build. An import `.lib` is link-time only: the WinCE loader still needs
  `IVIExtension.dll` / `Qt5*.dll` beside the EXE, else the app exits with
  `Unable to import library ...`.
- Depth — build loop, porting fix catalog, reduced-STL diagnosis order:
  `references/qt-wec7-porting.md` (check before re-deriving any fix; fold new
  fixes into the patch files — a fix left only in the guest is lost).

## 6. Phase 3 — Package

Conventions are settled in `adr/0003-openihu-sdk-conventions.md` (OpenIHU SDK
conventions — read it before packaging decisions):

- **IDs**: PackageID `0x4F490080` / PartNumber `49000080AA` for FileExport —
  provisional until registered with the OpenIHU project. Bench/deploy paths still
  use slot `0x00000080` (`emulation/paths.py` is the single source); the renumber
  lands after the in-flight bench work — grep for the slot before renumbering.
- **Manifest**: generated from `app.conf` via the OpenIHU `ihu-manifest.py`,
  never hand-edited — UTF-16LE BOM, CR CR LF line ends (factory layout), every
  mandatory key, icons app_pane 84² / mini 80² / tile_icon 176².
- **APP VBF**: via OpenIHU `ihu-vbf.py` — for users who have a VBF flasher.
- **USB delivery (primary route)**: a vbf-usb-pack DATA/CDDB VBF — the unit's
  own software download installs it from a stick, NO flasher required. Every
  build bumps the header `sw_version`: the unit silently skips a package whose
  version equals the installed one.
- Open items (labelled): manifest CR-CR-LF vs CRLF acceptance on the unit is
  untested; the unsigned DATA container and the borrowed CDDB part number are
  proven on the tool author's units, open for this vehicle.

State on this branch (be accurate when scripting): the `ihu-manifest.py` /
`ihu-vbf.py` / `vbf_pack.py` carry and the ID renumber have NOT landed yet —
today `sensus_sdk.py pack` assembles `build/0xXXXXXXXX/{app,data}` +
`package.json` (an md5 manifest) and `sensus_sdk.py usb` writes the legacy
`SENSUS_APP/` stick layout; treat both as scaffolding toward the ADR target.

`usb-package/` = USB-stick install packages (structure tracked; `*.vbf`
payloads gitignored). v1: stock Gracenote VBF as carrier (verbatim, the
Volvo-blessed path) + the FileExport package + `CHECKSUM` — CRC32-IEEE, 8-hex
lowercase, one line per file in a fixed order documented in
`usb-package/v1/README.md`. `assemble.sh` mirrors the stock writer: raw files
at the stick root, one class per stick, hard-block a non-FAT32/exFAT/NTFS
stick, warn (never format) on a non-empty stick. `SENSUS_APP/` is superseded
by the vbf-usb-pack route per the ADR; v1 stays as the reference.

## 7. Phase 4 — Deploy

Drive the build VM from the host through the QEMU guest agent — the guest sits on
user-mode NAT, so the agent is the control channel (`python3 emulation/build-box/guest.py …`):

- `up [--window]` / `down` — start (prints a VNC address) / stop the VM;
- `package` — build stubs + FileExport, collect the app package into
  `apps/FileExport_app/build/0x00000080` (paths defined once in
  `emulation/paths.py`);
- `ps SCRIPT.ps1 [SEC]` — run a PowerShell script in the guest (the staged,
  lab-only build-box scripts: `check-toolchain.ps1`, `build-fileexport.ps1`,
  `deploy-to-ihu.ps1`, `install-helper-tools.ps1`);
- `push LOCAL GUEST` / `fetch GUEST LOCAL` — copy files in/out;
- `tools/sensus_sdk.py probe|ps|logs` — telnet banner + process list, process
  list, pull `\Temp\<App>.log`.

On-unit deploy mechanism (`deploy-to-ihu.ps1`, ported from the recovered
deployer; also `sensus_sdk.py deploy --ip <IHU_IP> [--launch]` with a `--share`
or `--ftp-host` transfer backend): telnet to the IHU (:23) →
`shell.exe -c gi proc` (list processes) → `shell.exe -c kp <slot>` (stop the
app) → replace the EXE under `\HDD3\Qt\0x000000XX\app\` → MD5-verify source ==
dest. Packages live under the HDD3 Qt tree as `0x000000XX` slots (`app/` +
`data/` + `ManifestFile.ini`); `QtArbiter.exe` discovers apps via
`ManifestFile.ini` (`[AppMng] CreateProcess`).

Constraints (labelled): the unit's inbound telnet/SMB was TCP-silent in captures
(full 1–65535 sweep), so `-IhuIp` is TBD and engineering mode may be required;
the vehicle's WiFi is 192.168.55.0/28 (router `.1`); the destination drive must
already be mounted (the deployer assumes `Z:`; `-SharePath` creates it).

Guest-exec environment rules (all PROVEN on the Qt build — keep them):

- Omit the `env` key so the child inherits the agent's machine environment —
  an empty `env` yields an EMPTY environment and breaks `%VS90COMNTOOLS%`/PATH
  chains (nmake exits 9009, `'vsvars32.bat' is not recognized`).
- Run guest code as pushed script files (`-File` for `.ps1`, a `.bat` for cmd),
  never inline: guest-exec mangles `$` variables and embedded quotes, and stdout
  capture intermittently returns empty under load — redirect to a file and read back.
- Push files via `guest-file-write` (QMP buf-b64), not a `-EncodedCommand`
  carrying large base64 blobs (exceeds the ~32 KB CreateProcess limit).
- Call PowerShell by full path (`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`);
  `-EncodedCommand` takes base64 of UTF-16LE; decode `out-data` as cp1252/ANSI,
  never UTF-16.
- The agent drops under guest load and after reboots: wrap every guest-exec in
  a retry loop, treat empty/non-JSON replies as failures; if it stays down,
  destroy + start restores it in ~60 s. Disable guest sleep (`powercfg`).
- Keep poll cells under ~140 s (a 300 s cell kills the tool kernel and loses
  state); launch long guest builds detached (`Start-Process ...
  -RedirectStandardOutput`) so they survive.

Never put the bench stub DLLs on a vehicle — `IVIExtension.dll`, `libEGL.dll`,
`libGLESv2.dll`, `dnsapi.dll` in the bench package are stubs; the real unit
has its own.

## 8. Phase 5 — Verify (bench)

The bench is a WinCE 7 `vexpress-a15` QEMU VM resembling the SPA IHU (2 GiB
RAM, cortex-a15 with the unit's MIDR value, portrait 768x1024, native eMMC +
HDD images). Honest limits: generic CE 7.00, not the stock OS build; QtArbiter,
the HMI shell, its show/hide signals and USB export are not emulated; the GPU
is not a PowerVR; one CPU core (`emulation/wince/README.md` has the evidence).

Daily loop (after changing the app or a stub):

```
python3 emulation/build-box/guest.py up && python3 emulation/build-box/guest.py package \
  && python3 emulation/build-box/guest.py down
python3 emulation/install-wince-vm.py        # bench STOPPED — rewrites the app volume
python3 emulation/bench.py up                # add --window for a window; else use the VNC address
python3 emulation/bench.py gltest && python3 emulation/bench.py app
python3 emulation/bench.py get '\Temp\X.log' F && python3 emulation/bench.py shot F.png
python3 emulation/bench.py down
```

- Judge by a FRESH screenshot plus the log — delete old screenshots first; a
  stale one looks like a pass.
- "Running" = the taskbar plus an unchanged screen (bench.py waits for exactly
  that), never a fixed sleep — boot time varies with host load.
- Guest writes reach the disk image late: poll the image for the file
  (bench.py get does). `dir` hides ROM system files — do not grep it for
  coredll.
- Keys: press+release in ONE QMP `input-send-event`; held keys make a busy CE
  repeat them, and a mistyped Run-box path reads as "cannot find file or a
  component" — dismiss the error and read the Run box before blaming a DLL.
- Graphics: `glremote`+`glhost` render on the host GPU (Linux; needs
  /dev/shm ≥ 2 GiB — containers `--shm-size=3g`); `softgl` is the fallback
  (Qt's own shaders only). No EGL after ~15 s = glhost is not running.
- App package: `qwindows.dll` goes in `app/platforms/` (Qt searches
  `<exe dir>/platforms`, not `plugins/`); ship the QML modules +
  `Qt5Widgets.dll` beside the exe; run `strip_accessible.py` (no accessibility
  in this Qt); Qt imports EGL/GLES by ORDINAL — keep the `.def` ordinals.
- Testing changes safely: use a second VM (`--dir`), never a VM you care about;
  before touching `emulation/wince/fat32.py` or `disks.py`, hash the images they
  build and compare afterwards (deterministic builds); keep real dates, fault
  codes and IDs from unit logs out of `disks.py`.

Reachability of the real unit: `python3 tools/sensus_sdk.py netcheck --gateway
<ip>` — READ-ONLY bare TCP probes (64 threads); verdicts print ONLY at the
end, so monitor a long sweep by process liveness, not log growth.

## 9. Modifications (VBF / data)

Write-target rule (repo GLOSSARY): a modification may target anything EXCEPT
the flash-resident OS image — the "flash modification" boundary is defined by
the write target, not the container format. Stock-updater VBF reloads are in
scope unless their target is the OS image. Data/software VBF reloads (the
Gracenote/Speech pattern) are the proven carrier class.

Tools:

```
python3 tools/vbf_inspect.py walk FILE               # header + blob chain
python3 tools/vbf_inspect.py crc FILE                # file_checksum vs header field
python3 tools/vbf_inspect.py decode FILE IDX -o OUT  # one blob
python3 tools/vbf_inspect.py decode-all FILE -o DIR  # all blobs, CRC16-verified
python3 tools/vbf_make.py make PAYLOAD --part N --ver AA --loc 0 -o OUT.vbf
python3 tools/vbf_make.py verify VBF                 # walk + crc + decode round-trip
```

Container facts (PROVEN, per the `vbf_inspect.py` docstring): a text header
ending `}` + 6 zero bytes, then a chain of
`[DATA_START u32 BE][DATA_LENGTH u32 BE][DATA][CRC16 u16 BE]` blobs landing
exactly on EOF; per-blob CRC16 = CCITT-FALSE over the DECOMPRESSED data;
`file_checksum` = CRC32-IEEE over payload..EOF; the `0x10` payload codec is
Okumura LZSS EI=10/EJ=4 (pos 0 = stream terminator; bulk decode via
`tools/vbf_lzss.c`). `vbf_make.py` recomputes `file_checksum` and guards two
encoder/decoder mismatches (ring pre-fill, pos-0 match).

Decoded-tree conventions: content-correct extension via
`vbf_inspect.content_extension` (SQLite → `.sqlite`, `[section]` → `.ini`, text
→ `.txt`, else `.bin`); use the container's DECLARED names when it records a
file map (a VBF header `description` block's `F=`/`l=` entries), verifying each
mapping by exact size match (`l=` == the blob's decoded size) — inferred labels
are a FALLBACK only when no declared name exists; leave canonical map
extensions (`.NDS/.fcf/.zcf/.db/.BMP/.ME`) and stock files (`CHECKSUM`,
`LICENSE`, `MapImageSPA.00N`, `*.enc`) unrenamed even when `file` reports
generic "data"; every decoded-output tree gets a README alongside (source,
size, CRC, contents, mapping proof); when renaming an artifact cited in tracked
docs, grep docs/tools/scripts for the old basenames and patch every reference.

Worked example — Gracenote (all PROVEN): `31667039AA.vbf` (2,804,498,761 B); the
header `description` block carries a file-level map AND the install target
`P=HDD4\CDDB\LocalDB\` (HDD4 — distinct from the HDD3 app tree); payload =
`Version.txt` + `gn_{mdata,lists,itxt,itoc,cds}.gdb` (SQLite, page 1024). The
target region has ZERO slack (blobs tile [0x48, 2978273352), no freelist) — an
injected blob must extend/restructure the container (`vbf_make.py`) or write elsewhere.

## 10. RE tooling pointers

- `tools/nds_container.py` — Volvo/HERE NDS delivery containers (8-byte header + N × 4 KiB blocks).
- `tools/map_enc.py` — map-update `.enc` XOR-keystream decode (the NDS-family
  key is PROVEN; keys vary per file family).
- `tools/mapimg.py` — read the FAT32 map-image parts without mounting.
- `tools/sha256sums.py` — map-delivery sha256sums format.
- `tools/ihu_logs.py` — on-device log exports (`\HDD6\ScreenShots_log` 256-slot ring, CYCLICLOG format).

Analysis docs in the repo (cite by bare filename; resolve them in the checkout
you are on): `sensus-update-tool-analysis.md` (the delivery chain — bootstrap
EXE → manifest → node list → packages — already toolized in
`tools/sensus_dl.py` / `tools/sensus_update.py`), `sensus-app-sdk.md` (the app
SDK contract), `vbf-0x10-codec.md`, `vbf-ihu-install.md`,
`ihu-usb-contract.md`, `ihu-inplace-access.md`, `ihu-file-export-design.md`,
and the map RE notes (`nds-container.md`, `map-image-fat32.md`, `bmp-key.md`,
`dbinfo-me-keystream.md`, `sha256sums-format.md`).

Standing rule: check the repo's RE docs BEFORE any new analysis — and before
building any behaviour the user assumes exists. The premise is often wrong,
and the delivery/update chain is usually already analyzed and toolized;
re-deriving it is wasted work.

## 11. Pointers to aoihu-lab

The `aoihu-lab` skill (a profile skill, not stored in this repo) owns everything
network-facing and workspace-specific: hotspot + network capture experiments
and the variant decision table; TLS/DNS forensics (CENP/MQTT handshakes, cert
surgery, verification); no-mechanical file/log export research + IHU log-format
decode (its `references/ihu-log-export.md`); VM disk inspection / boot triage
(`references/vm-disk-inspection.md`); secret scrubbing + public-guard procedure
(`references/secret-scrubbing.md`); the repo's doc-guard and shared-sync rules.

Load it together with this skill when working in the lab workspace. Keep this
skill's files public-clean: no car-identifying values, "reference vehicle"
phrasing, bare filenames for lab-only or clone-internal doc citations.

## 12. Skill maintenance — repo is the source of truth

This skill is installed into the agent profile by `skills/install.py`. Never
edit an installed copy in place (and the curator is pinned not to touch it):
edit the repository copy under `skills/`, commit it, then re-run
`python3 skills/install.py install --dest <agent-skills-dir>`. The
installer's `check` command reports any drift between the two.
