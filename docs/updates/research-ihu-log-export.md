# research-ihu-log-export.md — first-hand IHU system logs: the unit's own capture system, log formats, and what they reveal

**Status:** first-pass analysis complete; several formats partially decoded.
**Date:** 2026-12-22. **Evidence:** first-hand system logs exported from the
reference WinCE Sensus unit (type 225) — 332 files, 31 MB, taken from the unit's
own on-device capture system. This is the first time real **system logs from
inside the IHU** are in hand, closing the "no log samples" gap noted in
`docs/updates/research-ihu-dumps-executables-spa.md`. Findings are marked
**proven / inferred / open**. Car-identifying values (VIN, MAC, plate, owner
name) are deliberately omitted; see the lab repo for the full version.

## 1. What the export is

Two event folders, exactly matching the unit's **own on-device capture system**:

| folder | timestamp | trigger | contents |
|---|---|---|---|
| `040_20261103080507_R` | 2026-11-03 08:05:07 | `_R` (meaning open, §7) | 332 log files, 31 MB — full log dump |
| `041_20261215234029_DTC930086` | 2026-12-15 23:40:29 | DTC 930086 | screenshot `041_….bmp` (768×1024×24) + 0-byte `DIM(NaviMap).bmp` |

**PROVEN — the on-device location and ring size.** `FILEMGR.LOG` shows these
folders live under **`HDD6\ScreenShots_log`**, and FILEMGR scans slot patterns
`000_*` … `255_*` — a **256-slot ring** (226 distinct slot numbers observed, min
000, max 255). Concrete folder names seen in the logs:
`009_20110101000151_DTC9A5613`, `040_20261103080507_R`, `041_*`. Naming scheme
**PROVEN**: `<seq:3>_<YYYYMMDDHHMMSS>_<trigger>`. The `20110101000151` timestamp
on folder 009 is the classic WinCE "clock not yet set" default.

**PROVEN — the export machinery.** `SER_MSG.LOG` records the diagnostic service
running `[DiagOTS][GetHULogCount]` and `NFileManager::CutCopyPaste` over the
ScreenShots_log event folder — i.e. a diagnostic-driven copy of the folder is the
unit-side export path.

## 2. The screenshot (2026-12-15 23:40:29)

**PROVEN — content** (read off the BMP): the Sensus home/services screen in
Dutch — a map tile reading **"Finland wordt geïnstalleerd"** (Finland being
installed), **"Huidige positie"**, a **Spotify** tile, the owner's phone tile,
and an error tile **"Geen verbinding met service"** (no connection to service),
over a CLEANZONE climate bar (20 °C, AUTO). The `DIM(NaviMap).bmp` companion is
**0 bytes** — the DIM overlay capture failed or was empty (open). The
"no connection to service" tile is consistent with the unit being on an isolated
observation network with no uplink; the Finland-install tile matches the map
activity in §5.

## 3. Log file formats (decoded from bytes)

**PROVEN — file census.** Of 332 files: 263 carry the **`CYCLICLOG`** magic
(`301` or `201` variant), plus `.DAT` siblings; 1 **`SWLOG002`** (SW.LOG);
1 **`FIXEDLOG 301`** (LOGTIME.DAT); 1 **`HLversion300`** (HL.TXT); 1 **`E001`**
(Exception.log); 65 carry no recognised magic at offset 0; 3 are empty/all-fill
(STM_CORE.LOG, STR_SDC.LOG, TIP_MAIN.LOG); QT.TXT and QT_EXPT.TXT are all-0xFF
(unused Qt logs).

**PROVEN — CYCLICLOG record layout.** 12-byte magic + two header u32, then a
sequence of records, each = **12-byte prefix `[u32 counter][u32 =1][u16
size][u16]` + a text line**. Text lines are
`YY/MM/DD HH:MM:SS <Level> 0x<CODE>! PROCESS.EXE(<addr>) <message>`. The ring
**wraps**, so file order ≠ chronological order. The `301` vs `201` variant split
is **open**.

**PARTIALLY DECODED — SWLOG002 (SW.LOG, 5 MB).** `MULTI` / `SYSCLOCK` header,
then overwhelmingly 0xFF-filled bitmask blocks (~6.9 % non-fill). Reads as a
state/snapshot ring, not text. Full decode open.

**PROVEN — HLversion300 / E001.** HL.TXT is the WinCE structured exception
report; Exception.log is the kernel-level exception/trace log (80 % text). See §6.

## 4. Identity — `IHUInfo.txt` (PROVEN, ASCII, verbatim)

The export's identity card for the unit:

- Part numbers (all `… AA`): HWS3 `32141084`, SWBS `31667959`, SWCE `32343742`,
  SWK1/2, SWL2/3/5/8, SWLM, SWP1/2/3, SXL2/3, SXLM, and Q001–Q008 app slots.
- `Diag ID : 025300`; delivery-assembly P/N `32141142`; H/W Ver `10/84.00`;
  Supplier ID `0085`; SWDL Key Kind `Development(2)`.
- Main CPU: `FL Ver. BLD-VOLVO_SPA+ 1.21`, Navi `12.02.00.01`, SWDL
  `09.54.00.02`, DSP FW `A20f190808`, ANC library `3.0.86.15`.
- TGW-CPU: Apl. S/W `L2.IP.C02.0.01_M`; no HD, no DAB.
- Map: **available**, path **`HDD2\MAP_DATA\EU`**, market "Europe (including
  Russia)", "With Connected Navigation, with Internet map".

**PROVEN — cross-check to the December captures.** The export's trailer filename
carries a VIN-shaped identifier whose tail matches the DHCP hostname fingerprint
measured on the unit in December (`docs/updates/capture-analysis.md`) — the same
unit confirmed by two independent routes. (Raw value kept in the lab repo.)

## 5. Storage map (PROVEN, from FILEMGR.LOG paths)

| volume | contents observed |
|---|---|
| `HDD2` | `MAP_DATA\EU` — base + extensions `EU_UR171_EE-LT-LV`, `EU_UR172_KZ`, `EU_UR200_FI`, `EU_UR264_TR` (each `…\EXTENSION\SHAREDM.NDS`); `IncOldFile`/`IncPrepare`/`IncUpdate`; `.trash` |
| `HDD5` | `AddressBook` (PhonemeB, `ADB_MST_CC.DB`, `PIMDB_PHONE_B.DB`, `PhotoA–D_NEW/OLD`); `MapUpdate` (`MapDataInfo.txt`, `MapInfo.txt`); `Navi\MDM` (`TMC_TABLE_BACKUP`) |
| `HDD6` | `ScreenShots_log` (the 256-slot ring); `Diag\_Simulate_log`; `BROWSER\DustBox` |
| `HDD7` | `OTA\Accessory\New\<guid>.png` |
| `\SD` | eMMC system-data volume on DSK0 in this export (not a USB stick): `Navi\MDM` (`CopyCompleteMDM.txt`, `EU_UR146_BE-LU-NL` + the four extensions), `AddressBook\PhoneA–D_NEW\PIMDB_PHONE_*.DB`, `Telematics\CSB` (`Workshop.xml`, `BookingInfo.ini`, `PrimaryDriverEmail.ini`), `Qt\MINIICON`, `System\ActivateUSBrecFunction.cfg` |

In this export the `\SD` volume is bound to **DSK0** (the eMMC), not to a USB
stick: TWCFSFLT binds vol=SD, vol=SD2 and vol=SD3 to store=DSK0:. The earlier
removable-stick reading is therefore superseded for this capture; the
map-update staging and connected-service config listed above remain observed
contents, but their medium is the eMMC system-data volume. The USB-stick
contract (`docs/updates/research-usb-install-package.md`) and custom-app
threads (`docs/updates/research-custom-app-vbf-file-export.md`) still describe
separate USB-stick use cases. TWCFSFLT proves only the HDD3/HDD4 **bindings** to DSK2; their Qt/Gracenote contents remain prior knowledge (**inferred**), not measured in this export.

**Maps / OTA (PROVEN).** `UI_OTAM.LOG` shows base map **`EU_UR146_BE-LU-NL_1560`**
(Benelux), dated 2026-10-26. FILEMGR paths show FI / TR / EE-LT-LV / KZ
extensions present on both `HDD2` and `\SD` — matching the "Finland wordt
geïnstalleerd" tile in §2.

## 6. The Navi.exe crash (PROVEN — HL.TXT + Exception.log)

On **2026-11-03 08:04:29.526**, `Navi.exe` faulted:

- **HL.TXT** (WinCE exception report): thread `SRG_SaiThread`, **Access Violation
  (C0000005)**, full ARM register set, code dump, 20-frame call stack.
- **Exception.log** (kernel view): same PID, "Raised Exception"
  **`0xE06D7363`** (the Microsoft C++ exception cookie); call stack runs
  `coredll.dll` → `nstandardlib.dll` → `navi_main.dll`.

Resolving module bases from the kernel stack: the fault PC lies in
`nstandardlib.dll`, and the return link in `navi_main.dll`. Navigation code
called into the shared "N" standard library and faulted there, then the C++
runtime raised an uncaught exception. This crash **precedes the `040_…_R` folder
timestamp (08:05:07) by 38 seconds** (inferred adjacency, §7).

## 7. The `_R` trigger (OPEN / INFERRED)

Folder `040` carries suffix `_R`; folder `041` carries `DTC930086`. The DTC one
is self-explanatory (a diagnostic trouble code triggered a screenshot capture).
The `_R` suffix is **open**: crash-adjacent in time (38 s after the Navi.exe
access violation) but no log line names it. Candidates: a reset event, a
crash-dump event, or a manual/diagnostic trigger code. Internal DTC codes seen
elsewhere (`9A5613`, `919749`) are **open** in meaning — not standard OBD-II codes.

## 8. Certificate store (PROVEN — CERT_MGR.LOG)

The unit's trust store contains Volvo's own root —
**`Connected Car Root CA v1, L=Torslanda, DC=Connected Car, DC=Volvo Cars`** —
alongside the full public CA set (VeriSign, DigiCert, GlobalSign, COMODO,
GeoTrust, Baltimore CyberTrust, Entrust, GTE CyberTrust, AddTrust, America
Online, Equifax, EssentialSSL, GoDaddy, ValiCert, Cybertrust). The unit trusts a
broad public root store **plus** a Volvo connected-car root.

## 9. Process list (PROVEN — ERROR.LOG + APM_LOG.LOG)

~50 processes observed, including: `QtArbiter`, `QtPreloader`, `HMIManager`,
`DIAG`, `Telematics`, `TEL`, `Radio`, `DTV`, `NAVI`, `PLAYER`, `DiPO`,
**`AndroidAuto.exe`**, **`Spotify.exe`**, **`mdns.exe`**, `MapUpdate`,
`OTAManager`, `Messaging`, `VehicleFunction`, `WLAN`, `BT`, `ADB`,
`COMMUNICATION`, `COMMMANAGER`, `DIMManager`, `AMM`, `Browser`, `DTS`,
`WatchDog`, `servicesd`, `shell`, `NK.EXE`, `GweUser`, `FileCleaner`,
`HFDebugIF`, `Perf_log`, `UGW`, `CamEvRecv`, `EXTERNAL_PROC_00/01`, `TOM.exe`,
`RSM.exe`.

Notables: **Android Auto and CarPlay both run as native WinCE processes** on this
type-225 unit (`ANDROIDAUTO.EXE` dispatches events in ERROR.LOG; `SeLoadCarPlayApp`
in CHART.LOG), and an `mdns.exe` daemon is present (relevant to the bonjour/SMB
thread). The AMI-process list from `docs/updates/capture-analysis.md` is confirmed
and extended.

## 10. Diagnostics and network (PROVEN / INFERRED)

- **SER_MSG / SER_BAK** carry raw `[DiagHEX]` diagnostic bytes, `[DiagUI]`
  commands, `NDiagReqOperator` Diag IDs, `[DiagOTS]` online-service checks
  (Camera DTC Check, `GetHULogCount`), and a `[WDT]` watchdog priority table.
  **Proven** these exist; the byte-level diagnostic protocol is **open**.
- **COM.LOG** exposes the unit's own router/DHCP config keys:
  `IpEnableRouter`, `DhcpAllocationStartRange`, `DhcpAllocationEndRange`,
  `EnableAddressTranslation`, `EnableDhcpAllocator` — the unit can act as a
  DHCP/NAT device. **Proven** the keys exist; behaviour open.
- **NETLOG.LOG**: ~1299 full-MTU (1500 B) TCP segments on a `198.18.x` internal
  addressing space carrying small PNG contact thumbnails (29×24, Adobe XMP,
  owner-name contact entries). Reads as a phone address-book/photo sync stream;
  the exact transport is **open** (IP checksums do not verify, so the framing may
  be internal IPC rather than wire IP).

## 11. Audio DSP (PROVEN — SH.LOG)

`SH4 Version SH-SPA+-00.01`; `SH.BIN` built 2019-08-29; `ANC Software Version
A20f190808` (matches the identity card's DSP FW); **"Mic type is digital"** —
corroborating the analog→digital microphone hardware note recorded independently
in `docs/updates/research-ihu-dumps-executables-spa.md`.

## 12. Open questions

1. `_R` trigger meaning (§7); internal DTC-code semantics.
2. CYCLICLOG `301` vs `201` variant rule; SW.LOG bitmask-ring decode; NETLOG
   `198.18.x` transport.
3. `DIM(NaviMap).bmp` zero-byte cause.
4. Whether any of these logs expose the inbound-TCP / app-install cruxes (none
   seen so far — the unit still shows no inbound service).

## Sources

- First-hand IHU system-log export (332 files). Key files cited by name:
  `IHUInfo.txt`, `FILEMGR.LOG`, `ERROR.LOG`, `APM_LOG.LOG`, `HL.TXT`,
  `Exception.log`, `CERT_MGR.LOG`, `SER_MSG.LOG`, `SER_BAK.LOG`, `COM.LOG`,
  `NETLOG.LOG`, `SH.LOG`, `UI_OTAM.LOG`, `CHART.LOG`.
- Cross-checks: `docs/updates/capture-analysis.md` (DHCP fingerprint),
  `docs/updates/research-ihu-dumps-executables-spa.md` (mic hardware, "no log
  samples" gap), `docs/updates/research-custom-app-vbf-file-export.md`,
  `docs/updates/research-no-mechanical-file-export.md`,
  `docs/updates/ihu-file-export-design.md`,
  `docs/updates/research-usb-install-package.md`.
