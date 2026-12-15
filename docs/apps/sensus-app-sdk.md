# Sensus SDK — build & install apps for Volvo Sensus (SPA)

Status: v0.1 (2026-12-09) · Companion to docs/updates/sensus-update-tool-analysis.md
Tool: `tools/sensus_sdk.py` (stdlib-only Python 3.9+)

Goal: everything needed to **write a Qt app for the Sensus IHU, build it, and
install it on the car** — over WiFi (telnet + network share/FTP) or a USB
stick — without Volvo tooling, dealer access or VIDA.

## 1. Target platform

| | |
|---|---|
| Unit | Sensus IHU, SPA platform (XC90/XC60/S90/V90/XC40/V60/V40 ~2016+), IHU 3.0/3.1/3.2 |
| OS | Windows Embedded CE 7, ARMv7 (PE32 CE, COFF machine 0x01C2, `coredll.dll` ordinal imports) |
| App platform | Qt 5.1.1 (`QtVersionRequirement = 511`), QML apps |
| Shell | `QtArbiter.exe` — discovers/launches apps from `ManifestFile.ini` (`[AppMng] CreateProcess(%s %s)`) |
| App tree | `\HDD3\Qt\0x000000XX\` — `app\` (exe+resources) + `data\` (writable state) |
| Shell API | `IVIExtension.dll` → `QIVIBuiltInSystemUI` (wraps `QVICIFBuiltInSystemUI`) |
| Canvas | `SpaApplicationArea` 768×1024 root; `SpaFullscreenView` 758×828 @ y=84; HMI layout state 4 → `RenderStateFullscreen(3)` |
| Device access | telnet daemon port 23; `shell.exe -c gi proc` (list), `kp <slot>` (kill); app logs at `\Temp\<App>.log` |
| Dev box | VS2008 (vC9) + Qt 5.1.1 CE7-ARM qmake (Toradex build) + nmake |

### 1.1 Observed IHU process inventory

From an "Advanced Memory Information Monitor" (AMI) console dump of a running
SPA IHU (screenshot: `artifacts/ihu_ami_process_dump.png`, 2026-12-09):

`NK.EXE` (the WinCE kernel process — corroborates the CE7 binary evidence
over the "QNX" forum claim), `shell.exe`, `udevice.exe`, `servicesd.exe`,
`GweUser.exe`, `Perf_log.exe`, `NEventWatcher.exe`, **`HMImanager.exe`**
(largest HMI process, ~241 MB mapped), `VehicleFunction.exe`, `CamRecv.exe`,
`TOM.exe`, `AMM.exe`, **`Navi.exe`** (~142 MB), `BT.exe`, `RSM.exe`,
`Player.exe`, `Radio.exe`, `UGW.exe`, `CommManager.exe`, `TEL.exe`, `ADB.exe`,
`WLAN.exe`, `Telematics.exe`, `Communication.exe`, **`DIMmanager.exe`**,
**`QtArbiter.exe`**, `DTV.exe`, `DLNA.exe`, `DiPO.exe`, **`QtPreloader.exe`**,
**`AndroidAuto.exe`**, `Messaging.exe`, `Browser.exe`, `DTS.exe`,
**`OTAManager.exe`**, **`MapUpdate.exe`** (the USB map updater), `Diag.exe`,
`FileCleaner.exe`, `HFDebugIF.exe`, `WatchDog.exe`. Totals: ~545 MB mapped /
~3.7 GB across processes; AMI also reports an ObjectStore and per-process
fragmentation metrics.

Mapping: `MapUpdate.exe` = the USB map-install process (§5.2 layer 1);
`OTAManager.exe` = the OTA path; `AndroidAuto.exe` = the AA/CarPlay component
(the Phase 2 target); `QtArbiter`/`QtPreloader`/`HMImanager` = the app
shell stack.

Stock app PackageIDs observed: 0x02 Glympse … 0x42 VoiceNote; sls13n examples
use 0x7B. **Third-party range reserved by this SDK: 0x80–0xFF** (unverified —
whether the production shell accepts an unused PackageID without Volvo signing
this is an open question; sensus-sdk examples suggest yes in dev conditions).

## 2. The app contract (RE-verified)

Verified 2026-12-09 against the two prebuilt CE7 ARM examples shipped with
sensus-sdk, using REA 7.0.0 (Hopper provider) — see §7 Evidence appendix.

### 2.1 Binary shape

- PE32, machine 0x01C2 (ARM), image base 0x10000, sections
  `.text/.rdata/.data/.pdata` (+ CE External Symbols).
- Entry goes through `qWinMain` (Qt5Core) — the Qt CE main wrapper.
- DLL dependency set (complete, from PE import directories):

| DLL | Role | Notable imports |
|---|---|---|
| `COREDLL.dll` | CE OS | 32–60 **ordinal** imports (file, process, sync) |
| `IVIExtension.dll` | shell contract | 6 named exports (below) |
| `Qt5Core/Gui/Qml/Quick.dll` | app framework | QGuiApplication, QQuickView, QQmlEngine… |

The 6 `QIVIBuiltInSystemUI` imports — **the entire shell handshake surface**
(identical in both examples):

```
??0QIVIBuiltInSystemUI@@QAA@XZ                                  ctor
?requestGetStartUpInformation@…@@QBA?AUSystemUI_StartUpInfo@@XZ  startup info
?getWidgetAttribute@…@@QBA?AUSystemUI_LayoutInfo@@XZ             layout/geometry
?reportWillSetWidgetStateCompleted@…@@QBAXW4PausingResult@1@@Z   pausing handshake
?reportDidSetWidgetStateCompleted@…@@QBAXW4DrawingResult@1@@Z    draw handshake
?requestSwitchImageOperationOnTile@…@@QAAX_N@Z                    tile image op
```

Flow (from sensus-sdk runtime + binary evidence): shell notifies the app
(`notifyWillSetWidgetState` / `notifyDidSetWidgetState`) → app applies the new
`SystemUI_LayoutInfo` → app reports completion (`…Completed(PausingResult)` /
`…Completed(DrawingResult)`). Fullscreen = ask the shell via the bridge
(`requestFullScreenView()` → layout state 4).

### 2.2 ManifestFile.ini (FormatVersion 4)

Fields that matter (full template in `sensus_sdk.py`):

```ini
[Common]
FormatVersion = 4            ; must be 4
PackageID = 0x00000080       ; unique; determines \HDD3\Qt\0x00000080\
PartNumber = "00000000AA"    ; cosmetic for dev apps
QtVersionRequirement = 511   ; Qt 5.1.1
ApplicationCategory = 3
AudioOutputPriority = 1
UseApplicationMemory = 10240 ; MB of app memory budget
IconPath / IconPathOTA = "icon.png"
EnableMaximizedTile = 1
ViewProcessName = "HelloWorld.exe"   ; must match the EXE name
ApplicationName = "…"
[Framework]
ProjectApplicationName / ProjectName ; build metadata
```

Localisation sections `[ApplicationName<LOCALE>]` / `[TTSName<LOCALE>]`
(ENG_US/ENG_UK observed in every stock+example app; 29 `.qm` locales ship
in stock apps under `app\languages\`).

### 2.3 Runtime behaviour (from example sources + binaries)

- App CWD = its `app\` dir; QML loaded from `qml/main.qml` relative to it.
- Logging: `\Temp\<App>.log` + `<App>_boot.log` (boot log also mirrored next
  to the exe); `DeviceLog` writes from a static constructor **before main**.
- The SDK runtime (`sdk/spa/`) implements the metaobject-parity
  `SpaApplicationViewer` (33 props / 104 methods / 32 signals), HMI bridge,
  and QML context objects — link via `sensus_spa.pri`.
- Known issues (sensus-sdk BUGS.md): BUG-001 minimize→maximize restore delay;
  screenshot backend incomplete.

## 3. Package format — `sensus-package-v1`

`sensus_sdk.py pack <project>` produces:

```
build/
  package.json              # manifest: id, exe, target, per-file md5+size
  0x00000080/               # the package dir, as deployed to \HDD3\Qt\
    app/                    # EXE, ManifestFile.ini, qml/, icon.png, tile.png,
                            # languages/, [SpaComponents/]
    data/                   # LocalSettings.ini, writable state
```

`package.json` is the deploy manifest (all file MD5s) — the deploy tool
verifies every file after transfer. No encryption/signing: our own format,
our own trust model (integrity via MD5; see §5.3 for the Volvo-signing
evidence on the map path).

## 4. Toolchain

Build box: Windows VM, VS2008 (vC9) + Qt 5.1.1 CE7-ARM (Toradex build —
verify source/licensing), `SENSUS_SDK` env var pointing at the SDK runtime
(`sdk/spa/` from vendor/sensus-sdk, or our extracted copy once licensed).

```
set SENSUS_SDK=C:\sensus\sdk        # dir containing spa/sensus_spa.pri
cd project && qmake && nmake        # EXE lands in ../app/
```

Until the toolchain is up, the two **prebuilt example EXEs** shipped with
sensus-sdk (`HelloWorld.exe` 56 KB, `TransparentHole.exe` 224 KB, both CE7
ARM) are valid deploy payloads — they exercise the whole install path today
(both were run on real hardware by sls13n per their docs).

## 5. Install paths

### 5.1 WiFi (primary, works with what we have)

Device facts (proven by sls13n's recovered `Invoke-CeAppDeploy.ps1`):

- **telnet daemon on port 23**; their target was `192.168.10.127` (their
  network — ours TBD via engineering mode; OpenIHU docs).
- **Measured on our unit 2026-12-13** (read-only, `tools/sensus_sdk.py netcheck --full-scan
  1100`): the car's WiFi joins as `192.168.55.0/28` with the DHCP router at `192.168.55.1`;
  that host is ICMP-alive but **TCP-silent on all 1100 probed ports** — no :23, no SMB (:139
  IO timeout), no FTP. So §5.1's WiFi path needs a car-side enablement step we do not have
  yet; no ranked fallback we control (car-side enablement unknown).
- Candidate path (measured 2026-12-15): the unit issues a boot-time
  **Bonjour scan** itself — multicast DNS questions for `_smb._tcp.local` and
  six more service types, in an RFC1035-compressed packet — so an owner-run
  responder on the vehicle's own network can satisfy the unit's own discovery
  protocol (no change to the vehicle, no bypass of any vehicle function — see
  the scope note in `docs/updates/ihu-bonjour-smb-discovery.md`); the unit's
  follow-through on such an answer is still **open**.
- Process control: `shell.exe -c gi proc` → `P<slot>: <name> <handle> …`;
  `shell.exe -c kp <slot>` kills.
- File transfer in their flow: **PC-side network mount of the IHU filesystem**
  (`Z:\HDD3`), plain file copy + MD5 compare. Share protocol not documented —
  ask sls13n / OpenIHU (SMB? FileDB over network?).

`sensus_sdk.py deploy` implements: telnet process control + two transfer
backends:

| Backend | Flag | Status |
|---|---|---|
| share | `--share <mount>` | file copy into a locally mounted IHU FS (CIFS/smbfs or sls13n-style mount) — protocol question open |
| ftp | `--ftp-host <ip>` | CE FileDB FTP server **if present** on the unit — tested end-to-end against a mock FileDB-style server (transfer + MD5 verify); presence on hardware unknown |
| telnet | (always) | process control, `type` log reads; `shell.exe -c start "<exe>"` launch attempt |

Deploy sequence: connect → kill matching process → transfer every package
file → **MD5-verify every file** → optional `--launch`. Rollback = redeploy
the stock files (keep the originals; see §6).

```
python3 tools/sensus_sdk.py netcheck            # READ-ONLY: gateway, subnet, live TCP services
python3 tools/sensus_sdk.py probe  --ip <IHU_IP>
python3 tools/sensus_sdk.py ps     --ip <IHU_IP>
python3 tools/sensus_sdk.py deploy My_app --ip <IHU_IP> --share /mnt/ihu --launch
python3 tools/sensus_sdk.py logs   --app HelloWorld --ip <IHU_IP>
```



### 5.2 USB

Two layers, only the first is proven:

1. **Stock map path (proven end-to-end)** — stick with DBINFO/Melco-MUD
   descriptors + CHECKSUM files; IHU auto-detects. Fully reimplemented by
   `tools/sensus_update.py` (docs/updates/sensus-update-tool-analysis.md §5.4). Volvo's own map packages
   ship an **all-zero 40-hex `//Signature`** → the map path does not enforce
   signatures (integrity via CRC files).
2. **App sideload (ours)** — `sensus_sdk.py usb <project> <stick>` writes:

```
<stick>/SENSUS_APP/
  package.json
  README.txt
  00000080/            # app/ + data/ exactly as deployed
```

   What the IHU does with it is the open question: the stock updater's
   detection logic (what it scans for beyond map descriptors) lives in the
   IHU software. Two routes to close it:
   - **RE the IHU updater** (OpenIHU HDD image / engineering mode) → either
     our stick layout is accepted, or we emit their descriptor format;
   - **installer app** (the installer-app route): a small app already on the
     IHU that watches for the stick and copies `SENSUS_APP/` into
     `\HDD3\Qt\` — needs only the toolchain, no signature RE. This is the
     v1 plan: deploy the installer once over WiFi, then USB becomes
     self-service.
3. **VBF system packages (Volvo's own, 2026-12-09)** — the Sensus Update
   channel also distributes single-file **VBF** products: SPEECH DATA SPA
   (`31494215AA.vbf`, 1.86 GiB) and Gracenote (`31667039AA.vbf`, 2.61 GiB)
   (docs/updates/sensus-update-tool-analysis.md §5.5). The VBF v2.5 header is plaintext (`sw_part_number`,
   `sw_version`, `data_format_identifier=0x10`, `ecu_address=0x1201`,
   `file_checksum`) → the stock USB updater (MapUpdate.exe/OTAManager path)
   consumes VBFs. Precedent: a VBF on a stick is a Volvo-blessed install
   format for system components — relevant to Phase 5 options (a)/(b).
   Container internals (Gracenote full-file RE, docs/updates/sensus-update-tool-analysis.md §5.5.4):
   payload = blob chain `[loc u32 BE][size u32 BE][data][crc16 u16]`; `loc` =
   target-image offset; `file_checksum` = CRC-32 (IEEE) over the whole blob
   region (verified exact); `data_format_identifier 0x10` = compressed payload —
   cracked 2026-12-13: standard Okumura LZSS EI=10/EJ=4, decoder now local
   (`tools/vbf_inspect.py`, docs/updates/sensus-update-tool-analysis.md §5.5.5) — the earlier
   "proprietary, decoder IHU-side" reading was a first-pass decoder bug.

### 5.3 Signing / acceptance (what we know)

- Map path: all-zero signature shipped by Volvo → no signature enforcement
  observed on USB map content; map *payload* is encrypted (`.enc`, HERE NDS
  containers — structure notes in docs/updates/sensus-update-tool-analysis.md §5.5.3), decrypted inside
  the IHU. **Crypto cracked 2026-12-10 (§5.6)**: repeating 8-byte XOR per
  family; NDS key `921bb96a64e019af` (zero-run/header/trailer proof).
- VBF path: integrity via the plaintext header's `file_checksum` (+ the SND
  per-chunk CRC chain on download); no signature field in the VBF v2.5 header.
- App layer: QtArbiter discovery via ManifestFile.ini; no evidence yet of
  per-app signature checks. sensus-sdk examples ran on real hardware
  (unsigned, `PackageID 0x7B`, `[Framework] AppStatus="Debug"`).
- Unproven for the *system software* update path (VBF/SBL) — irrelevant for
  app sideloading, relevant if we ever go the full-update route.

## 6. Rollback

- Keep every stock file we replace (hash + copy) under `artifacts/stock/`.
- `deploy` is idempotent file replacement; restoring = redeploying the stock
  package (build a package from the stock tree once we have it).
- Worst case: VBF/SBL reload (OpenIHU artifacts) or dealer VIDA.

## 7. RE evidence appendix (2026-12-09, REA 7.0.0 + Hopper)

| Target | SHA-256 | Evidence |
|---|---|---|
| `HelloWorld.exe` (56,320 B) | `e54f5e22…3193545` | imphash `8e4f40f4e5f82fc09a31134c32010f5b`; imports ev_5da0c999…; overview ev_57c5aca3… (341 procedures, 116 strings); strings ev_16fd5974… |
| `TransparentHole.exe` (224,256 B) | `cd8ca7ca…067d9d99` | imphash `0e1f06ef82614a651237c2667be910eb`; imports ev_6abb194e… (283 imports across 6 DLLs, complete coverage) |

Both: PE32 ARM, image base 0x10000, import coverage **complete**, no delay
imports. `TransparentHole.exe` additionally pulls `QQuickImageProvider`,
`grabWindow`, touch/tablet event handlers and `QImage` save/load — the
overlay/screenshot surface. Hopper loaded as WinPE `--armv7`.

## 8. Roadmap

1. **Phase 0 (car)**: IHU IP/telnet access (engineering mode), share protocol
   answer from sls13n/OpenIHU. → `probe`/`deploy` live.
   *(2026-12-13: network side done by `netcheck` — IP found, zero TCP services exposed;
   the remaining Phase-0 blocker is enablement on the car, not discovery.)*
2. **Toolchain**: Windows VM, VS2008 + Qt 5.1.1 CE7-ARM; build
   `helloworld_app` from sensus-sdk sources; deploy prebuilt EXE first to
   validate the install path, then our own build.
3. **Installer app**: stick-watcher app → USB self-service installs.
4. **USB detection RE** (optional, with OpenIHU artifacts): make the stock
   updater accept our packages directly.
5. **License question**: sls13n terms for `sdk/spa/` reuse (facts are free,
   implementation is not) — until then, our package format and tools are
   original; the SDK runtime is vendored reference.

## 9. Open questions

1. IHU IP + telnet enablement on our unit (engineering mode).
   *(2026-12-13: IP solved — `192.168.55.1` on a `/28` the laptop joins with no setup;
   enablement unsolved — no TCP listener on any probed port. Next lever: engineering mode
   or the EEL stick path, not more network probing.)*
2. `Z:` mount protocol sls13n used (SMB? FileDB? SBL debug?).
3. Does production QtArbiter verify PackageID/signing for 0x80+ IDs?
4. What does the IHU USB scanner look for beyond map descriptors?
5. `shell.exe -c start` — does the CE shell support it, or does launch need
   QtArbiter cooperation (tile tap / auto-relaunch)?
6. FTP server presence on the unit (FileDB components enabled?).
7. NDS `.enc` container decryption — **cracked** (docs/updates/sensus-update-tool-analysis.md §5.6,
   2026-12-10): per-family repeating 8-byte XOR, NDS key `921bb96a64e019af`;
   open: BMP + DBINFO.ME (longer ks), NDS structure parse, IHU-side install.
8. HB2 payload inside the speech/Gracenote VBFs: file table, target paths on
   the IHU, compression — what exactly a VBF update overwrites (next task:
   Gracenote `31667039AA.vbf`).