# Plan: the Sensus IHU development platform

Companion to docs/RESEARCH.md.

Primary goal: the development platform for the Sensus IHU — tooling,
environment, and knowledge base — to make modding the IHU easier.

The repo is living: the platform grows continuously and has no final "done"
state. Capability milestones and the example project give the work checkable
direction. See `adr/0001-platform-first-goal.md` for why the goal is framed
this way, and `GLOSSARY.md` for the working vocabulary.

## Scope — what modding covers

**Modding** = any change to the IHU whose write target is not the flash-resident
OS image.

In scope:

- the app layer (`\HDD3\Qt` install/replace/add) and app data;
- maps (HDD2);
- stock-updater-delivered reloads over USB (VBF/.enc — Gracenote, speech, maps);
- stock-component configuration/geometry tweaks (e.g. the CarPlay window);
- enablement (telnet/SMB/eng-mode);
- network behaviour.

Out of scope (flash modification): rewriting the flash-resident OS image —
SBL-flashed images, OS re-flash/replacement, and a VBF whose target is the OS
image itself.

Boundary rule: the target of the write, not the container format. A
stock-updater reload is in scope unless analysis shows its target is the OS
image.

## Current capabilities

What the platform already provides (every claim cited in docs/; proven items
are marked):

- Car identified: **Volvo SPA-platform car** (WinCE Sensus). Stock CarPlay is
  **enabled** on the car.
- App contract RE-verified against the prebuilt CE7 ARM examples: QtArbiter
  `[AppMng] CreateProcess`, packages under the HDD3 Qt tree as `0x000000XX`
  slots, FormatVersion 4, QtVersionRequirement=511 (docs/apps/sensus-app-sdk.md).
- App tooling: `tools/sensus_sdk.py` — `new`/`pack`/`deploy`/`usb`/`netcheck`
  CLI with telnet process control + share/FTP transfer backends and MD5-verified
  deploys; the CE7-ARM example EXEs (HelloWorld, TransparentHole) run on
  hardware.
- Scaffolded app: `apps/FileExport_app` — Qt 5.1.1 CE7-ARM source for a
  file-browser + export-to-USB utility (EXE pending the Windows toolchain).
- USB install package: `usb-package/v1` — combined sideload package (stock
  Gracenote VBF carrier verbatim + `SENSUS_APP/` FileExport slot + `CHECKSUM`
  integrity manifest + stock-conformant `assemble.sh`).
- Update delivery chain cracked and toolized: bootstrap EXE → manifest → node
  list → package; `tools/sensus_dl.py` downloads byte-identical to the stock
  tool; `tools/sensus_update.py` and the .NET port `tools/sensus-cs`
  (docs/updates/sensus-update-tool-analysis.md).
- VBF container + integrity solved: blob chain `[loc][size][data][crc16]` walked
  to exact EOF; `file_checksum` = CRC-32 over the blob region; `loc` =
  target-image offsets; no signatures on the SPA path.
- VBF `0x10` payload codec **SOLVED**: Okumura LZSS EI=10/EJ=4; all 11 blobs of
  both stock VBFs decode with per-blob CRC16 (CCITT-FALSE over decompressed
  data); generation side complete and tested (`tools/vbf_make.py`).
- NDS `.enc` map crypto **CRACKED**: per-family repeating 8-byte XOR, NDS-family
  key `921bb96a64e019af` proven across all 21 members (`tools/map_enc.py`).
- Build environment: the win11 build box (session-libvirt VM, SATA disk +
  serial `QM00001`) with VS2008 vC9 installed and verified; `vm/` PowerShell
  scripts staged for the user (vms/README.md).
- Network behaviour RE: inbound TCP is filtered unit-wide (full 1–65535 sweep
  silent); unit fingerprint + capture inventory (docs/updates/capture-analysis.md);
  in-place access vectors mapped (Track G, below).

## Platform pillars

Capability growth per pillar. Each milestone is checkable; the platform itself
is never "done".

### P1 — Build toolchain and environment

- [ ] Complete the CE7 toolchain in the win11 build box: Qt 5.1.1 CE7-ARM +
      WEC7 SDK/compiler (VS2008 vC9 done; see docs/apps/sensus-app-sdk.md and
      `vm/BUILD.md`).
- [ ] Generate import libs from our IHU's actual DLLs (`IVIExtension.dll`,
      `QtVictoriaIF.dll`, `Qt5*.dll`, `coredll.dll`) — do not trust the repo's
      stub lib.
- [ ] Build the SDK examples (`helloworld_app`, `fullscreen_app`) and
      `FileExport_app`; deploy to our IHU; verify launch, manifest discovery,
      logs, and the widget-state handshake.
- [ ] Watch for BUG-001-class issues (restore delays) on our IHU gen.
- Milestone: a working "hello fullscreen" on our car.

### P2 — App SDK tooling

- `tools/sensus_sdk.py` CLI (`new`/`pack`/`deploy`/`usb`/`netcheck`) — built,
  proven primitives.
- [ ] Resolve the install-path crux in one car visit: stick-borne package
      acceptance (`SENSUS_APP/` layout, acceptance OPEN F2.5) vs an
      installer-app vs telnet/SMB sideload.
- [ ] Resolve the USB-visibility crux: can a running app see and write the
      USB-stick volume (this decides the export-to-USB button)?
- [ ] Package the tooling so a modder can go source → package → stick without
      lab-internal knowledge.
- [ ] Adopt the OpenIHU SDK conventions (`adr/0003-openihu-sdk-conventions.md`):
      FileExport → PackageID `0x4F490080` / PartNumber `49000080AA`
      (provisional — claim it on the OpenIHU Discord first); manifest generated
      from an `app.conf`; USB stick delivery as a vbf-usb-pack DATA/CDDB VBF
      (`sw_version` bumped every build), an OpenIHU APP VBF for flasher users;
      `ihu-manifest.py`, `ihu-vbf.py` and `vbf_pack.py` carried (MIT) and
      called by `tools/sensus_sdk.py`; the `SENSUS_APP/` folder retired as
      superseded. Lands after the in-flight bench work on slot `0x00000080`.

### P3 — Install and deploy paths

- Stock stick contract mapped (docs/updates/ihu-usb-contract.md,
  docs/updates/research-usb-install-package.md): all SPA classes flat at the
  stick root, one class per stick; our `SENSUS_APP/` convention documented.
- Deploy mechanism recovered (telnet :23 + `shell.exe` process control + network
  mount `Z:` + MD5-compare) from sls13n's recovered script; our unit measured
  TCP-silent (`192.168.55.0/28`, 1100 ports), so enablement is the gate.
- [ ] Enable an inbound path on our unit (eng-mode / telnet / SMB) — the
      blocked-list crux (docs/updates/ihu-inplace-access.md).
- [ ] Package our mod as one of: (a) an update the stock updater accepts,
      (b) a sideload package + a small installer app, (c) a documented manual
      path. (An SBL-flashed image is out of scope — flash modification.)
- [ ] Verified rollback to stock (keep original files/image hashes); end-to-end
      test from a FAT32 USB stick, incl. interrupted-update recovery.

### P4 — Knowledge base

- Docs corpus: living docs (PLAN/RESEARCH/ARCHITECTURE) + bucketed research
  notes, every claim cited; the doc guard enforces layout and links.
- `AGENTS.md` working-vocabulary file for agents.
- [ ] Keep the corpus current as the pillars advance; publish curated findings
      to the public repo (hand-authored, legally neutral).
- Milestone: a modder can go from question to cited answer to working tool using
  only this repo.

## Example project — full-screen CarPlay

The canonical example of what the platform can produce: full-screen Apple
CarPlay on our car, installable by USB. Android Auto is the same class of
example on units that have it — our WinCE unit's Android Auto presence is
unverified; the stock CarPlay stack is confirmed present.

Acceptance criteria (concrete — this either works or it doesn't):

- [ ] Plug iPhone into USB → CarPlay renders on the **full portrait center
      display**.
- [ ] Stock behavior preserved: climate controls, reverse camera,
      steering-wheel controls, stock audio path, mic/Siri.
- [ ] (If config allows) phone nav shown on the 12.3" driver display.
- [ ] Install and update **from a USB stick**; clean rollback to stock.
- [ ] No permanent hardware modification; no flash-image rewrite (scope rule).
- [ ] Survives: sleep/wake cycles, phone unplug/replug, camera interrupts,
      1h+ soak.

Implementation paths (decision gate after the stock-component RE below):

| | A. Patch stock CarPlay | B. Own receiver app | C. Use the commercial product |
|---|---|---|---|
| Idea | Make the stock CarPlay component request/occupy the fullscreen surface | Build a CarPlay receiver app from scratch on the reconstructed SDK (what the commercial product did) | Install the commercial product when self-install lands |
| Effort | Low–medium (if stock CP is a standard SPA app with configurable geometry) | Very high (iAP2 + MFi auth + H.264 decode + audio + touch + DIM on CE7/Qt 5.1.1) | Low |
| Control | Limited to what the stock component exposes | Full | None; EULA/distribution unknown |
| Risk | Medium (unsigned binary patch; verify signatures/checksums in update path) | High (long tail of CE7 quirks) | Low tech, unknown licensing |
| Precedent | Porsche QNX units: patched CarPlay resolution classes | A commercial product exists → provably feasible on 3.0–3.2 | — |

Owner constraint: **do not rely on the commercial product** — DIY path (A or B);
C stays a reference implementation either way.

Stock-component RE tasks (feed the decision gate):

- [ ] Locate CarPlay on the IHU filesystem: is it a `\HDD3\Qt\0x…` package like
      the other apps, or a separate system executable? Which process owns the
      CarPlay window?
- [ ] Determine how its geometry/window is decided: manifest field, hardcoded
      layout, or HMI layout-state negotiation with the shell.
- [ ] Map the CarPlay data path end-to-end: USB → iAP2 session → MFi
      authentication (which coprocessor/DLL?) → video decode → display surface;
      audio path; touch/event path; DIM forwarding.
- [ ] Tools: Binary Ninja or Ghidra for PE32 ARM (`file`/`dumpbin` first),
      QtArbiter logs, `Z:\Temp\*.log` style tracing if we get dev access.

## Track G — in-place access and extraction

Reaching the IHU **in place**, without removing it — the source of the
system-side artifacts the knowledge base still lacks. Detail:
docs/updates/ihu-inplace-access.md (extraction vectors: hotspot telnet/SMB pull,
EEL-to-stick, payload pull) and
docs/updates/research-ihu-dumps-executables-spa.md (what is already online; the
OS lives on on-board flash while the HDD carries maps/apps — PROVEN via the
uu00hd SATA-password pull; the image was never posted). Operationalised by
`scripts/variant-*.sh`.

- [ ] Trigger a fuse-free unit boot to observe the unit's own mDNS/boot
      behavior (the owner declines fuse pulls).
- [ ] Pursue the system-side artifacts (HDD image, OS/stock executables,
      eng-mode docs). Gates unchanged; external levers: the Power6/OrBit bench,
      OpenIHU (Discord reopened 2026-12-28 — joinable; kit contents
      unverified), and human contact on the uu00hd thread.
- [ ] Land any extraction under `artifacts/` (gitignored; do not redistribute),
      or — if it must survive in git — under `docs/` or `tools/`.

## Open questions

1. What exactly is our IHU part number, hardware generation (3.0 / 3.1 / 3.2)
   and software version? PARTIALLY ANSWERED by the log export's identity card
   (`IHUInfo.txt`): HWS 32141084 AA, SWBS 31667959 AA, SWCE 32343742 AA, FL Ver
   BLD-VOLVO_SPA+ 1.21, Navi 12.02.00.01; the digital-mic evidence points to
   IHU 3.2. Still open: the official P/N↔MY generation table. See
   `docs/updates/research-ihu-log-export.md` §4.
2. Is stock CarPlay a standard SPA Qt app (→ path A plausible) or a separate
   stack? LOG EVIDENCE (feeds the example-project decision gate): CarPlay and
   Android Auto run as native WinCE processes on this unit — `ANDROIDAUTO.EXE`
   event dispatch in ERROR.LOG, `UI_CARP.LOG` + `SeLoadCarPlayApp` in CHART.LOG
   — i.e. a separate stack, not a stock Qt app. See
   `docs/updates/research-ihu-log-export.md` §9.
3. Can a third-party process reach the MFi authentication chip on our IHU gen?
   (the commercial product's existence says yes on 3.0–3.2; mechanism unknown)
4. Will the shell load a package with an unused PackageID without Volvo
   signing? (SDK examples suggest yes in dev conditions; the production shell
   may verify — acceptance OPEN F2.5)
5. Does the stock updater/signature scheme allow a self-made VBF-style package?
   (IHU-side acceptance of homebrew packages — gated on Track G artifacts)
6. Licensing: PARTIALLY ANSWERED 2026-12-23 — the OpenIHU SDK is MIT
   (`sdk/LICENSE`, "Copyright (c) 2026 X119 and OpenIHU contributors") and
   SPA-Theme-Tool is PolyForm Noncommercial 1.0.0; sls13n's repos
   (sensus-ihu, vcm-simulator, qt-toradex-wince7) still carry no root
   LICENSE — sensus-ihu does carry component licenses (ce-screenshot
   GPLv2; Reg sources LGPL-2.1+ headers). See
   `docs/updates/research-community-opensource-repos.md`.
7. NDS `.enc`: BMP key, DBINFO.ME longer keystream, NDS structure parse, and
   IHU-side install logic — open.

## Status log

**2026-12-22 — goal reframe (ADR 0001).** The primary goal changed from "a
custom full-screen Apple CarPlay update, installable by USB" to the development
platform (tooling, environment, knowledge base) for easier IHU modding;
full-screen CarPlay/Android Auto is the example project demonstrating the
platform. PLAN.md restructured around the platform pillars; the scope boundary
(flash-modification exclusion) recorded; ADR and glossary added.

**Sensus SDK track (started 2026-12-09)** — `docs/apps/sensus-app-sdk.md` + `tools/sensus_sdk.py`:
app contract RE-verified against the prebuilt CE7 ARM examples (REA/Hopper),
package format `sensus-package-v1`, and a working CLI (`new`/`pack`/`probe`/
`ps`/`deploy`/`logs`/`usb`/`info`) with telnet process control + share/FTP
transfer backends, MD5-verified deploys. Install paths: WiFi (telnet+mount,
proven primitive set from sls13n's recovered deploy script) and USB
(`SENSUS_APP/` stick layout; installer-app route to self-service). Next: car telnet access → live
`probe`/`deploy` with the prebuilt TransparentHole EXE → Windows toolchain VM.
*(2026-12-13: telnet access probed read-only on our car — `192.168.55.1` reachable, no TCP
listener on 1100 ports, so this "next" is blocked on a car-side enablement step; the
unblocked next move is the EEL-stick extraction path, docs/updates/ihu-inplace-access.md.)*

Status 2026-12-09: PC-side work is done and proven (docs/updates/sensus-update-tool-analysis.md §5.2/§7:
SND delivery scheme cracked, `tools/sensus_dl.py` downloads + verifies
byte-identical to the stock tool; map payload decoded — all `.enc`, HERE-
encrypted; enumeration closed, no package-ID catalog). OpenIHU declares
full-screen CarPlay **done** (openihu.com) but keeps all artifacts Discord-only;
the commercial product releases **2026-12-15** (partner install at launch, self-install planned).
sensus-sdk ships prebuilt CE7 ARM test EXEs (`HelloWorld.exe`,
`TransparentHole.exe`); `fullscreen_app` still needs the toolchain build.

**Update-channel track (2026-12-09, third pass)** — docs/updates/sensus-update-tool-analysis.md §5.5: the
download center's non-map products cracked (Voice Control → SPEECH DATA SPA,
Gracenote; both single-file VBFs, new product partners, same CDN); VBF v2.5
header decoded; the map zip+DBINFO attachments verified byte-identical to the
CDN; `.enc` container geometry mapped (handoff notes for the NDS task); AMI
process dump of a live IHU recorded (docs/apps/sensus-app-sdk.md §1.1). **Gracenote VBF RE done**
(§5.5.4): full 2.6 GB download md5-verified, blob chain + `file_checksum`
CRC-32 solved, `loc` = target offsets; the `0x10` payload codec is proprietary
(0x7e record framing + encoder counter identified; decoder IHU-side — needs
OpenIHU HDD image or car dump). *[Later corrected — see fifth pass below.]*
Next: NDS decryption as its own task; codec
RE when IHU artifacts land.

**VBF payload codec track (2026-12-13, fifth pass)** — docs/updates/sensus-update-tool-analysis.md
§5.5.5: the `0x10` codec is **SOLVED** — standard Okumura LZSS EI=10/EJ=4
(ring init `' '`, pos-0 terminator); `tools/vbf_inspect.py` (+ C helper
`vbf_lzss.c`) decoded **all 11 blobs of both stock VBFs, every per-blob CRC16
OK** (CCITT-FALSE over DECOMPRESSED data — the §5.5.4 hypothesis confirmed).
The "proprietary codec / deflate ruled out" reading was a first-pass decoder
bug (terminator semantics), not the codec. Payloads identified: Gracenote = 5
chained SQLite CDDB DBs (1.12M tracks, 114,537 covers); speech = 1.98 GB
MSDOS5.0 FAT volume (ASR/SDS/TTS) + SDS language zip + version INI.
Generation side complete and tested: `tools/vbf_make.py` (Okumura encoder +
container packer; `my_custom.vbf` verifies) and `tools/map_enc.py pack-zip`
(46/46 repacked Benelux members byte-identical to stock). IHU-side acceptance
of homebrew packages remains gated on Track G artifacts (blocked list in
docs/updates/ihu-inplace-access.md).

**Map-payload track (2026-12-10, fourth pass)** — docs/updates/sensus-update-tool-analysis.md §5.6: the
`.enc` map crypto is **cracked** — per-family repeating 8-byte XOR, NDS-family
key `921bb96a64e019af` proven on all 21 NDS-family members (zero runs, shared
header, common trailer; `tools/map_enc.py`). Different file types do use
different encryption, but NDS/.db/.zcf (+probable fcf/sha256sums) collapse to
one shared key; `DBINFO.ME` (longer ks, 57 B known-plaintext recovery) and
`PICTURE.BMP` are the open exceptions. External corroboration:
`bwesterb/volvo-sensus16-maps` (MIT) independently reimplements the download
channel. Next: full 1.2 GB decrypt + NDS structure parse; BMP/DBINFO.ME keys;
Europe image-parts plaintext check (may yield the installed map FS directly).

Then: stock-component RE (with artifacts) → decision gate (path A/B/C) →
toolchain build → prototype → USB packaging (downloader side already ready).
