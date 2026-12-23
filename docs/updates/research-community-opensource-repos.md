# Community open-source repos — cross-reference (2026-12-23)

Scope: five repos newly open-sourced around the Volvo SPA Sensus IHU —
[x119/OpenIHU](https://github.com/x119/OpenIHU), [sls13n/sensus-ihu](https://github.com/sls13n/sensus-ihu),
[sls13n/vcm-simulator](https://github.com/sls13n/vcm-simulator),
[sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7),
[aaayd/SPA-Theme-Tool](https://github.com/aaayd/SPA-Theme-Tool). Method: depth-1 clones read in
full (sources, docs, licenses, binaries); every fact below is compared against our existing docs.
Clones read 2026-12-23 at tips: OpenIHU `c66f530`, sensus-ihu `6004692`, vcm-simulator `c2df38e`,
qt-toradex-wince7 `1bd80a5`, SPA-Theme-Tool `bff20a6`. Grading: **proven** = directly observed in
clone sources/binaries; **inferred** = reasonable from labels or cross-references; **open** = not
verifiable from the sources alone. Legal stance: the owner's own vehicle and public sources only;
open-standards protocols; no Volvo/HERE content is redistributed here; public URLs only — no
binaries are carried in the repo (clones stay gitignored).

## Summary

| Repo | What it is | License | Relevance to this workspace |
|---|---|---|---|
| [x119/OpenIHU](https://github.com/x119/OpenIHU) | Community SDK (v0.1 preview) + full-screen CarPlay patch guides | MIT (`sdk/` only; none at root) | Toolchain / app-model / delivery corroboration; new hardware facts |
| [sls13n/sensus-ihu](https://github.com/sls13n/sensus-ihu) | Windows CE 7 ARM utility collection for the IHU | None at root (components: GPLv2 ce-screenshot, LGPL-2.1+ Reg sources) | Device-access + cert/touch/firewall utilities; six public CE binaries |
| [sls13n/vcm-simulator](https://github.com/sls13n/vcm-simulator) | Python simulator of the VCM↔IHU WiFi protocol | None | VCM↔IHU UDP protocol ground truth for the app-install channel |
| [sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7) | Qt 5.1.0 WinCE7 build scripts (Toradex board) | None | P1 toolchain-recipe corroboration (non-IHU board) |
| [aaayd/SPA-Theme-Tool](https://github.com/aaayd/SPA-Theme-Tool) | SPA application-VBF theme recolouring tool | PolyForm Noncommercial 1.0.0 | Application-VBF FAT32/image.iarc + skin facts |

## 1. x119/OpenIHU — community SDK + CarPlay guides

**What it is.** Open, non-commercial community project building new apps for Sensus in SPA/CMA cars
(openihu.com; "not affiliated with or endorsed by Volvo Cars"); the root README states OpenIHU sells
nothing and is separate from the commercial product (ihudeployment.com) — **proven** (README.md).

**License.** No license at the repo root (**proven**). `sdk/LICENSE` = MIT, copyright line
"Copyright (c) 2026 X119 and OpenIHU contributors" (**proven** — exact); `sdk/README.md` states the
SDK code+docs are MIT and that "sensus-sdk has its own terms" (**proven**).

**Contents.** `sdk/` v0.1 preview: README, LICENSE, Makefile/sdk.mk, `crt/` (crt0.c, entry.s,
ihulib.c), `include/ihu/`, `spec/`, `runtime/{ihuboot,qmlhost}`, `samples/{hello-qml,hello-tile}`,
seven Python tools (ihu-autostart-patch, ihu-cefix, ihu-check, ihu-cxximports, ihu-genimports,
ihu-manifest, ihu-vbf), `docs/{deployment,emulator,native-apps,qt-apps,system-notes,toolchain}.md`,
`emu/ihu-emu-install.sh`; plus `docs/carplay-fullscreen/` (README, PATCHES, ihulib.py, patch_app.py,
patch_os.py, vbf_tool.py). **No prebuilt binaries anywhere** — no .exe/.dll/.so/.bin (**proven** —
find over the whole clone).

**External facts (each proven as documented in the clone):**
- Hardware: the IHU is a "Mitsubishi PCB-NAVI-A, Renesas R-Car H2 / Cortex-A15, Windows Embedded
  Compact 7 on ARM" (`sdk/README.md`); the CarPlay guide adds a Mitsubishi-built "v3.0" IHU with a
  9" portrait screen. Our hardware research (`research-ihu-dumps-executables-spa.md` rows h1/h2/h10)
  recorded no public CPU/RAM figures — this README adds an SoC/CPU-class claim; community grade.
- Boot chain: AppLoader.exe mounts eMMC (\SD, \SD2) → Startup.exe starts apps from a built-in table
  in groups g1..g19 (g11 = QtArbiter) → QtArbiter.exe (\SD2\APL) runs Qt packages under \HDD3\Qt.
  Native apps are "FDB servers" for HMIManager via UICommonLib.dll; HMIManager connects only ~35
  built-in process names, so a new exe name cannot register as an HMI screen.
- App model — two routes: (a) Qt/QML tile app = zip inside an APP VBF; the view exe is built with
  sls13n/sensus-sdk (MSVC 2008 + Qt 5.1) or the experimental clang `qmlhost` (never run on a unit);
  (b) native C app built with clang/lld on Linux/macOS against coredll + GLES2, started through an
  autostart hook that patches a copy of a stock \SD2\APL program.
- Delivery: Qt tile app = a new APP VBF with its own part number (header sw_part_type=APP,
  ecu_address=0x1201, data_format_identifier=0x00, no signature; name block 0xFFFFFFFF, zip
  0xFFFFFF02); install on a car NOT yet confirmed. Native app = files under `\SD2\APL\OpenIHU\`
  inside the app-partition VBF (part 32141790, ~243 MB); route not tested on a car. The SDK builds
  VBFs but does not flash — flashing needs a tool such as OrBit/DSA.
- CarPlay fullscreen: stock CarPlay 748×480 letterboxed; patched to native 748×840 between the
  status and climate bars; the parts EXE_32141790.vbf (app ~243 MB) + EXE_32141792.vbf (OS ~74 MB)
  are a matched pair (mismatch → black screen). Scripts reproduce the car-tested build (B13 app +
  B17 OS) byte for byte; the decoder "start at 960 wide" trick is credited to sls13n. Car-only
  testing still **open**.
- Qt on the unit: "Qt 5.1.0, MSVC 2008 ABI, wchar_t = unsigned short, qreal = float"
  (the SDK's `qt-apps.md` doc), while factory manifests carry `QtVersionRequirement=511` — an internal
  tension recorded under §4.
- The root README credits sls13n/sensus-sdk "by Saki (sls13n)" as the basis of the SDK.

**Cross-reference deltas:**
- `docs/RESEARCH.md` (OpenIHU section): "GitHub `x119/OpenIHU` is a README-only stub" → **stale**;
  corrected inline 2026-12-23. The repo now carries `sdk/` (MIT) + `docs/carplay-fullscreen/`.
  **proven**.
- `docs/ARCHITECTURE.md` (Public SDK bullet): the "no prebuilt EXEs" statement is **confirmed** —
  no .dll/.so/.bin either. **proven**.
- `docs/PLAN.md` open item 6: the MIT claim is confirmed verbatim. **proven**.
- The CarPlay patch method and the SDK toolchain ARE now public; what remains non-public is the
  car-tested build artifacts/VBFs themselves (users supply their own stock files). The OpenIHU
  Discord remains closed (see `research-openihu-engmode.md`) — the GitHub repo does not reopen the
  kit gate. **proven** (docs) / **open** (Discord contents).

**Credit.** [x119/OpenIHU](https://github.com/x119/OpenIHU) — OpenIHU community repo: SDK (MIT) and
full-screen CarPlay guides/patch scripts; the SDK builds on sls13n/sensus-sdk.

## 2. sls13n/sensus-ihu — Windows CE utility collection

**What it is.** A collection of small Windows CE 7 ARM utilities for the Sensus IHU: CopyFile,
ProcessRunner, Reg (ReactOS port), certce (certificate store), ce-screenshot, ce-touch-console
(native touch + physical Home-button press), ce-firewall-manager, plus a WinCE7 console replacement
(cmd.exe + console.dll). The repo root has NO README and NO LICENSE (**proven** — find).

**License.** None at root (**proven**). `ce-screenshot/LICENSE` = full standard GPL v2 text
(**proven** — exact file read; copyleft — matters for reuse). `Reg/reg.c` carries LGPL-2.1+
ReactOS headers ("Copyright 2008 Andrew Riedi … Hugh McMaster … or (at your option) any later
version"; **proven**). All other tools: no license file (**proven**). ProcessRunner README:
"provided as-is for educational and automation purposes".

**Contents + binaries.** Exactly six shipped binaries (**proven** — find over the clone):
`CopyFile/bin/ARM/Release/CopyFile.exe`, `ProcessRunner/bin/ARMv7/Release/ProcessRunner.exe`,
`Reg/ARMv7/Release/Reg.exe`, `certce/Toradex_CE700 (ARMv4I)/Debug/certce.exe`,
`misc/WinCe7-console/cmd.exe`, `misc/WinCe7-console/console.dll`.

**Binary verification** (PE-header parse + `file(1)`, cross-checked with an automated RE pass;
structural results **proven**): CopyFile/ProcessRunner/certce/cmd/console → Machine 0x01C2
(ARM Thumb), Subsystem 9 (WINDOWS_CE_GUI), OS 7.0. **Reg.exe anomaly**: Machine 0x01C2 but
Subsystem 3 (standard CUI) + OS 5.0 — the only one of the six not CE-stamped, consistent with its
ReactOS desktop-tool lineage; whether it runs on WEC7 is **open**. The "ARMv7"/"ARMv4I" labels come
only from directory names → **inferred** (machine 0x01C2 does not distinguish v4T/v7).

**External facts (proven):** display coordinates 768×1024 (ce-screenshot / ce-touch-console
READMEs); a physical Home button reachable through the OEM remote-control event queues
(ce-touch-console — UI automation without a touch driver); VCM-side IP 198.18.32.1 in firewall
examples (matches vcm-simulator); USB paths \UH10/\UH50 (ProcessRunner); build environment
VS2008 (VC9) + Toradex CE700 SDK across the tools; certce imports PFX/P12 plus CRT/CER (DER with
PEM fallback, certce.cpp:672-716) with -store/-location options; ce-screenshot captures the
composed display (768×1024 24-bit BMP via OEM GraphicsLib.dll) and its header cites
sls13n/sensus-vnc commit 26cf059 (that repo not cloned here — **open**).

**Cross-reference deltas:**
- `docs/ARCHITECTURE.md` (Public SDK bullet): "only public WinCE-7-ARM binary corpus" → nuance added
  2026-12-23: the SDK remains the only public WinCE-7-ARM **application** corpus; sensus-ihu adds
  public **utility** EXEs plus the console replacement. **proven**.
- `docs/PLAN.md` open item 6: "no root LICENSE" confirmed; component licenses recorded
  (GPLv2 / LGPL-2.1+). **proven**.
- New public facts: native physical Home-button press; cert store accepts CRT/CER (DER/PEM), not
  just PFX; BFE/WFP firewall management with a VCM-origin example. **proven**.

**Credit.** [sls13n/sensus-ihu](https://github.com/sls13n/sensus-ihu) — Windows CE utility
collection for the IHU (registry, certificates, screenshots, touch, firewall).

## 3. sls13n/vcm-simulator — VCM↔IHU WiFi protocol simulator

**What it is.** A Python state-machine simulator replicating the Volvo VCM (Vehicle Connectivity
Module) WiFi enable/connect protocol for testing against the IHU; plus an interactive IHU client,
tests, a protocol analyzer, and a liveness broadcaster. No LICENSE file anywhere (**proven**).

**Protocol facts (each verified against the sources — proven):**
- Transport: UDP, port 50000 on both sides; VCM 198.18.32.1, IHU 198.18.34.1; the liveness
  broadcaster targets 198.18.255.255.
- Framing: 7 B header + 1 B length + 3 B subheader + 1 B sequence + variable data.
- Subheaders: a40d00/a30f00 ping; a40002 setup trigger; a40d05 SSID broadcast; a40802 WiFi
  password; a30802 = setup sub-request 3 AND connection-complete (dual role — refinement of the
  "setup completion" phrasing).
- ACK: data 02700000, echoing header/subheader/sequence; never re-ACK an ACK
  (vcm_state_machine.py: "CRITICAL: Never respond to ACKs").
- State machine: IDLE → HANDSHAKE → SETUP → WIFI_SCANNING → WIFI_CONNECTING → WIFI_CONNECTED;
  IHU-triggered transitions documented; periodic 5 s broadcasts in the scanning/connected states;
  status flags 00 not connected / 40 connected / 80 in progress / 20 setup mode.
- Known issues (as stated by the repo): all IHU communication uses TLS; the IHU requires correct
  date/time for internet access but the mechanism by which the VCM sets IHU datetime is **unknown
  (open)**; an SSID-visibility quirk with a documented workaround (root cause **open**).

**Cross-reference deltas:**
- Our app-install research (`docs/updates/research-app-install-server.md`) documents the SPA app
  channel as Sensus-cloud → VCM → IHU (Remote Update Service, TJ 30592 — PROVEN for its era,
  INFERRED-for-SPA) and IHU/TCAM/VCM connectivity certificates (TJ 36626.1.0). The simulator gives
  a concrete, source-backed shape for the VCM↔IHU leg (UDP :50000 framing + setup handshake),
  corroborating the VCM's mediating role. Grade: protocol facts **proven** (in the simulator
  sources); match against the real unit **open** (their own capture-based reconstruction).
- VCM IP 198.18.32.1 independently matches sensus-ihu's firewall examples. **proven** (both repos).
- GLOSSARY.md: VCM pinned as "Vehicle Connectivity Module" (term confirmed by the repo and our TJ
  usage; see the glossary entry).

**Credit.** [sls13n/vcm-simulator](https://github.com/sls13n/vcm-simulator) — VCM WiFi-protocol
simulator (state machine + protocol analysis).

## 4. sls13n/qt-toradex-wince7 — Qt 5.1.0 WinCE7 build recipe

**What it is.** A build recipe for Qt 5.1.0 on Windows CE 7 for a **Toradex** board (not the IHU's
R-Car): VS2008 SP1 + WEC7 Platform Builder + Toradex CE7 SDK + Qt 5.1.0 source + Strawberry Perl,
everything under `C:\Qt`. No LICENSE file (**proven**).

**Facts (proven from README/scripts):** custom mkspec `wince70-toradex-armv4i-msvc2008`
(CE_SDK=Toradex_CE700, CE_ARCH=armv4i, /SUBSYSTEM:WINDOWSCE,7.00 /MACHINE:THUMB); configure flags
-opengl es2, -no-openssl, -no-dbus, -no-audio-backend; builds module-qbase, module-qtjsbackend,
module-qtdeclarative; `qtbase.patch` adds GLint64/GLuint64/GLsync typedefs under UNDER_CE; a
HelloConsole example testable on a WinCE7 QEMU build. Quirk: qmake.conf defines `_ARMV7_`/armv7
macros although CE_ARCH=armv4i.

**Cross-reference deltas:**
- `docs/ARCHITECTURE.md` (Public SDK bullet): a public concrete Qt-on-WinCE7 build recipe now
  exists — citation added 2026-12-23. **proven**.
- Qt version: this repo builds **5.1.0**; OpenIHU's own docs say the unit runs "Qt 5.1.0, MSVC 2008
  ABI" while factory manifests carry `QtVersionRequirement=511` — so "the IHU runs Qt 5.1.1" is
  **inferred** from the 511 requirement plus our sensus-sdk recipe notes; the exact unit Qt build is
  **open**. A 5.1.0-built Qt is version-adjacent, not version-identical, to a 5.1.1 unit.
- The recipe validates the WEC7+Qt build path but not R-Car integration (board difference).
  **proven** (difference) / **inferred** (impact).

**Credit.** [sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7) — Qt 5.1.0
build scripts and patches for Toradex WinCE 7.

## 5. aaayd/SPA-Theme-Tool — application-VBF theme recolouring

**What it is.** An unofficial hobbyist GUI+CLI tool to recolour/re-skin the UI images inside a
Volvo SPA head-unit application VBF. Author note: "Yes, this is almost entirely written by an LLM."
(**proven** — README). Thanks OpenIHU with explicit non-endorsement (**proven**).

**License.** `LICENSE.md` = PolyForm Noncommercial License 1.0.0; "Required Notice: Copyright
(c) 2026 aaayd" (**proven** — exact, appears twice); the README confirms commercial use is not
permitted. The NC terms clash with our MIT licensing (public repo `LICENSE`), so the tool is
**cited, not vendored**: no code or assets from it are carried in the tracked tree (clones stay
gitignored).

**Facts (proven against sources):** Python 3 + Tkinter + Pillow, optional zopfli (without it some
recoloured images cannot be packed to the original size and are refused); a one-time C# helper
compiled with the .NET Framework 4 `csc.exe`. GUI (Simple/Advanced modes) + CLI
list/extract/patch. Container model: opens the head-unit **application VBF**; its payload is a
**FAT32 disk image** containing `image.iarc` with UI images (buttons, backgrounds, home tiles) in
several skins; kernel and data VBFs not supported; cannot re-sign; does not flash. Skins: S0
Default, S1 ChromeRings, S2 Performance, S3 Minimalistic are the documented/shipped skins; the
regex also recognises S4/PS1 suffixes, but no S4/PS1 images ship and the labels "Bright"/"PoleStar"
do not appear in the source (correction of the earlier expectation). Colours: 51 presets = 16 hues
× (Dark/normal/Light) + White/Silver/Grey neutrals, plus a custom colour; **Themes/ ships 50
preset folders + Stock** — the plain "Red" folder is absent although plain Red is one of the 51 code
presets (correction). Patching: strict in-place — every replacement is packed to exactly the
original byte length and written over the old image so the FAT, directories, the archive index and
every other file stay byte-identical; block + file checksums are updated; the result is
re-unpacked and re-verified; the original is never modified; output `<name>_patched.vbf`. **No VBF
files are distributed** (find: zero).

**Cross-reference deltas:**
- Our VBF research holds that VBF payloads are image/offset writes with no file table (see
  `docs/updates/research-custom-app-vbf-file-export.md` and the Gracenote analysis). The tool's
  container model corroborates the **application-VBF → FAT32 image → image.iarc** structure from
  the opposite direction (theme tooling), and its same-length in-place constraint is independent
  evidence that app VBFs carry a fixed-layout image payload. **proven** (tool sources) /
  **inferred** (as evidence for the unit's own structure).
- `docs/PLAN.md` open item 6: PolyForm Noncommercial 1.0.0 confirmed with the exact copyright line.
  **proven**.

**Credit.** [aaayd/SPA-Theme-Tool](https://github.com/aaayd/SPA-Theme-Tool) — SPA head-unit VBF
theme recolouring tool (PolyForm Noncommercial 1.0.0).

## Sources

| Source | URL |
|---|---|
| OpenIHU | https://github.com/x119/OpenIHU |
| sensus-ihu | https://github.com/sls13n/sensus-ihu |
| vcm-simulator | https://github.com/sls13n/vcm-simulator |
| qt-toradex-wince7 | https://github.com/sls13n/qt-toradex-wince7 |
| SPA-Theme-Tool | https://github.com/aaayd/SPA-Theme-Tool |
