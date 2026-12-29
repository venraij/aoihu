# research-custom-app-vbf-file-export.md — Can we install a custom app (USB / custom VBF) with a file browser + export?

**Question:** can we install a **custom app** on the SPA Sensus IHU — via a USB stick, possibly
carried in a **custom VBF** — that has a **built-in file browser** and an **export button** copying
selected IHU files to the USB stick; and ideally **expose a file browser over the network** to the
owner's laptop so he can export specific files from there?

**Scope / target:** Volvo SPA-platform WinCE 7 / Qt 5.1.1 Sensus IHU
(NOT Android Automotive). Owner declines fuse pulls; wants no mechanical changes.

**Date:** 2026-12-17. Grades: **PROVEN** (fetched/measured/in-repo evidence), **INFERRED** (reasoned
from evidence), **OPEN** (claimed/needed, unresolved), **NEGATIVE** (searched, absent).

**Provenance:** background agent `deleg_49b8e203` was interrupted mid-run (25 API calls, sources
saved but no deliverable written). This document is harvested from its transcript + the 24 sources it
saved under `artifacts/research/custom-app-vbf-file-export/`, then **extended with direct local
evidence** from the vendored SDK (`vendor/sensus-sdk/`) and the lab docs. Baseline cited, not
re-derived: `docs/apps/sensus-app-sdk.md`, `docs/updates/ihu-usb-contract.md`,
`docs/updates/vbf-ihu-install.md`, `docs/updates/ihu-inplace-access.md`,
`research-no-mechanical-file-export.md`, `research-ihu-files-shared-online.md`.

## TL;DR — feasibility verdict

| Thread | Verdict | Grade |
|---|---|---|
| Build + package a custom Qt app (tooling exists) | **Feasible** — `sensus_sdk.py` new/pack/deploy/usb + real CE7-ARM example EXEs | PROVEN |
| App gets filesystem access (QDir/QFile, absolute paths) | **Likely feasible** — SDK apps use QDir/QFile/CreateFileW; `fileAccessability` defaults **true**; path resolver accepts absolute paths | INFERRED (strong) |
| App sees + writes the **USB stick** volume | **Open — the crux** — zero USB mentions in the SDK; WinCE mounts USB as a separate volume | OPEN |
| Install app via **USB stick** | **Open** — stick detection order includes "app" but install-from-stick unproven; an "installer app" option exists | OPEN |
| Install via **custom VBF** | **Open** — VBF proven for data/software reloads, not apps | OPEN |
| Sideload via telnet/SMB/FTP | **Proven on another unit, needs enablement on ours** (inbound TCP silent) | PROVEN-elsewhere / OPEN-here |
| **Network file browser** to laptop | **Open / blocked** — inbound TCP silent 1–65535; enablement unknown | OPEN |
| Precedent of a custom file-browser/export app | **Weak** — an app exports the unit's logs to USB (owner-reported; SDK-app vs diagnostic-tool unknown) — `docs/updates/research-ihu-log-export.md` §1 | CLAIM (owner-reported) |

**Bottom line:** the custom-app route is the **most promising** path — it is the only one that could
give a file browser + export without leaning on EEL/VIDA/engineering-mode, and the SDK tooling to
build and package the app already exists. It hinges on two car-session questions: **(1)** can the
running app see and write the USB-stick volume, and **(2)** how does the app get installed (USB
install path vs enabling sideload)? The network browser is separately blocked by the inbound-TCP
silence.

## 1. Custom app install (USB stick / custom VBF / sideload)

**App contract — PROVEN.** The shell is `QtArbiter.exe`; it discovers and launches apps from
`ManifestFile.ini` via `[AppMng] CreateProcess(%s %s)` (vendored SDK doc `Reconstructed_SDK_Documentation.md`
:112-114). Apps are numbered package dirs under `\HDD3\Qt\0x000000XX\`, each with `app\`
(exe+resources), `data\` (writable state), `ManifestFile.ini`, `languages\`, `qml\`, `SpaComponents\`
(Reconstructed_SDK_Documentation.md :7, :85). Discovered stock slots: `0x02, 0x05, 0x06, 0x11,
0x14, 0x17, 0x26, 0x30, 0x42`. `ManifestFile.ini` FormatVersion 4 fields: `PackageID`, `PartNumber`,
`QtVersionRequirement=511`, `ApplicationCategory`, `EnableMaximizedTile`, `ViewProcessName`,
`UseApplicationMemory`, `IconPath` (`docs/apps/sensus-app-sdk.md` §2.2; example
`examples/helloworld_app/app/ManifestFile.ini`, saved as `examples__helloworld_app__app__ManifestFile.ini`).

**App build + package tooling — PROVEN.** `tools/sensus_sdk.py` implements `new` (scaffold), `pack`
(assemble a `0xXXXXXXXX` tree + manifest), `deploy` (kill → transfer → MD5-verify → relaunch), `usb`
(write the package to a stick), `netcheck` (`docs/apps/sensus-app-sdk.md` §1, §5). The SDK ships real
**PE32 WinCE 7.00 ARMv4T** example EXEs that ran on hardware — `HelloWorld.exe` (56,320 B),
`TransparentHole.exe` (224,256 B) (baseline; saved `sls13n/HelloWorld.exe`,
`sls13n/TransparentHole.exe` under `artifacts/research/ihu-files-shared-online/`). Toolchain target:
CE700 ARMv7 MSVC (QtVictoriaIF.dll PDB `ObjectCE700_ARM (ARMv7)Release`, Reconstructed_SDK_Documentation.md
:49, :512). A second copy/fork exists (`frowhy/sensus-sdk`, 18 commits, same examples — saved
`github_frowhy_sensus_sdk.html`).

**Install via USB stick — OPEN.** `docs/updates/ihu-usb-contract.md` §1/§7 records the IHU-side USB
detection order as **map vs VBF vs app**, but the *app* branch is not proven end-to-end; the map and
VBF branches are. `sensus_sdk.py usb` writes the app package to the stick
(`README.txt` + `00000080/` with `app/`+`data/`, `docs/apps/sensus-app-sdk.md` §5.2), and an
**"installer app"** option (a small app already on the unit that performs the install) is noted as
`docs/PLAN.md` Phase 5 option c. Community interest exists — swedespeed thread *"Is it possible to
sideload apps to Sensus?"* (659156) — HTTP 409 to direct fetch; page-2 content later recovered via
search render and saved (`swedespeed_659156_p2_search_render.txt`) — see Addendum A2.
**Verdict: OPEN** — needs a car session to confirm whether a stick-borne app package is detected and
installed, or whether an installer-app/sideload route is required.
**2026-12-23 community update:** a DATA/CDDB VBF app package at the stick root is reported to
install via the unit's own software-download path — see the custom-VBF update below and
`docs/updates/research-community-opensource-repos.md` §6.

**Install via custom VBF — OPEN.** VBFs are proven for **data/software reloads**: Gracenote
(`31667039AA.vbf`) and Speech (`31494215AA.vbf`) updates are detected and installed from a stick
(`docs/updates/vbf-ihu-install.md`); `tools/vbf_make.py` builds/verifies VBFs (LZSS EI=10/EJ=4,
container per `vbf_inspect §5.5.5`), blob write targets keyed by `loc`/`ecu_address=0x1201`
(`ihu-usb-contract.md` §7.3). The official software path is TJ 31543.9.4 *"P5(SPA)/P6(CMA) Software
Download Guide"* (MC-10249344, saved via `dot.report`). **No evidence yet that the IHU installs *apps*
from a VBF** — the VBF consumer is artifact-blocked (OpenIHU HDD image). **Verdict: OPEN.**
**2026-12-23 community update:** `madboydwg/vbf-usb-pack` (MIT, created 2026-12-23) publishes a
stdlib CLI + browser packer that installs app files as an unsigned DATA/CDDB VBF
(`sw_part_number = 32218469`, `ecu_address = 0x1201`; the CDDB descriptor targets
`\HDD3\Qt\<PackageID>\app\`) via the unit's own software-download path — the installer checks
each file's CRC-32 and skips packages whose `sw_version` equals the installed one.
Author-verified on a limited set of units: **proven** (their sources) / **open for our unit**.
See `docs/updates/research-community-opensource-repos.md` §6.

**Sideload via telnet/SMB/FTP — PROVEN elsewhere, OPEN here.** sls13n deployed to a production SPA
unit over **telnet :23 + a network share mounted as `Z:\HDD3`** (`192.168.10.127`, plain file copy +
MD5; `artifacts/recovered/Invoke-CeAppDeploy.ps1`; `docs/RESEARCH.md` :141). Their share protocol is
undocumented (SMB? FileDB?). **On our unit inbound TCP is silent** across 1–65535 (PROVEN negative,
`docs/updates/ihu-inplace-access.md` #15/#21), so :23/:139/:21 do not answer today — an enablement
step we do not have is required. **Verdict: PROVEN-elsewhere / OPEN-here.**

## 2. App filesystem + USB access — the crux for the file browser / export

**SDK apps use the Qt filesystem API — PROVEN.** `vendor/sensus-sdk/sdk/spa/src/` uses `QDir`,
`QFileInfo`, `QFile` and native `CreateFileW`:
- `ShellQmlObjects.cpp` — `QDir`/`QFileInfo` throughout (:7-8, :629-643, :846-879).
- `DeviceLog.cpp` — `CreateFileW(path, …)` (:48) + `QDir::fromNativeSeparators` (:24), `QFile::exists` (:255).
- `SensusSpaAppMain.cpp` — `QDir::setCurrent(appDir)`, `QDir::currentPath()`, `QFile::exists(qml/main.qml)` (:35-67).

**`fileAccessability` defaults to TRUE — PROVEN.** `ShellQmlObjects.cpp:777` constructs
`FrameworkObject` with `m_fileAccessability(true)`; getter/setter at :790/:812-818. The framework
exposes a `fileAccessability` Q_PROPERTY plus path properties `qmlPath`, `appDataPath`, `appPath`,
`componentsPath`, `dataPath`, `cachePath` (`ShellQmlObjects.h` :305-339).

**The path resolver accepts ABSOLUTE paths — PROVEN.** In `ShellQmlObjects.cpp` the settings-store
path resolution (:638-643) and `getQmlFilePath` (:876-879) both branch on `QDir::isAbsolutePath(...)`
and `mkpath` the absolute target — i.e. the SDK's own file handling is **not confined to the package
dir**; it will read/write absolute paths. Combined with `fileAccessability=true` and QDir/QFile, an
app reading arbitrary `\HDD3\...` system paths is **INFERRED feasible** (strong), though no stock app
is evidenced walking the whole tree.

**Writable app state + a JS storage service — PROVEN.** Each package has a sibling writable `data\`
dir (Reconstructed_SDK_Documentation.md :7, :238-247; WikiLocations `data\` holds `features.xml`,
`systemtest.xml`, `cache`; `app\data7` has sharded hex subdirs `0`-`f` :236). `SpaComponents` ships
JS services incl. **`Storage.js`** (plus `SpaPlatform.js`, `Network.js`, `Navigation.js`)
(Reconstructed_SDK_Documentation.md :189) — the app-facing storage API a file browser would build on.

**USB-stick visibility from a running app — OPEN (the crux).** A `grep -ri usb` across
`vendor/sensus-sdk/` returns **nothing** (agent transcript :25-26); the SDK docs and sources never
mention the USB stick. WinCE mounts USB mass storage as a separate volume (Toradex "USB Function
Driver (WinCE)" lead, saved via search), typically reachable as a `\USBHD`/`\Hard Disk`/drive-letter
path — but whether a Sensus app's `QDir` can enumerate and **write** to it is unproven. **Verdict:
OPEN** — this is the single most important car-session question; it decides whether an
"export-to-USB" button is implementable at all.

## 3. Network file browser to the laptop

**Inbound TCP silent on our unit — PROVEN (negative).** Full 1–65535 sweep: no RST, no reply, no
ICMP port-unreachable; the filter is protocol-agnostic (`docs/updates/ihu-inplace-access.md` #21;
`tools/sensus_sdk.py netcheck --full-scan 65535`). So SMB :139, FTP :21, telnet :23, HTTP :80 all
silent today.

**Enablement — OPEN.** sls13n's unit *did* answer telnet + SMB (`192.168.10.127`), so the services
exist on at least some SPA units — but the enablement path (engineering mode? a config bit? VIDA?
the update package?) is unknown for our vintage (`ihu-inplace-access.md` #6/#8/#79-80). Engineering
mode is proven on **P3-era** Sensus Connect (d5t5.com VDASH article, saved via search); SPA-vintage
activation is what OpenIHU claims to document (`research-openihu-engmode.md`). Cross-link: the
recovered enablement leads are cataloged in **Addendum A6** below — OpenIHU eng-mode activation doc,
VIDA IHU engineering mode, the 2016 Sensus "service hidden menu", and Sensus-platform eng-mode
commands are the candidate answers to this same inbound-TCP question (§3).

**App-run HTTP server — OPEN.** If our custom app ran a tiny HTTP/SMB server on the IHU, the laptop
could only reach it if inbound TCP is enabled — which is the same open enablement question. Until then
a network browser would have to ride an outbound-opened channel, or export happens app-side to USB.

**Verdict: OPEN / blocked** pending the enablement step.

## 4. Precedents

| Who | What | File browser / export? | Source |
|---|---|---|---|
| Commercial product (ihudeployment.com) | Full-screen CarPlay for SPA, partner-installed | No — projection app, not a file tool | saved `ihudeployment_home.html/.txt` |
| Power6 / OrBit (spaycetech) | SPA HDD extraction "most system files, compiled Windows EXEs and DLLs, Qt GUI"; OrBit flashes ECUs | Offer via contact/PM, no attachment | saved `spaycetech_tid96_sensus_icup.html`, `github_frowhy_sensus_sdk.html` |
| sls13n / frowhy | Sensus App SDK + example EXEs (HelloWorld/TransparentHole/FullScreen/minimal) | No — SDK examples, not a file browser | saved `api_sls13n_sensus_sdk_tree.json`, `github_sls13n_sensus_sdk.html` |
| swedespeed 659156 | "Is it possible to sideload apps to Sensus?" | Community question; p2 recovered via search render — no successful USB sideload reported in recovered text (Addendum A2) | saved `swedespeed_659156_p2_search_render.txt` |

**No custom Sensus SPA app with a file browser / export found — NEGATIVE.** The closest reusable
precedent is Power6's HDD-extraction offer (system files + EXEs/DLLs), which is the *source* material
rather than a browser app.

## 5. Recommended path

1. **Build the app now (no car needed).** DONE — scaffolded at `apps/FileExport_app` (slot
   `0x00000080`, `QtVersionRequirement=511`): a QDir-based file browser (`FileBrowserModel`), USB
   detection + export (`UsbExporter`), and an HTTP file server (`HttpServer`), all logged to
   `\Temp\FileExport.log` so the log answers the crux questions on-car. The EXE build needs the
   Windows toolchain (VS2008 + Qt 5.1.1 CE7-ARM); package via `sensus_sdk.py pack` / `usb`.
2. **Resolve the two car-session crux questions** in one visit:
   - **(a)** Does a running app see and **write the USB-stick volume** (the export crux)? If yes, the
     export-to-USB button works and we may not even need the network path.
   - **(b)** How does the app get installed — stick-borne package detected by the shell, an
     installer-app, or enabling telnet/SMB sideload? (Also captures whether an enablement step wakes
     inbound TCP, which would unlock the network browser.)
3. **Network browser as a stretch**, gated on the same enablement finding: prefer SMB/FTP if they can
   be enabled (laptop browses `Z:\HDD3` directly), else an app-run server.
4. **Fallback:** if app USB-write fails, the EEL-stick / VIDA "IHU Export Log Files" paths
   (`research-no-mechanical-file-export.md`) remain the documented fuse-free file-out.

**Open items to close on the car:** app USB volume visibility/write; app install path (stick vs
installer vs sideload); inbound-TCP enablement step. These are exactly the hand-offs already framed in
`docs/updates/ihu-file-export-design.md` §6.

## Source index

Saved under `artifacts/research/custom-app-vbf-file-export/` (24 files, 1.1 MB):
`github_sls13n_sensus_sdk.html`, `github_frowhy_sensus_sdk.html`, `github_sls13n_org.html`,
`api_sls13n_sensus_sdk_tree.json`, `api_sls13n_sensus_sdk_repo.json`, `api_sls13n_repos.json`,
`api_sls13n_commits.json`, `api_frowhy_commits.json`, `spaycetech_tid96_sensus_icup.html/.txt`,
`spaycetech_tid519_ihu.html`, `ihudeployment_home.html/.txt`, `openihu_home.html`,
`volvo_forum_nl_gekraakt.html`, `sdk__spa__src__ShellQmlObjects.h`,
`include__reconstructed__qivisystemui.h`, `examples__helloworld_app__app__{ManifestFile.ini,qml/main.qml}`,
`examples__{minimal,fullscreen,transparent_hole}_app__README.md`,
`examples__minimal_app__app__ManifestFile.ini`.

In-repo evidence: `vendor/sensus-sdk/sdk/spa/src/{ShellQmlObjects.cpp,ShellQmlObjects.h,DeviceLog.cpp,SensusSpaAppMain.cpp}`,
`vendor/sensus-sdk/docs/{Reconstructed_SDK_Documentation.md,Framework_Settings_Parity_Report.md}`,
`docs/apps/sensus-app-sdk.md`, `docs/updates/{ihu-usb-contract.md,vbf-ihu-install.md,ihu-inplace-access.md}`,
`tools/{sensus_sdk.py,vbf_make.py,vbf_inspect.py}`, `artifacts/recovered/Invoke-CeAppDeploy.ps1`.

---

## Addendum A — 2026-12-17 resumed pass: verification, new evidence, verdict updates

This addendum was appended by the resumed research pass (sources dir now holds **53 files, ~3.9 MB**).
It does not restate §1–§5; it records (A1) verification/corrections of the draft, (A2–A7) new evidence
per thread, (A8) updated verdicts, and (A9) the new-source index.

### A1. Verification of the draft's claims

- **All SDK/source claims re-verified against `vendor/sensus-sdk/` this pass — CORRECT.**
  `ShellQmlObjects.cpp`: `FrameworkObject` constructed with `m_fileAccessability(true)`; the settings-path
  resolver branches on `QDir::isAbsolutePath` + `mkpath`; `getQmlFilePath` accepts `file:` URLs and absolute
  paths. `SensusSpaAppMain.cpp`: `QDir::setCurrent(appDir)` + `QFile::exists(qml/main.qml)`.
  `DeviceLog.cpp`: `CreateFileW(path, GENERIC_WRITE, …)`. `Reconstructed_SDK_Documentation.md` :105–120:
  QtArbiter manifest strings/addresses; :185–195 QML context properties. Line numbers in §2 are approximate
  (±few lines) but the quoted code exists.
- **Stock slots list verified** against `Reconstructed_SDK_Documentation.md` :85 — `0x02, 0x05, 0x06, 0x11,
  0x14, 0x17, 0x26, 0x30, 0x42`. CORRECT.
- **Correction (source status):** §2's "Toradex 'USB Function Driver (WinCE)' lead, saved via search" —
  the page is now actually saved in full (`toradex_usb_function_driver_wince.html`, 155 KB). Note it covers
  USB *function*/device mode on CE, not host mount semantics; the host-side evidence added in A5 is the
  Microsoft Storage-Manager registry doc instead.
- **Correction (§4 Power6 row):** the phrase "most system files, compiled Windows EXEs and DLLs, Qt GUI"
  was **not verifiable** in the saved `spaycetech_tid96_sensus_icup.html/.txt`. The saved post says exactly:
  "I have extracted the HDD of a Sensus, and a good portion of the system files as well. It's just beyond me
  and I don't have time to try to take it further. But I can give you what I got. With OrBit I have the
  distribution/installation method already in place for any hack that can be achieved on the Sensus system,
  or I can take that part on no problem if an interesting solution arises." Treat the draft's elaboration as
  paraphrase from an unsaved secondary source; the saved quote above is the evidence.
- **Power6 "RISC processor" claim (swedespeed 659156 #27, Oct 2022):** "It appears to be a RISC processor,
  from someone who took a spare apart… the iCUP(Android) IHU switched to ARM." Contradicted by our binary
  evidence (PE32 machine `0x01C2` = ARM; CE7 NK.EXE process dump). Grade: CLAIM, overridden by PROVEN
  binary evidence. Do not repeat it as fact.

### A2. swedespeed 659156 "Is it possible to sideload apps to Sensus?" — partial recovery

Page 2 recovered via search-engine render (saved `swedespeed_659156_p2_search_render.txt`); page 1 still
blocked (HTTP 409 / bot challenge; browser daemon also failed; Wayback has no snapshot). Recovered content:
- Original question (quattro4awd): asks *whether* anyone got "the app to install from a USB drive: 1) how did
  you go about it? 2) how well did they work?" — the phrasing presupposes USB installs happened for **some**
  people, but no procedure is in the recovered text. Grade: CLAIM (weak).
- Power6 #21 (Oct 2022): Sensus app dev guidance "was shut down long ago. It's gotta be reverse engineered";
  "It's an embedded Windows OS, using Qt for GUI"; the public APIs are for the Volvo Cloud (connected-car
  data), not deep system access. Grade: CLAIM (community).
- szabi7/arnoud (Jan 2024): no new Sensus apps since 2020; Volvo not certifying third-party apps. Grade: CLAIM.
- **Net:** no successful USB-sideload procedure recovered; thread remains a lead. Grade: OPEN.

### A3. Thread 1 — USB app install: new evidence

- **TJ 30592 "In-car apps via Remote Update Service" (saved PDF+txt, 2016, type 256).** Volvo-documented app
  delivery path = Sensus cloud → VCM → IHU ("Loading of in-car apps… apps are delivered through the Sensus
  cloud"); remedies list IHU Reload SP 31444445 / VCM Reload SP 31427694. **PROVEN (primary):** the 2016-vintage
  documented app-install channel is OTA/cloud, not USB.
- **TJ 31543.4.3 "P5(SPA)/P6(CMA) Software Download Guide" (saved PDF+txt via NHTSA, MC-10167895).** Flowchart
  ends "Install and/or Update Apps in the Download Center" — i.e. even the dealer software flow routes apps
  through the Download Center (OTA), not a stick. **PROVEN (primary).**
- **Community install matrix (SPA-era):** volvoforums 307817 (saved render): "'Car' software updates cannot be
  downloaded to a USB stick and installed… Sensus application updates can be downloaded directly [when] the
  car is connected to the Internet. Satnav map updates CAN be downloaded to a USB stick." motor-talk t7307155
  (saved full page + key-quotes file): USB stick installs "UPDATES to System, Sprache und Karten" (system/voice/
  maps); "Weitere Apps, die NICHT VOM HERSTELLER angeboten werden, lassen sich nicht im System installieren"
  (non-Volvo-offered apps cannot be installed by the owner). Grade: CLAIM (community, consistent across two
  independent forums).
- **OpenIHU kit (openihu.com, re-fetched 2026-12-17; saved quotes file):** ships "SBL, so we could load
  software and make changes", "Complete VBF reload files for the IHU and OS", "An image of the internal
  drive: mapping, applications and more", "The executables, including Android Auto and CarPlay", and
  "Documentation, including how to activate engineering mode". **PROVEN (page):** the kit exists and claims
  software-load capability; the Discord gate keeps the procedure unrecovered. Grade: OPEN (content).
- **Commercial product (ihudeployment.com, saved):** "Installed by installation partners"; "Self-install: Planned" on the
  roadmap — i.e. even the commercial SPA app is **not yet** owner-USB-installable as of 2026-12. volvo-forum.nl
  102258 (saved): community expects USB-stick install for the commercial product/OpenIHU in future ("Het lijkt erop dat het
  via USB-stick geinstalleerd kan gaan worden"; "Je kunt het als het goed is straks op een USB zetten en dan
  gewoon installeren via de USB poort"). Grade: CLAIM (expectation, not procedure).
- **No Volvo TJ documenting USB app install on SPA found — NEGATIVE.** No `SENSUS_APP` folder convention
  appears in any fetched source; it remains our own lab convention (`tools/sensus_sdk.py usb`).
- **Verdict: OPEN, unchanged in substance but sharpened** — Volvo-supported app install on SPA is
  **OTA/Download-Center only** (TJ 30592 + TJ 31543.4.3 + two community sources). USB app install has no
  documented path; our options remain (i) stick-borne package detection test (the "app" branch in
  `ihu-usb-contract.md` §1/§7), (ii) installer-app, (iii) telnet/SMB sideload after enablement.

### A4. Thread 2 — custom VBF carrying app files: new evidence

- **VBF semantics (local RE baseline, `docs/updates/vbf-0x10-codec.md`, `vbf-ihu-install.md`):** VBF payloads
  are written at `loc` offsets into the target image region — Gracenote = 5 SQLite DBs as a contiguous chain
  across ~3.3 GB of offsets; Speech = one 1.998 GB MSDOS FAT **volume image** at offset 0. The SPA VBF header
  carries `sw_part_number`, `sw_version`, `ecu_address=0x1201`, `file_checksum`, `data_format_identifier` —
  **no file table, no paths**. **INFERRED (strong):** a VBF is an image/offset-level write, not a file-copy
  mechanism; a "custom VBF carrying our app files" would have to reproduce the target volume geometry of the
  region it writes, and whether the IHU-side consumer interprets any blob as file-level content into
  `\HDD3\Qt` is **unproven** (consumer artifact-blocked).
- **OrBit distribution method (saved tid96):** Power6: "With OrBit I have the distribution/installation method
  already in place for any hack that can be achieved on the Sensus system" (2023-06-15). OrBit v1.2.0 release
  notes (saved tid1137): "Software flashes can be loaded from a Package File provided by us". Power6 tid519
  (saved, 2024-07-14): IHU flashing "most complex and secured… not supported in OrBit today", "adding IHU
  flashing for some software to the next version". **PROVEN (quotes):** OrBit has a Sensus install/distribution
  mechanism and was working toward IHU flashing; its mechanism is undocumented publicly. Grade: OPEN —
  contacting Power6 about the distribution method is the highest-value external lever for both app install
  and VBF questions.
- **spaycetech 1323 (2026-10-27, saved render):** "Does anyone have the ISO of the Sensus operating system, or
  the file format?" — unanswered in recovered text. Grade: NEGATIVE (no public Sensus OS image/format as of
  late 2026). kbauer (same thread, saved render): "Does reading and writing the Win CE system require physical
  access to the IHU or can Orbit access that?" — unanswered. Grade: OPEN.
- **Verdict: OPEN → INFERRED-leaning-NEGATIVE for file-level app carriage via VBF** (image-offset writes, no
  path field); a custom VBF remains viable for OS/data/software reloads (PROVEN baseline), and OrBit's
  distribution method may provide an app-install channel independent of VBFs.

### A5. Thread 3 — app filesystem + USB access: new supporting evidence

- **CE7 storage mount semantics (Microsoft Learn "Storage Manager Registry Settings", ms892393, saved via
  search render `wince7_usb_storage_docs_search_render.txt`):** CE7 mount paths come from per-profile
  `HKLM\System\StorageManager\Profiles` keys — `Folder` = "the base name to use when a volume is mounted
  on this store", plus `AutoMount`/`DefaultFileSystem`. **INFERRED (strong):** once the Storage Manager mounts
  the inserted stick, a running CE7 app reaches it through ordinary file APIs (QDir/QFile/CreateFileW) under
  that profile's folder name (e.g. `\USBHD`-style); the exact folder on the IHU is unobserved — enumerate on
  the car via the registry + volume APIs. Grade: path OPEN, feasibility INFERRED.
- **Qt 5.1 FileDialog (doc.qt.io, saved render `qt51_filedialog_docs_search_render.txt`):** `QtQuick.Dialogs`
  `FileDialog` is "Since: Qt 5.1" and falls back to a pure-QML `DefaultFileDialog.qml` "when certain embedded
  systems do not support multiple top-level windows" — relevant for a single-window Sensus app. However the
  IHU's deployed global qml list (`SPA_QML_Frontend_Guide.md` :75–78) does **not** include QtQuick.Dialogs, so
  whether the module ships on the IHU is unverified. **INFERRED:** a C++ `QDir` + `QAbstractListModel`
  browser widget sidesteps the question entirely (the SDK already registers native types — `SpaCoreControls`).
- **Pre-SPA file-level HDD precedents (saved renders):** volvo4life 88103 — Sensus RTI (2010–2014) HDD:
  ATA-security password (`hdparm --security-unlock`, 32 chars), SLOT0 28 GB FAT32 holding `MAPDATA0/1` +
  `LOADING.KWI` firmware, drive swap to 500 GB SATA verified, 2015 drive image shared. volvo4life 84710 —
  screen software extracted from the HDD as an uncompressed image, then split into ~175 named blocks
  (`…PROG_NAVI_MAIN…`, `…MstrApp…`, `…MIUT…`); boot-time self-check of that file incl. possible USB-stick
  check. Grade: PROVEN (pre-SPA era) that Sensus internal drives hold a file-level OS/app store; not directly
  applicable to SPA `\HDD3\Qt`, but consistent with it.
- **Verdict: unchanged** — app FS access INFERRED (strong) (draft §2 stands); USB visibility/write from a
  running app remains **the crux OPEN**; the CE7 storage docs strengthen the "app can reach the mounted stick"
  inference but the IHU mount path must be measured on the car.

### A6. Thread 4 — network file browser / enablement: new evidence

- **OpenIHU (saved quotes file):** kit includes "Documentation, including **how to activate engineering
  mode**" — **PROVEN (page)** that an engineering-mode activation procedure exists in the kit; content
  Discord-gated, so the SPA activation steps are **not recovered**. Grade: OPEN (content).
- **VIDA engineering mode (Reddit r/CarHacking uu00hd, saved render `reddit_uu00hd_search_render.txt`):**
  "I did notice in my most recent foray in VIDA there is an engineering mode for the IHU. I'm going to trigger
  that with my next subscription…" — **CLAIM**: VIDA exposes an IHU engineering mode on SPA; what it enables
  (services? file access?) unstated. Direct Reddit fetch blocked (login wall + network-security block; both
  old.reddit HTML and .json API returned challenge pages). Grade: OPEN.
- **digital-kaos 725279 "VOLVO s60 2016 SENSUS SERVICE HIDDEN MENU" (saved login-wall note):** vBulletin
  login wall (403 direct, "not authorized" in headless browser); title itself indicates a **service hidden
  menu** exists on 2016 Sensus. Grade: OPEN (lead only; P3-era).
- **Sensus-platform engineering-mode commands (spaycetech x119, saved render):** "There are the appropriate
  commands for engineering mode for the Sensus platformed vehicles but alas can't seem to get it to work!" —
  **CLAIM**: commands exist for Sensus-platform vehicles; activation unconfirmed. Grade: OPEN.
- **OrBit's channel is OBD DoIP, not IHU WiFi (saved tid160/tid1137 + FAQ):** OrBit talks to the car over the
  OBD/DoIP link (VOE adapter, TCP/UDP 13400). **INFERRED:** OrBit's existence does **not** imply the IHU's
  inbound TCP stack is reachable from a laptop — the inbound-TCP block (draft §3, PROVEN negative) is a
  separate question that engineering mode / VIDA must answer.
- **Verdict: unchanged** — OPEN/blocked pending enablement. New levers to test on the car/VIDA: (i) OpenIHU
  engineering-mode activation doc, (ii) VIDA IHU engineering mode, (iii) the 2016 Sensus "service hidden
  menu" (digital-kaos). None recovered yet.

### A7. Thread 5 — precedents: updates

- **Power6 offer (saved tid96, exact quote in A1):** HDD of a Sensus extracted + "a good portion of the
  system files"; offer to hand over "what I got"; OrBit distribution/installation method in place. Grade:
  PROVEN (quote) that the material exists; contact required. This remains the closest precedent for our
  file-export goal (source material, not a browser app).
- **drive2.ru 699004347949778030 (saved render `drive2_699004347949778030_search_render.txt`; direct fetch
  still 403/DDOS-GUARD, Wayback none):** IHU internal drives up to 2018 = HDDs (Seagate/Hitachi/WD, 5400 rpm)
  with ATA passwords (some public); Firebolt gen 6 (2018) blocked read/write for external programmers after
  NVRAM read; OpenIHU's Andrew decrypted a Toshiba drive with help from a German data-recovery utility;
  "the image of the internal hard disk can be mounted in a Windows environment… some even pull applications
  out of it, e.g. VolvoID"; **from 2019, IHUs in V60/V90/XC90 may carry SSDs (Kioxia/Toshiba)** — our car
  is in that window, so an SSD-class drive is likely (matters for any physical-access plan). Author's
  "QNX" OS belief contradicted by our CE7 evidence. Grade: CLAIM (community).
- **IHU crack status (spaycetech BeachBoy 2025-11-28, saved render):** "cracking the IHU would be awesome, but
  not done yet and likely will never be done on sensus". Grade: CLAIM/NEGATIVE — no public full IHU crack.
- **Custom file-browser/export app: still NONE found — NEGATIVE** (searches: Sensus file manager/file browser
  app, HDD3 Qt apps, GitHub, forums). The recommended path (draft §5) stands, with the A3/A4 sharpening.

### A8. Updated verdict table (supersedes the TL;DR rows where changed)

| Thread | Verdict after addendum | Grade |
|---|---|---|
| Build/package custom Qt app (tooling) | Feasible — unchanged | PROVEN |
| App filesystem access (QDir/QFile, absolute paths) | Likely feasible — unchanged; CE7 Storage-Manager docs reinforce | INFERRED (strong) |
| App sees + writes USB stick volume | Crux OPEN — unchanged; mount path must be measured on car | OPEN |
| Install app via USB stick | OPEN — **sharpened**: Volvo-supported app install = OTA Download Center only (TJ 30592, TJ 31543.4.3, community matrix); USB app install undocumented; no SENSUS_APP convention outside our lab | OPEN (+ NEGATIVE on documented USB path) |
| Install via custom VBF | OPEN → **INFERRED-leaning-NEGATIVE** for file-level app carriage (image/offset writes, no path field); OrBit distribution method = best external lever | OPEN |
| Sideload telnet/SMB/FTP | PROVEN-elsewhere / OPEN-here — unchanged | unchanged |
| Network file browser | OPEN/blocked — unchanged; new enablement levers: OpenIHU eng-mode doc (exists, gated), VIDA IHU engineering mode (CLAIM), 2016 Sensus service hidden menu (login-walled) | OPEN |
| Precedent file-browser/export app | None — NEGATIVE unchanged; Power6 offer + drive2 HDD details are the closest material | NEGATIVE |

**Recommended path (adjusted):** keep draft §5, and add: (1) when contacting Power6/OrBit, ask specifically
about the "distribution/installation method" for Sensus system changes (tid96 quote) and whether it can
deliver an app package or write `\HDD3\Qt` slots; (2) when a VIDA session is available, probe the IHU
engineering mode (Reddit CLAIM) and check whether it exposes services/file access; (3) treat the OpenIHU
Discord kit as the source for the engineering-mode activation doc and the internal-drive image; (4) expect
SSD-class storage in our IHU (drive2 CLAIM) — relevant only if physical access is ever revisited.

### A9. New-source index (this pass; dir now 53 files, ~3.9 MB)

Primary/Volvo: `tj30592_incar_apps_remote_update.pdf/.txt` (NHTSA MC-10205664-9999),
`tj31543_4_3_spa_sw_guide.pdf/.txt` (NHTSA MC-10167895-9999).

Tracked copies of these TJs — plus a wider set of Volvo TJs/TSBs cataloged in `tjs/README.md` — now
live in the git-tracked `tjs/` folder (commit 1c83283), pulled from NHTSA `static.nhtsa.gov/odi/tsbs/…`.
Scope pass (2026-12-17): `tjs/` is pruned to Sensus-on-SPA only (19 files).
The new Sensus-relevant additions include TJ 36507.2.0 (factory-reset / VIDA IHU-TCAM reset), TJ 36626.1.0
(connectivity certificates), TJ 37052.1.1 (SPA/CMA Sensus reload after CSD replacement), and TJ 36745.1.1
(Sensus nav map via USB).
SDK/platform: `qt51_filedialog_docs_search_render.txt`, `wince7_usb_storage_docs_search_render.txt`,
`toradex_usb_function_driver_wince.html` (full page), `motortalk_apps_bedienfeld.html` +
`motortalk_t7307155_key_quotes.txt`, `volvoforums_307817_search_render.txt`,
`openihu_home_key_quotes_2026-12-17.txt`.
Forums/community: `swedespeed_659156_p2_search_render.txt`, `reddit_uu00hd_old.html` (challenge page),
`reddit_uu00hd_search_render.txt`, `reddit_uu00hd_extract.txt` (empty — blocked),
`drive2_699004347949778030_search_render.txt`, `digital_kaos_725279_loginwall.txt`,
`volvo4life_88103_rti_hdd_search_render.txt`, `volvo4life_84710_hackeando_search_render.txt`,
`spaycetech_1323_sensus_os_format_search_render.txt`,
`spaycetech_kbauer_orbit_winCE_access_search_render.txt`,
`spaycetech_beachboy_ihu_crack_search_render.txt`,
`spaycetech_x119_engmode_commands_search_render.txt`,
`spaycetech_tid160_orbit_flash.html`, `spaycetech_tid1137_orbit_v120.html`, `orbit_faq.html`,
`svdns_import_volvo.html`.
Still-blocked (unchanged): swedespeed 659156 p1 (409/challenge, no Wayback), drive2 direct (403/DDOS-GUARD,
no Wayback), digital-kaos body (vBulletin login wall), doc.qt.io direct (403 to urllib — content via render),
volvoforums direct (302 loop — content via render), GitHub code search API (401 unauthenticated).

### A10. FileExport runtime boundaries (2026-12-29)

The inbound permit rule is:
`CeFirewallManager.exe add in tcp port 8080 name FileExportHttp`.

Sources: [README.md](https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/README.md) and
[src/main.c](https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/src/main.c); project source:
https://github.com/sls13n/sensus-ihu/tree/main/ce-firewall-manager.
The `in` rule uses `FWPM_LAYER_ALE_AUTH_RECV_ACCEPT_V4`, TCP protocol 6 and the
local-port condition; `add` runs in a WFP transaction, while `list` is not
transactional (the README and `src/main.c` citations above).

## Addendum B — newly-pulled TJs (`tjs/`, commit 1c83283): durable facts

The `tjs/` folder tracks public Volvo TJs/TSBs (NHTSA-sourced); a scope pass
(2026-12-17) pruned it to Sensus-on-SPA only (19 files — Volvo Trucks, Android/iCUP and
P2/P3 "Sensus Connect" TJs dropped; the dropped ones stay recoverable from git history,
and the findings below stand regardless). Durable facts extracted from the type-225
(SPA) ones, graded. None unlocks the inbound-TCP or USB-app-install cruxes; they
corroborate that Volvo's IHU reload/recovery runs through VIDA + Total Upgrade (OTA),
and add the certificate-count and map rules.

- **TJ 36626.1.0 "Connectivity Certificates" (2023-05-17; type 225, MY2019+).** Sensus
  validates **3 connectivity certificates** (Android = 5). VIDA path: Diagnostic Overview →
  Advanced → Remote Services → Connectivity cloud → "Cloud certificate summary"; **no
  diagnostic connection needed**. Ordering an SP (IHU Reload / TCAM Reload / VCM Reload /
  Change Market Certificate) immediately revokes the old certs; if the download fails,
  connectivity is lost until a verified cert SWDL. **PROVEN (primary).** These are
  mobile-data/VoC certificates, not the IHU's inbound services — so this does NOT bear on
  the inbound-TCP block (§3).
- **TJ 36745.1.1 "Sensus Navigation Map installation via USB" (2023-10-25; type 225,
  MY2019-2022).** **Install a base-map first** (complete European/North American/China etc.);
  an increment map **will not install** on an IHU with no map. Maps download from the Volvo
  Cars support site. **PROVEN (primary).** Confirms the Sensus + USB map mechanism
  (base-map-first) — relevant to the USB install/export path.
- **TJ 36507.2.0 "Factory Reset IHU and VIDA IHU/TCAM Reset" (2023-02-08; type 225, but
  MY2023+).** Check the SW version first (TJ 36482); if SW < v2.5, run a **Total Upgrade
  (TJ 31543)** before the reset. **PROVEN (primary).** The MY2023+ range implies our car
  is likely outside it — **INFERRED** — so treat the reset method as informative.
- **Adjacent (not type 225; P2/P3-era).** TJ 37052.1.1 (SPA/CMA Sensus reload/install failure
  after CSD replacement; types 234-256/536; info-only, "Support Needed" vehicle report — kept
  in `tjs/` as SPA/CMA) and TJ 35037.1.2 (IHU reboot loop after SW download; type 256; recovery
  = SP 31682877 → Total Upgrade → lock doors 5 min; VST 36002-3/36004-2 — dropped from `tjs/`
  in the SPA scope pass). **PROVEN (primary)** content, pre-SPA; **INFERRED:** reinforces that
  Volvo reload/recovery runs via VIDA + Total Upgrade.

**Net: cruxes unchanged (OPEN).** These TJs add no USB app-install path and no inbound-TCP
enablement step; they corroborate the OTA/Download-Center install picture (Addendum A3) and
add the Sensus 3-certificate count + the base-map-first map rule.

**CarPlay batch (same session).** A CarPlay-focused search added four more TJs; after the
SPA scope pass three are tracked in `tjs/` (README §E) — TJ 34820.1.2 dropped as P3-era.
All **PROVEN (primary)**:
- **TJ 37070.2.0** (MC-11009815-0001, 2024-10-09; **type 225 — our platform**): CarPlay
  fails to start with USB-C iPhones on Sensus USB-A/HUB ports; fix = a USB-C cable with a
  built-in **56 kΩ resistor** so the phone recognizes the USB-A port. A real-world CarPlay
  failure mode — not an install-path fact.
- **P10263** (MC-11006577-0001, 2024-07-08; MY2016-2021 XC90): CarPlay functionality fix =
  **download a Total Software Upgrade**. Reinforces that CarPlay fixes ride the same
  VIDA/OTA Total-Upgrade channel (Addendum A3).
- **TJ 30991** (MC-10205669-9999, 2016-03-10; type 224): CarPlay is installed **with** the
  software package; "CarPlay is not visible until the vehicle has been off for 3 minutes
  and restarted." CarPlay launch behaviour.
- **TJ 34820.1.2** (MC-10161785-9999, 2019-05-23): May-2019 software update with CarPlay
  start-up + notification improvements (refs TJ 31543).

**Net:** CarPlay fixes ship through the same VIDA/OTA Total-Upgrade path as everything
else; none unlocks the inbound-TCP or USB-app-install cruxes (still OPEN).

## Addendum C — community install workaround via the Gracenote channel (secondhand, 2026-12-19)

Owner relayed what "other people" achieved — a Gracenote-injection installer route; the source
is unnamed (likely OpenIHU or a commercial install partner; to pin down). Five claims, graded
against the repo baseline:

1. **Delivery — the package installer is injected through the Gracenote update.** Baseline:
   Gracenote ships as a 2.61 GiB VBF (`31667039AA.vbf`) through the Sensus Update channel
   (PROVEN, sensus-update-tool-analysis §5.5); the blob chain `[loc u32 BE][size u32 BE][data]
   [crc16 u16]` + header `file_checksum` (CRC-32 over the blob region) is fully decoded, so an
   appended/injected blob is mechanically easy to forge. Where the injected payload physically
   lands (which offset region/file) is unobserved. Grade: CLAIM (procedure); INFERRED
   (plausible — consistent with the decoded container).
   **Refines A4:** instead of a custom VBF carrying app files directly (INFERRED-leaning-
   NEGATIVE — no file table), the community carries the *installer* in the Gracenote product
   and lets the installer do the file-level work — sidesteps the VBF no-paths objection.
2. **Install target — "as a media app"; no WiFi certification for third parties, no USB
   install.** Consistent with the baseline: SPA app install = OTA/Download-Center only (TJ
   30592, TJ 31543.4.3, A3); "Volvo not certifying third-party apps" (szabi7/arnoud, A2);
   USB = system/voice/map only (motor-talk, A3). Spotify is a certified stock app (`0x30`,
   PROVEN inventory) — the certification Spotify has is exactly what third parties lack.
   The "media app" install category is a new detail not in our docs. Grade: CLAIM (new);
   the rest CONSISTENT.
3. **Main partition untouched — installed apps get no privilege to the main partition on the
   main flash.** Consistent with the PROVEN app-packaging model: apps live as `0x000000XX`
   slots under `\HDD3\Qt\` with writable `data\` (sensus-app-sdk §1); no RE evidence of app
   installs touching the OS/system area. Grade: INFERRED (consistent) — no conflict with any
   finding.
4. **Future — OTA updates for the commercial product directly via in-car WiFi.** Consistent with the PROVEN
   Remote Update Service channel (TJ 30592) + the product's stated OTA plans (CLAIM, roadmap).
   Reading: the Gracenote-injection installer is a launch workaround until first-party OTA
   arrives. Grade: INFERRED (consistent); product-specific OTA remains a roadmap CLAIM.
5. **Per-model manual install — different IHU models need installer packages with different
   headers.** Consistent with the IHU 3.0/3.1/3.2 generation split (RESEARCH.md target
   architecture) and the VBF per-product header fields `sw_part_number`/`ecu_address`
   (PROVEN); "different header" maps cleanly onto VBF-style per-model headers. Grade:
   INFERRED (consistent); per-model installer packaging itself is a CLAIM.

**Net:** no crux resolved — USB-app-install and inbound-TCP stay OPEN, and nothing here is a
documented procedure yet. But the workaround story is internally consistent with everything
the repo has PROVEN, and it adds one genuinely new mechanism lead: **the Gracenote update
product as an installer delivery vehicle** — this changes our installer-app route's delivery
model (§5.2 v1 plan "deploy the installer once over WiFi" → deliver via the Gracenote/OTA
product channel instead). Action: pin the source (OpenIHU Discord / a commercial partner /
spaycetech); if confirmed, ask specifically how the injected blob is placed in the Gracenote
VBF (which `loc` region) and whether the installer writes `\HDD3\Qt` slots.
