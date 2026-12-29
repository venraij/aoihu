# Sensus IHU architecture — Volvo SPA platform (WinCE Sensus)

Date: 2026-12-21 · Status: working consolidation.

Evidence grading (repo convention): every finding below is marked
**proven** (binary evidence, measured on the reference unit, or Volvo-documented),
**inferred** (strong circumstantial evidence, incl. community-reported with
primary source saved), or **open** (unknown). This doc consolidates and
supersedes `docs/RESEARCH.md` § "Target system architecture" (2026-12-08
snapshot, retained unedited); per-section detail lives in the bucket docs
cited inline — this document links, it does not re-derive.

Scope: Volvo SPA-platform cars running WinCE Sensus (vehicle types 224/225/
227, MY2019+). Android-Automotive Sensus (MY2022–23+) and P3 "Sensus Connect"
(types 234/235/236/238, plus 256) are OUT of scope; the boundary is stated in
§2.

## 1. Scope and method

- **What this is.** The canonical architecture entry point for the Sensus IHU
  (integrated head unit) of SPA-platform Volvo cars. It answers "what is this
  unit?" end-to-end: hardware, OS, runtime, app platform, network behaviour,
  and the update/delivery chain.
- **Method.** Consolidation of the repo's reverse-engineering record — binary
  RE of the stock executables and the public sensus-sdk corpus, capture
  analysis of 20+ network runs against our own unit, and source-backed public
  research (Volvo DoC pages, Technical Journals, community threads with saved
  artifacts). No claim here is new research; each carries its source doc.
- **Repo layers.** `lab/` is the working layer (this doc lives here, with full
  working vocabulary); `public/` is the curated, legally-neutral layer whose
  docs are hand-authored derivatives (public vocabulary, public-url citations,
  scope/legal-stance note). Artifacts under `artifacts/` are gitignored — they
  are cited by name only and are not redistributed.
- **Reference unit.** A Volvo SPA-platform car — **MY2020 V60 T6 Twin Engine,
  vehicle type 225**, WinCE Sensus — **proven** (platform proof in
  `docs/updates/research-no-mechanical-file-export.md` §0; car identification
  in `docs/PLAN.md` Phase 0). Other units may be added later; all "measured"
  findings below come from this reference unit on owner-administered networks.

## 2. Platform identification

- SPA-platform cars: XC90 2016+, XC60 2018+, S90/V90 2017+, XC40 2018+ —
  **proven** — `docs/RESEARCH.md` (target-system note); the platform table in
  `docs/apps/sensus-app-sdk.md` §1 lists the SPA line as
  XC90/XC60/S90/V90/XC40/V60/V40 (~2016+ platform-wide) — **proven** (recorded).
- "Sensus 2.0" was the May 2017 dealer software update (UI refresh, tile home
  screen, nav ETA) for SPA cars — not a separate product — **proven** —
  `docs/RESEARCH.md` (naming note).
- Vehicle-type → platform split, settled by the Volvo type tables in the TJs:
  TJ 35058.1.4 lists SPA types **224/225 = MY2019-2022** vs P3 types
  **234/236/238 = MY2017-2021**; TJ 36626.1.0 likewise shows **224/225/227
  (MY2019+)** vs **234/235/236 (MY2017+)** — **proven** — `tjs/README.md`
  (platform check). Type **256** groups with the P3-era codes (e.g. TJ 30592
  "Remote Update Service" is type 256) — treat as P3-era.
- **WinCE vs Android-Automotive boundary:** our car is
  WinCE-based Sensus, NOT Android Automotive — **proven** —
  `docs/updates/research-no-mechanical-file-export.md` §0, three independent
  rows: the OrBit config-tool matrix lists WinCE Sensus 2019–2022 vs AAOS
  2023–2027 (our car falls in the WinCE row); TJ 31602.9.5 excludes
  Google-built-in vehicles; the MY20 V60 owner's manual shows the WinCE-era
  Download Center and no Google services. AAOS-era Sensus therefore starts
  with the 2023 model year on that matrix — **proven** (same §0). Consequence:
  AAOS-only features do not apply to WinCE units, and this doc documents the
  WinCE system only.
- IHU hardware generations in scope: **3.0 / 3.1 / 3.2** —
  `docs/RESEARCH.md`; per-revision hardware detail in §3.

## 3. Hardware

- **IHU 3.0/3.1 vs 3.2 mics:** 3.0/3.1 use analog mics (3 coax); 3.2 is
  faster with digital mics (2-wire, plug B8/B9) — **inferred** (community) —
  `docs/RESEARCH.md`; per-year split (analog pre-MY2019 vs digital, mic P/Ns
  32265871 L / 32265869 R) — **inferred** (community, spaycetech 519) —
  `docs/updates/research-ihu-dumps-executables-spa.md` row c2.
- **Manufacturer / DoC identity:** Volvo's own RED Declaration-of-Conformity
  page labels "NR-0V 002 **IHU 3.2** EU Declaration of Conformity" (Melco)
  under MY2020+, "NR-1V" under MY2021+, "RED NR-0V 2021/2023" under MY2021+/
  MY2023+ — **proven** — `docs/updates/research-ihu-dumps-executables-spa.md`
  row h1. The DoC PDFs: **NR-0V** = "Audio Navigation Unit", Mitsubishi
  Electric Corporation, **Sanda Works** (Sanda-city, Hyogo, Japan); issued
  2020-09-07 (RQZY4-0036, UL Japan cert ULAR2009119 — the file Volvo labels
  "IHU 3.2 Melco" MY2020+), 2021-12-07 (RQZYY4-0119), 2023-03-10 (RQYY4-0170);
  **NR-1V** = same manufacturer, issued 2021-02-23 (RQZ7Y4-0064) —
  **proven** (Volvo page + scanned PDFs, vision-transcribed) — row h2.
- **Units are Mitsubishi-made and swappable 3.0→3.2** with a VIDA
  market-certificate reload afterwards — **inferred** (community) —
  `docs/RESEARCH.md`; swap works if P/N/supersession matches; VIDA "Market
  change certificate" (~$90) restores downloads — **inferred** (community,
  spaycetech 519) — row c2. A 32247688 swapped into a 2018 car booted but the
  software reload was REFUSED (config-component check against the VIN) —
  **proven** (article) — row h6.
- **Community WinCE SPA part numbers:** 36010346 (2018-only, single IHU
  option); 36010929 (variant 8F11) / 36010930 (variant 8F12) exchange units;
  36011649 umbrella; 32247688 ("the newest", 2019+ "faster hardware") —
  **inferred** (community threads; era mapping community-grade) — rows h6/h7.
- **Storage generation change (best public hardware matrix, spaycetech 519):**
  P/N 32247896 AA / HW 31667665 AA (built 18/08, **90 GB 3.5" HDD**, CD
  connector at rear) vs P/N 32343488 AA / HW 32343493 AA (built 21/02,
  **120 GB SSD**, no CD connector); "HW 3.0 Sensus 31483226 (16-03 XC90)" →
  "HW 3.2 Sensus 32343493 (21-03 XC40), 128 GB SSD, no CD plug (green
  FAKRA)" — **inferred** (community) — row c2.
- **Current software:** SPA Sensus **SW 5.0.5** — **proven** (thread + Volvo
  release-notes snippet) — row c11.
- **CPU/RAM: still no public figures, but the reference unit is now measured** —
  NR-0V/NR-1V publish no CPU/RAM; no official P/N↔model-year table; local
  TJs carry no hardware specs — **open** per revision — row h10 + NEGATIVE
  list, `docs/updates/research-ihu-dumps-executables-spa.md`. First-hand
  figures for **our** unit (Cortex-A15, ~2 GB) are in §3.1 below.
  **Per-revision CPU (owner-stated, 2026-12-29): 3.0 = Cortex-A9, 3.1/3.2 =
  Cortex-A15** — the reference unit's measured Cortex-A15 therefore marks it a
  3.1/3.2 (R-Car H2-class) unit; see
  `docs/updates/research-ihu-cpu-configuration.md` §"SoC identification tension".


### 3.1 Reference unit — first-hand hardware (log export, 2026-11-03)

First-hand from the unit's own log export (`artifacts/ihu-logs/`, owner's
download; sanitized public counterpart `docs/updates/research-ihu-log-export.md`):

- **Main CPU: ARM Cortex-A15 (ARMv7-A)** — `IHUInfo.txt` `[Main-CPU]`
  `CPU Ver. : 413fc0f2` = MIDR 0x413FC0F2 (implementer 0x41 = ARM, partno
  0xC0F = Cortex-A15) — **proven** (measured, the reference unit); consistent with the
  WinCE-7-ARM binary evidence (§5). Under the owner's per-revision CPU mapping
  (3.0 = Cortex-A9, 3.1/3.2 = Cortex-A15, §3) this A15 reference unit is a
  **3.1/3.2** unit; the stock IHU **3.0** firmware's `SH.bin` `R-Car H1
  Adaptation kit` string is the A9-era 3.0 part — not a contradiction. See
  `docs/updates/research-ihu-cpu-configuration.md` §"SoC identification tension".
- **RAM ≈ 2 GB** — APM line `PhysicalMem: 674852/2126252 KB` (used/total;
  total 2,126,252 KB ≈ 2.0 GB) — **proven** (measured, the reference unit; one APM
  source, consistent across samples).
- **Main CPU: ≥3 cores** — inferred (measured, APM total-CPU accounting:
  `total CPU: 297.10% (User:133.69% Kern:163.41%)` — the kernel share alone
  exceeds 100%, so the accounting covers multiple cores; the BSP prints
  `not show log per core.`, so 3-vs-4 stays open) —
  `docs/updates/research-ihu-cpu-configuration.md`.
- **Main-CPU/sub-CPU split** — the log export names a second processor
  (`subcpu_scif.dll`, `NSubCpuComThread_00`, `sub_cpu_id=0x00000001`, source
  paths under `C:\SPAIHU\M-CPU\`) — **proven** (measured, the reference unit);
  the bench emulates the M-CPU side only, the sub-CPU is a documented
  boundary — `docs/updates/research-ihu-cpu-configuration.md`,
  `adr/0006-cpu-parity.md`.
- **Unit part numbers** (`IHUInfo.txt`): HWS3 `32141084 AA`, ZB delivery
  assembly `32141142 AA`, SWDL `09.54.00.02`, Navi `12.02.00.01`, supplier
  `0085` — **proven** (measured, the reference unit). Hardware part numbers, not
  car-identifying.
- **Storage devices: eMMC + an ATA hard drive** — the boot log establishes
  **two internal block devices**. The **eMMC** (`SEM08G`, `SectorNum
  13434880` ≈6.87865856 GB decimal / 6.40625 GiB at 512 B/sector; 13,434,880 × 512 = 6,878,658,560 B; capacity **inferred**, nominal 8 GB class **open**)
  registers as **DSK0** under the `MMC block storage driver`
  and carries the boot/OS layer (the NK image loads from it) plus the
  **system apps at `\SD2\APL\`** and system data at `\SD`. The **ATA hard
  drive** (HGST `HEJ423220H9E300`, 190782 MB; binary-unit conversion ≈186.31 GiB, **inferred**, ATA password RevCode
  0006) registers as **DSK2** and carries the **HDD volumes** — `NHDDMounter`
  renames its Part00–Part08 to HDD1–HDD9 (maps, the Qt app tree,
  AddressBook, …). Device bindings **proven** (measured); HDD3/HDD4 contents
  remain **inferred/prior knowledge**. See §4.1.
- **Revision / mics:** the reference unit's measured Cortex-A15 (Main-CPU bullet
  above) indicates a **3.1 or 3.2** revision under the owner's per-revision
  mapping (3.0 = Cortex-A9) — **inferred**; 3.1-vs-3.2 stays **open** (HWS3
  `32141084` is absent from the public P/N↔MY table).

```mermaid
flowchart TB
  subgraph UNIT["IHU unit - Mitsubishi/Melco (supplier 0085)"]
    CPU["Main CPU: ARM Cortex-A15 ARMv7-A (proven)"]
    RAM["RAM ~2 GB (proven)"]
    EMMC["SEM08G eMMC, DSK0: boot/OS + system apps (proven)"]
    ATA["ATA hard drive (HGST ~186GB, DSK2): HDD1-HDD9 (proven)"]
    MIC["Mic array: analog 3.0/3.1, digital 3.2 (inferred)"]
    DISP["Portrait display, 768x1024 app canvas (proven)"]
    GPU["GPU: PowerVR Rogue G6400 (inferred)"]
    USBP["USB port (proven)"]
  end
  CAR["Car-side: CAN/VCM, DIM, mic harness (proven)"]
  NET["Wi-Fi client -> Volvo cloud (proven)"]
  CPU --- RAM
  CPU --- EMMC
  CPU --- ATA
  MIC --- CPU
  CPU --- DISP
  CPU --- GPU
  CPU --- USBP
  CAR --- UNIT
  NET --- UNIT
  classDef proven stroke:#2e7d32,stroke-width:2px;
  classDef inferred stroke:#f9a825,stroke-width:2px,stroke-dasharray:6 4;
  classDef open stroke:#c62828,stroke-width:2px,stroke-dasharray:2 4;
  class CPU,RAM,EMMC,ATA,DISP,USBP,CAR,NET proven;
  class MIC,GPU inferred;
```

Grade key — solid green border = proven · dashed amber = inferred · dotted red
= open. Node-label suffixes are authoritative if the diagram is copied as text.

### 3.2 GPU — PowerVR Rogue (Series6)

- **GPU family: PowerVR Rogue (Series6)** — the unit's own log export carries
  the driver stack names `ddi_rgx.dll` and `DRV_RGX.LOG` (RGX is the Rogue
  generation's kernel-driver naming; SGX is the previous generation) —
  **proven** (measured, the reference unit, `artifacts/ihu-logs/`) —
  `docs/updates/research-ihu-log-export.md`; detail in
  `docs/updates/research-powervr-rogue-precision.md`.
- **Model: R-Car H2 ⇒ PowerVR G6400** — the measured Cortex-A15 (§3.1) matches
  the Renesas R-Car H2 (dual A15); Renesas's own product page lists "PowerVR
  Series 6 G6400 (3D)" as the H2's GPU (its first automotive use), and
  Wikipedia rows the same pairing (R8A7790x, 4 clusters, 600 MHz) — the
  H2↔G6400 pairing is **proven** (Renesas primary source); that this unit's
  SoC is an H2 is **inferred** (community-sourced) —
  `research-powervr-rogue-precision.md` §5.
- **A community claim of "SGX on the R-Car H2"** is contradicted by the RGX
  log names and the Renesas/Wikipedia G6400 identification — treat as a doc
  error, not evidence — `research-powervr-rogue-precision.md` §5.
- **Precision behaviour (Rogue family): `lowp` and `mediump` share one fp16
  representation; `highp` is fp32** — IMG's own documentation ("Demystifying
  Precision"), plus published Rogue driver rows {15,15,10}/{127,127,23} —
  **proven** for the family, **inferred** for this unit (its DDK-reported
  rows are not yet extracted). The GLSL ES 1.00 spec's 8-bit-fixed `lowp`
  minimum is an SGX-era artefact, not Rogue behaviour —
  `research-powervr-rogue-precision.md` §2–4.
- **GL version string format:** IMG GLES drivers report
  "OpenGL ES <maj.min> build <branch>@<rev>" — **proven** (public GE8320
  report); the unit's own string is **open** (present in unit logs, not yet
  extracted) — `research-powervr-rogue-precision.md` §6.
- **Bench emulation:** the repo's WinCE bench carries a behaviour-level Rogue
  profile (`emulation/stubs/glremote/`, selected by `glhost --rogue` /
  `bench.py --gpu rogue`) that serves this precision set and quantizes
  `mediump`/`lowp` shader math to the fp16 grid — design in `adr/0005`,
  user-facing notes in `emulation/README.md`.

## 4. Storage and boot

- **OS on the eMMC; system apps on DSK0, maps/Qt apps on the ATA HDD** —
  **proven** from the boot/TWCFSFLT logs (§4.1). This supersedes the earlier
  community "OS on flash; HDD carries maps/apps" reading (r/CarHacking owner
  TechInTheCloud, 2023-08, pulled an SPA HDD image via SATA-password removal
  and reports "most of the OS image … loaded on the on board flash chip"; the
  image was never posted) — `docs/updates/research-ihu-dumps-executables-spa.md`
  row c1.
- **HDD2 = FAT32 map volume:** the Melco market map image (`MapImageSPA.*`)
  is a raw FAT32 dump of the IHU's HDD2 volume — **proven** —
  `docs/navigation/map-image-fat32.md` (Europe package EU_904: 63 files,
  CHECKSUM + DBINFO.ME + MelcoMapUpdateMain_SPA.dat + MapImageSPA.001..060,
  59.05 GiB total).
- **HDD3 = the Qt app tree:** packages live at `\HDD3\Qt\0x000000XX\` —
  **proven** (SDK + shell binaries) — `docs/apps/sensus-app-sdk.md` §1;
  layout in §6.
- **SBL (secondary program loader)** exists for low-level loading; OpenIHU
  claims an SBL + complete VBF reload files for IHU and OS — **proven**
  (claim recorded) / kit gated — `docs/RESEARCH.md`.
- **Disk access:** the hard drive carries an **ATA password** (log: `Passwd
  RevCode 0006`, `Unlock Password`) — **proven** (measured). The owner's model
  reads this as the drive being **encrypted**, so the key would have to be found
  to read or clone it rather than a paid unlock (owner-stated; **inferred**);
  the precise relationship between the ATA password and data encryption is not
  established. The "paid ATA unlock" in the community record (spaycetech
  519; same technique family on P2-era IAM units) is a different mechanism on
  other platforms — rows c2/c5. VIDA reload software
  is delivered as **encrypted packages**; VIDA scripts decrypt/unpack the
  individual VBFs — **inferred** (community) — row c2.
- **Not public:** no full SPA WinCE HDD image, no IHU/OS VBF reload files, no
  SBL/NK.nb0/EBOOT.nb0, no security-code list, no stock CarPlay/AA EXEs, no
  engineering-mode docs — **open** (not public; Power6/OrBit contact) —
  NEGATIVE list,
  `docs/updates/research-ihu-dumps-executables-spa.md`; the HDD-image owner
  (TechInTheCloud) is an identifiable human lever — same doc.


### 4.1 Storage topology — first-hand (log export)

The unit's boot log (`SER_MSG.LOG`) establishes **two internal block
devices**. The **eMMC** (`SEM08G`, `SectorNum 13434880` ≈6.87865856 GB decimal / 6.40625 GiB at 512 B/sector; 13,434,880 × 512 = 6,878,658,560 B; capacity **inferred**, nominal 8 GB class **open**) registers as **DSK0** under the `MMC block
storage driver`; it carries the
boot/OS layer (the NK image loads from it) and hosts the **SD, SD2 and SD3
volumes** — the system apps live at `\SD2\APL\`, system data at `\SD`. The
**ATA hard drive** (HGST `HEJ423220H9E300`, 190782 MB; binary-unit conversion ≈186.31 GiB, **inferred**, ATA password
RevCode 0006) registers as **DSK2** (`IsUsb=0`); the custom **`NHDDMounter`
/ `NHDDHandler`** renames its Part00–Part08 to volumes **HDD1–HDD9** and
mounts each. The device-to-volume **bindings** are
**proven** (measured, the reference unit); observed contents are **proven** only
where FILEMGR paths show them — HDD3/HDD4 contents remain **inferred/prior
knowledge**, and the OS-on-eMMC sequence is **inferred** because ring order is
not chronological.

**"HDDn" is a mount name carried by `NHDDMounter`.** The logs place these
volumes on the **ATA hard drive** (HGST, DSK2) — a physical drive — not on
the eMMC. `HDD2`/`HDD3` are the mount labels the shell and apps use
regardless of the underlying medium.

**Observed volume contents** (`FILEMGR.LOG`; detail in
`docs/updates/research-ihu-log-export.md` §5) — **proven** (measured, the reference unit):

| volume | contents observed |
|---|---|
| `HDD1` | not observed in this export — **open** |
| `HDD2` | `MAP_DATA\EU` base + extensions (`EU_UR171/172/200/264`), `Inc*`, `.trash` |
| `HDD3` | Qt app tree (`Qt\0x000000XX`) |
| `HDD4` | Gracenote `CDDB\LocalDB` |
| `HDD5` | `AddressBook`, `MapUpdate`, `Navi\MDM` |
| `HDD6` | `ScreenShots_log` (256-slot ring), `Diag\_Simulate_log`, `BROWSER\DustBox` |
| `HDD7` | `OTA\Accessory\New` |
| `HDD8`, `HDD9` | mounted, contents not observed — **open** |
| `\SD` | eMMC system-data volume on DSK0 in this export (TWCFSFLT: vol=SD, store=DSK0:), not a USB stick; contents: map staging `Navi\MDM`, `Telematics\CSB`, `AddressBook` |
| `SD2` | eMMC/DSK0 system-data volume in this export (TWCFSFLT: vol=SD2, store=DSK0:), not a USB stick; observed system-app path for QtArbiter.ini — binding **proven**, contents/role **open** |
| `SD3` | eMMC/DSK0 system-data volume in this export (TWCFSFLT: vol=SD3, store=DSK0:), not a USB stick; observed ASR/TTS model paths — binding **proven**, contents/role **open** |

```mermaid
flowchart TB
  EMMC["SEM08G eMMC, DSK0: boot/OS + system apps SD2/SD (proven)"]
  ATAHDD["ATA hard drive (HGST ~186GB, DSK2) (proven)"]
  NM["NHDDMounter renames ATA-HDD Part00-08 -> HDD1-HDD9 (proven)"]
  H1["HDD1 - contents unobserved (open)"]
  H2["HDD2 - map data EU (proven)"]
  H3["HDD3 - DSK2 binding proven; Qt app tree contents inferred/prior knowledge"]
  H4["HDD4 - DSK2 binding proven; Gracenote CDDB contents inferred/prior knowledge"]
  H5["HDD5 - AddressBook / Navi MDM (proven)"]
  H6["HDD6 - ScreenShots_log / Diag (proven)"]
  H7["HDD7 - OTA Accessory (proven)"]
  H8["HDD8 - contents unobserved (open)"]
  H9["HDD9 - contents unobserved (open)"]
  SD["SD on eMMC/DSK0 - system data volume (proven)"]
  SD2["SD2 on eMMC/DSK0 - binding proven; contents open"]
  SD3["SD3 on eMMC/DSK0 - binding proven; contents open"]
  ATAHDD --> NM
  NM --> H1
  NM --> H2
  NM --> H3
  NM --> H4
  NM --> H5
  NM --> H6
  NM --> H7
  NM --> H8
  NM --> H9
  EMMC --> SD
  EMMC --> SD2
  EMMC --> SD3
  classDef proven stroke:#2e7d32,stroke-width:2px;
  classDef open stroke:#c62828,stroke-width:2px,stroke-dasharray:2 4;
  class NM,H2,H5,H6,H7,SD,EMMC,ATAHDD proven;
  classDef inferred stroke:#f9a825,stroke-width:2px,stroke-dasharray:6 4;
  class H3,H4 inferred;
  class SD2,SD3 open;
  class H1,H8,H9 open;
```

```mermaid
flowchart TB
  PWR["Power / wake - unit boots (proven)"]
  SBL["SBL secondary program loader (inferred: recorded claim, kit gated)"]
  BOOT["EBOOT / NK.nb0 boot files (open: not public)"]
  OS["Windows CE 7 NK on eMMC/DSK0 (inferred: separate ring records, chronology open)"]
  MOUNT["Mounts HDD1-HDD9 via NHDDMounter (proven)"]
  APPS["Qt shell + apps launch (proven)"]
  PWR --> SBL
  SBL --> BOOT
  BOOT --> OS
  OS --> MOUNT
  MOUNT --> APPS
  classDef proven stroke:#2e7d32,stroke-width:2px;
  classDef inferred stroke:#f9a825,stroke-width:2px,stroke-dasharray:6 4;
  classDef open stroke:#c62828,stroke-width:2px,stroke-dasharray:2 4;
  class PWR,MOUNT,APPS proven;
  class OS inferred;
  class SBL inferred;
  class BOOT open;
```

Grade key as §3. The boot chain is deliberately mostly inferred/open — the
sequence is standard WinCE and the boot files are not public; the NK-on-eMMC
step is **inferred** from separate ring records (ring order is not
chronological, §4.1), while SBL and the public boot files remain inferred/open.

## 5. OS and runtime

- **OS: Windows Embedded CE 7, ARMv7** — **proven** (PE32 CE executables,
  COFF machine 0x01C2, MSVC/eVC C++ ABI, `coredll.dll` ordinal imports —
  binary RE of `WikiLocations.exe`, `IVIExtension.dll`, `QtVictoriaIF.dll`,
  `QtArbiter.exe`) — `docs/RESEARCH.md`; platform table
  `docs/apps/sensus-app-sdk.md` §1.
- The "QNX" claim circulating on forums is contradicted by this binary
  evidence; `NK.EXE` (the WinCE kernel process) in the observed process
  inventory corroborates CE7 — **proven** — `docs/apps/sensus-app-sdk.md`
  §1.1.
- **Observed process inventory (~40 processes, AMI console dump of a running
  unit, 2026-12-09)** — **proven** (observed) — full list in
  `docs/apps/sensus-app-sdk.md` §1.1 (screenshot:
  `artifacts/ihu_ami_process_dump.png`), incl. `NK.EXE`, `shell.exe`,
  `udevice.exe`, `servicesd.exe`, `GweUser.exe`, `Perf_log.exe`,
  `NEventWatcher.exe`, `HMImanager.exe` (largest HMI process, ~241 MB
  mapped), `VehicleFunction.exe`, `CamRecv.exe`, `Navi.exe` (~142 MB), `BT.exe`,
  `Player.exe`, `Radio.exe`, `UGW.exe`, `CommManager.exe`, `TEL.exe`,
  `ADB.exe`, `WLAN.exe`, `Telematics.exe`, `Communication.exe`,
  `DIMmanager.exe`, `QtArbiter.exe`, `QtPreloader.exe`, `AndroidAuto.exe`,
  `Messaging.exe`, `Browser.exe`, `OTAManager.exe`, `MapUpdate.exe` (the USB
  map updater), `Diag.exe`, `FileCleaner.exe`, `HFDebugIF.exe`, `WatchDog.exe`
  (totals ~545 MB mapped / ~3.7 GB across processes).


- The inventory contains **no telnet/SSH/FTP/SMB server process** — consistent
  with the measured inbound-TCP silence (§7) — **proven** (observed +
  measured) — `docs/apps/sensus-app-sdk.md` §1.1 +
  `docs/updates/ihu-inplace-access.md`. `ADB.exe` appears — verify before
  relying on it (unconfirmed).
- **Dev access as observed by sls13n** (their unit, not necessarily ours):
  telnet daemon port 23; `shell.exe -c gi proc` lists processes, `kp <slot>`
  kills one; app logs at `\Temp\<App>.log`; IHU filesystem mounted as `Z:\`
  with `Z:\HDD3` for the Qt tree; deploy via an (untracked)
  `Invoke-CeAppDeploy.ps1` — **proven** (their device logs) —
  `docs/RESEARCH.md` (sls13n section). **The reference unit measures TCP-silent** (§7),
  so telnet/shares are not stock-visible on it — **proven** (measured) —
  `docs/updates/ihu-inplace-access.md`.


- **Log-export corroboration (2026-11-03 export, ~50 processes):** the
  refreshed inventory adds `Spotify.exe`, an `mdns.exe` daemon, and confirms
  `AndroidAuto.exe` dispatching events as a **native WinCE process** on this
  type-225 unit — **proven** (observed) —
  `docs/updates/research-ihu-log-export.md`. This extends, not replaces, the
  AMI dump above.
- **Rendering:** Qt Quick renders via **OpenGL ES** (log references
  `opengl`/`gles`; `CLS_GLES.LOG`) — **proven** (observed) — relevant to any
  stand-in/bench that must reproduce the HMI.

```mermaid
flowchart TB
  NK["Windows CE 7 kernel: NK.EXE (proven)"]
  SVC["System services: servicesd, udevice, CommManager, WatchDog, Diag (proven)"]
  VEH["Vehicle integration: VehicleFunction, DIMmanager, CamRecv, Telematics, BT (proven)"]
  QA["QtArbiter.exe (proven)"]
  QP["QtPreloader.exe (proven)"]
  HMI["HMImanager.exe (proven)"]
  APPS["Qt 5.1.1 apps in HDD3 Qt slots: Navi, Radio, OTAManager, MapUpdate (proven)"]
  NATIVE["Native WinCE: AndroidAuto.exe, Spotify.exe (proven)"]
  MDNS["mdns.exe daemon (present, wire behaviour open)"]
  IFACE["Shell handshake: IVIExtension.dll -> QIVIBuiltInSystemUI (proven)"]
  GL["Qt Quick via OpenGL ES (proven)"]
  NK --> SVC
  NK --> VEH
  SVC --> QA
  QA --> QP
  QP --> HMI
  HMI --> APPS
  HMI --> NATIVE
  HMI --> MDNS
  APPS --> IFACE
  GL --> APPS
  classDef proven stroke:#2e7d32,stroke-width:2px;
  classDef open stroke:#c62828,stroke-width:2px,stroke-dasharray:2 4;
  class NK,SVC,VEH,QA,QP,HMI,APPS,NATIVE,IFACE,GL proven;
  class MDNS open;
```

Grade key as §3. This diagram replaces the earlier coarse OS/runtime sketch;
its external interfaces (vehicle, Wi-Fi, cloud) now live in the §3 hardware
diagram and its storage in §4.1.

## 6. App platform and shell

- **App platform: Qt 5.1.1** (`QtVersionRequirement = 511`), QML-based apps —
  **proven** — `docs/apps/sensus-app-sdk.md` §1/§2.2.
- **Shell: `QtArbiter.exe`** discovers/launches apps from `ManifestFile.ini`
  (`[AppMng] CreateProcess(%s %s)`); `QtPreloader.exe` + `HMImanager.exe` form
  the rest of the shell stack — **proven** — `docs/apps/sensus-app-sdk.md`
  §1/§1.1.
- **App packaging:** numbered slots `\HDD3\Qt\0x000000XX\`, each with `app\`
  (`<Name>.exe`, `ManifestFile.ini` FormatVersion 4, `icon.png`, `tile.png`,
  `qml\main.qml`, copied `SpaComponents\` framework module, `languages\*.qm`
  — 29 locales) and `data\` (writable state) — **proven** —
  `docs/RESEARCH.md`, `docs/apps/sensus-app-sdk.md` §1/§2.2. Manifest fields
  that matter: `PackageID` (determines the slot dir), `ViewProcessName` (must
  match the EXE), `UseApplicationMemory`, icon paths, localisation sections —
  `docs/apps/sensus-app-sdk.md` §2.2.
- **Stock app inventory** (Download Center apps, observed PackageIDs):
  Glympse `0x02` … VoiceNote `0x42`; sls13n examples use `0x7B`; the
  third-party range `0x80–0xFF` is a lab convention (whether the production
  shell accepts an unused PackageID without Volvo signing is **open**) —
  **proven** (observed) — `docs/apps/sensus-app-sdk.md` §1.1;
  `docs/PLAN.md` open question 4.
- **Shell integration API:** `IVIExtension.dll` → `QIVIBuiltInSystemUI`
  (wrapping `QVICIFBuiltInSystemUI`) — the entire shell handshake surface is
  6 imports: ctor, `requestGetStartUpInformation`, `getWidgetAttribute`,
  `reportWillSetWidgetStateCompleted`, `reportDidSetWidgetStateCompleted`,
  `requestSwitchImageOperationOnTile`; flow: shell notifies the app
  (`notifyWillSetWidgetState`/`notifyDidSetWidgetState`) → app applies the new
  `SystemUI_LayoutInfo` → app reports completion — **proven** (RE-verified
  against both prebuilt sensus-sdk example EXEs, REA 7.0.0) —
  `docs/apps/sensus-app-sdk.md` §2.1.
- **Geometry:** app canvas `SpaApplicationArea` is a fixed 768×1024 root;
  `SpaFullscreenView` is a 758×828 container at y=84; HMI layout state 4 →
  `RenderStateFullscreen(3)`, state 5 → `RenderStatePageGroupView(2)` —
  **proven** — `docs/RESEARCH.md`, `docs/apps/sensus-app-sdk.md` §1.
- **Filesystem access for apps:** SDK apps use QDir/QFileInfo/QFile + native
  `CreateFileW`; `FrameworkObject.fileAccessability` defaults **true** in the
  shipped SDK sources; the path resolver accepts absolute paths —
  **inferred (strong)** for running apps, **proven** for the SDK sources —
  `docs/updates/research-custom-app-vbf-file-export.md` (verdict table; SDK
  sources under `vendor/sensus-sdk/sdk/spa/src/`). The OPEN crux: whether a
  running app can see + write the **USB-stick volume** (zero USB mentions in
  the SDK) — `docs/updates/research-custom-app-vbf-file-export.md`.
- **Public SDK:** sls13n/sensus-sdk is the only public WinCE-7-ARM binary
  corpus (reconstructed headers, `ce7-arm` import-lib stub, `sdk/spa/` runtime
  with a metaobject-parity `SpaApplicationViewer` — 33 properties / 104
  methods / 32 signals — plus example apps that ran on real hardware).
  **No LICENSE file** → reference/learning material — **proven** —
  `docs/RESEARCH.md` (sls13n section). Build recipe: VS2008 (vC9) + Toradex
  Qt 5.1.1 CE7-ARM qmake + nmake.
  **Updated 2026-12-23:** the SDK remains the only public WinCE-7-ARM
  **application** corpus; sls13n/sensus-ihu adds public WinCE-7-ARM
  **utility** EXEs (CopyFile, ProcessRunner, Reg, certce, plus a WinCE7
  console cmd.exe/console.dll replacement), and x119/OpenIHU now ships
  `sdk/` under MIT — sources + toolchain docs, **no prebuilt EXEs**. A
  public concrete Qt-on-WinCE7 build recipe exists at
  sls13n/qt-toradex-wince7 (Toradex board, Qt **5.1.0**; the IHU's
  **5.1.1** is the factory-manifest requirement — exact unit build
  open). **proven** —
  `docs/updates/research-community-opensource-repos.md`.
  The OpenIHU SDK builds on sensus-sdk but does not contain it; sensus-sdk
  stays the upstream for the Qt view executable (`sdk/README.md` Credits in
  x119/OpenIHU) — **proven**.
- **Stock CarPlay/AA:** a separate component (`AndroidAuto.exe` in the
  inventory; OpenIHU lists "Android Auto and CarPlay" among the IHU
  executables); renders in a small window on the portrait screen; Volvo's
  official reply (quoted 2025-04): stock Sensus CarPlay has no
  portrait-fullscreen support, newer CarPlay versions have software/hardware
  requirements Sensus does not meet, AAOS conversion "not offered and
  technically unfeasible" — **proven** (Volvo reply recorded) —
  `docs/updates/research-ihu-dumps-executables-spa.md` row c1;
  `docs/RESEARCH.md`.

## 7. Connectivity and network behaviour

All measured on the reference unit across 20+ captures (Dec 2026); primary source
`docs/updates/capture-analysis.md` (§2 findings by series, §3 cross-cutting
fingerprints) unless noted.

- **WiFi join:** the unit joins an AP we host (SSID + WPA PSK typed once; it
  rejoins subsequent runs without retype) — **proven** —
  `docs/updates/ihu-inplace-access.md` rows 18–19. Its client MAC
  (`[MAC]`, withheld) is **globally unique** (first octet U/L bit = 0;
  the EUI-64 form is the U/L-flipped copy) and
  byte-identical across 19 of 21 captures — so "the unit hides its real WLAN
  MAC" is re-graded **open** (corrected 2026-12-21; the earlier
  "locally-administered (randomized)" label was wrong). On the car's own
  network it leases from `192.168.55.0/28` (router `192.168.55.1`) —
  **proven** — `docs/PLAN.md`.
- **DHCP fingerprint:** option 60 vendor class `udhcp 1.24.1` (BusyBox
  DHCP-client fingerprint on a WinCE 7 unit — BusyBox-derived network
  component **inferred**); option 55 param-req `[1,3,6,12,15,28,42]` (28
  undecoded — **open**); option 61 client-id `[01+MAC]`; option 12
  hostname `ISTA-VCC[...]` — `ISTA-` prefix plus a 20-char string
  consistent with a VIN-derived unit identifier (**inferred**; exact split
  open — compare against the car's VIN) — **proven** (measured) —
  `docs/updates/capture-analysis.md` §3.
- **TLS — two distinct stacks:** three hello size classes from the unit —
  97 B legacy (`:443`, **no SNI**, ×355), 517 B modern (`:443`, SNI
  `1.cep…`/`cepdld…`, ×63), 307 B (`:8883` MQTT, **no SNI**, ×13), plus one
  129 B outlier (`:443`) — **proven** (measured) —
  `docs/updates/capture-analysis.md` §3. The legacy class sends no SNI at
  all → server-side IP-based routing/pinning **inferred**.
- **Pinned trust:** `TLSV1_ALERT_UNKNOWN_CA` alert legs against self-signed
  certs — the unit validates the chain against its own CA store, so
  self-signed MITM is dead for it — **proven** (measured) —
  `docs/updates/capture-analysis.md` §2 (E-* runs).
- **CENP chain + MQTT:** the unit walks `cnep → cnep.prod.c3 → ELB` CNAME
  chains; `:8883` carries MQTT (307 B hello class to 52.17.121.192,
  99.81.215.160, 46.51.166.40); **`:443` gates the `:8883` MQTT leg** (the
  MQTT leg only fires after the :443 app-gateway handshake succeeds) —
  **proven** (measured) — `docs/updates/capture-analysis.md` §2/§3.
  `cepdld` is a distinct download endpoint name (×1,568 in E-225703).
- **Server-side identity binding:** IHU↔Volvo servers use **TLSv1.2**;
  download requests carry the **VIN**; Volvo matches VIN↔IHU unique number
  and blocks on mismatch — **inferred** (community Wireshark capture,
  spaycetech 519) — `docs/updates/research-ihu-dumps-executables-spa.md` row
  c2; dealer-side config-match enforcement against Volvo PIE servers —
  **proven** (forum manifesto recorded) — row c4.
- **Inbound TCP: silent unit-wide.** Full 1–65535 sweep (2026-12-16, ~17 min)
  → no RST, no reply, no ICMP port-unreachable; re-proven at scale inside
  E-132534 (65,535 distinct dstports, all SYN-only); the unit never dialed
  our AP address over TCP in any capture; the filter is protocol-agnostic —
  **proven** (measured, bounded: generic probes only; protocol-specific UDP
  probes pending) — `docs/updates/ihu-inplace-access.md` rows 19–21 +
  `docs/updates/capture-analysis.md` §3.
- **DNS behaviour:** full recursive walk — root servers (by name AND by IP),
  gTLD servers (`192.x.30` family = `a–k.gtld-servers.net`, PTR-proven),
  authoritative NS (`ns-*.awsdns-*`) queried directly by name, CNAME chains
  followed; retries unresolvable names in storms (cnep ×137,459 in one run);
  caches nameservers across networks (kept querying the old iPhone gateway
  `172.20.10.1` while on our AP); queries CSC's NS **directly by IP**
  (`204.74.66.1` = `udns1.cscdns.net`, `204.74.111.1` = `udns2.cscdns.uk`,
  PTR-proven) when its resolver isn't satisfied — **proven** (measured) —
  `docs/updates/capture-analysis.md` §2/§3.
- **Cached-IP behaviour:** after a session with real DNS, the unit dials
  cached endpoints with NO fresh DNS (e.g. TCP `52.18.243.11:443`, SYN ×3 per
  connection) — **proven** (measured) — `docs/updates/capture-analysis.md` §2
  (E-214313).
- **Boot-time FTP placeholder:** exactly one 0-byte SYN to `192.0.32.9:21`
  per run — a boot-time placeholder; destination meaning **open** (the address
  is in neither RFC 5737 TEST-NET-1 nor RFC 1918 — range label corrected
  2026-12-21) — **proven** (across C/E runs) — `docs/updates/capture-analysis.md` §2.
- **NTP:** the unit requests the NTP option (42) via DHCP but **zero NTP
  client traffic** in any capture — **proven** (measured; open: does it sync
  over its LTE path?) — `docs/updates/capture-analysis.md` §3.
- **IP stack:** TTL 64 for UDP, TTL 127 for TCP (two stacks or per-protocol
  defaults — **open**); link-local IPv6 via EUI-64 (EUI-64 of the client MAC
  `[MAC]`, proven), MLD + RS only, no DHCPv6, no global
  IPv6 — **proven** (measured) — `docs/updates/capture-analysis.md` §2/§3.
- **mDNS:** zero mDNS queries from the unit corpus-wide; the Dec-13
  `_smb._tcp.local` scan was **laptop-sent** (frame 85 `eth.src` = the
  laptop's MAC) — the unit's own mDNS behaviour is unobserved — **proven**
  (attribution corrected) — `docs/updates/capture-analysis.md` §2.

## 8. Update and delivery chain

```mermaid
flowchart LR
  CDN["Volvo delivery CDN (plain HTTP, no auth)"] --> BOOT["Bootstrap EXE per region slug"]
  BOOT --> MAN["Manifest XML (current.xml)"]
  MAN --> NODES["reloadedtech node list"]
  NODES --> PKG["Packages: map .enc (XOR + NDS), VBF speech/Gracenote, app updates"]
  PKG --> STICK["USB stick install (Volvo-blessed: maps, speech, Gracenote)"]
  PKG --> OTA["OTA / Download Center (apps)"]
  STICK --> IHU["IHU installs: base map first; VBF writes at loc offsets"]
  OTA --> IHU
```

- **The delivery side is fully open** — bootstrap EXE → manifest XML → node
  list → package files, plain HTTP, no auth — **proven** (verified end to
  end) — `docs/updates/research-ihu-files-shared-online.md` §(a) rows a1–a7:
  - `GET https://sensusupdate.volvocars.com/windows/spa/{slug}` → bootstrap
    EXE (2,452,424 B; russia 2,497,128 B); each embeds 5×24-hex ids, layout
    `[appPartner, vehiclePartner, mapPkg, uiPkg, appPkg]` (idx2 = the region's
    packageId) — **proven** — same doc +
    `docs/updates/research-ihu-dumps-executables-spa.md` row d6.
  - Manifest XML at `http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml`.
  - Node list at `…/nodes/<partnerId>.xml` (hosts `node9/10/12/15.reloadedtech.com`
    + `node14.rti-cdn.com`); package files at
    `http://<node>/packages/<partnerId>/<packageId>/<versionId>/<file>`.
  - **Sensus Update SPA v1.3.2** (the official updater itself): appPkg
    `54e40ff89bafa20b9035c67e` → `SensusCompressed.exe` (137,856 B, PE32 i386
    GUI) + `SensusCompressed.7z` (12,784,001 B) — **proven** — rows a6/a7;
    still v1.3.2 byte-identical across the 2026-12-17 → 2026-12-21 checks
    (no newer version) — `docs/updates/research-ihu-dumps-executables-spa.md`
    row d5.
  - Directory listing closed: `/`, `/manifests/`, `/packages/`,
    `/history.xml` → 403/404 (no "list all updates" endpoint) — **proven** —
    row a8.
- **Stock USB stick contract** (all four product classes flat at the stick
  ROOT, raw file names, no wrapper folder, one class per stick) — **proven** —
  `docs/updates/research-usb-install-package.md` (verdict table):
  - region increment = `<REGION>_<rel>.DBINFO` + `<REGION>_<rel>.zip`;
  - market image = `CHECKSUM` (540 B, 60 lines of 8-hex per-part CRC32) +
    `DBINFO.ME` + `MapImageSPA.001..060` + `MelcoMapUpdateMain_SPA.dat`
    (63 files);
  - speech = single `31494215AA.vbf`; Gracenote = single `31667039AA.vbf`
    (VBF ALONE — no side files on any stick except the market image's
    CHECKSUM).
  - Writer rules: FAT32/exFAT/NTFS; the stock tool never formats; raw writes
    at the manifest's `f.Path`; one image XOR regional set per stick;
    DBINFO.ME downloaded first as `.part`, renamed last — **proven** — same
    doc; detection matrix + blocked list in `docs/updates/ihu-usb-contract.md`.
- **VBF system updates are Volvo-blessed over USB:** speech + Gracenote ship
  through the same Sensus Update USB channel as single-file VBFs — **proven** —
  `docs/RESEARCH.md`; the Gracenote VBF (2,804,498,761 B, md5
  `F981540EDA60E9338B65A2B2F1CF3610`) is unchanged since 2017-05 — **proven** —
  `docs/updates/research-usb-install-package.md` §0.
- **VBF format:** v2.5 header is decoded plaintext; blob-chain container
  walked to exact EOF; `file_checksum` = CRC-32 (IEEE) over the blob region;
  `loc` = target-image offset; no signature fields on the SPA path —
  **proven** — `docs/updates/sensus-update-tool-analysis.md` §5.5,
  `docs/updates/vbf-ihu-install.md`, `docs/updates/research-usb-install-package.md` §0.
- **`0x10` payload codec: SOLVED** as Okumura LZSS EI=10/EJ=4 (proprietary
  Volvo "Convert HB2 to VBF" family; decoder is IHU-side; a verified unpacker
  remains **open**) — **proven** — `docs/updates/vbf-0x10-codec.md`.
- **Map `.enc` payload:** per-family repeating 8-byte XOR; the NDS-family key
  `921bb96a64e019af` proven across all 21 map members (zero runs + shared
  header + common trailer) — **proven** — `docs/RESEARCH.md` (§5.6);
  NDS container structure in `docs/navigation/nds-container.md`.
- **Install sequencing rules:** base map required first for USB map install
  (TJ 36745.1.1 — "installation will not start" without it); voice VBF
  installs BEFORE the map from the same stick (TJ 30991 — a type-256/P3-era
  instance; general detection order incl. the app branch remains **open**
  F2.1); factory reset gated on SW version + Total Upgrade (TJ 36507.2.0) —
  **proven** — `docs/updates/research-usb-install-package.md` (c)/(c') +
  `tjs/README.md`.
- **Volvo-supported app install = OTA / Download Center**, not USB: apps via
  Remote Update Service (TJ 30592, P3-era) + SPA software guide flowchart
  'Install and/or Update Apps in the Download Center' (TJ 31543.4.3); USB =
  system/voice/map updates only — **proven** —
  `docs/updates/research-custom-app-vbf-file-export.md` (addendum),
  `docs/updates/research-usb-install-package.md` (b). A `SENSUS_APP/` folder
  convention on the stick is **ours alone** (lab); sideload acceptance **open**
  (F2.5) — same docs. **2026-12-23 community update:** `madboydwg/vbf-usb-pack`
  (MIT) reports the unit's own software-download path installing an app from a
  single unsigned DATA/CDDB VBF at the stick root — an alternative that sidesteps
  the `SENSUS_APP/` convention; community finding, limited unit set, acceptance on
  our unit stays **open** (F2.5). See
  `docs/updates/research-community-opensource-repos.md` §6.
- **App-install server:** catalog is Volvo-server-driven (Power6); the
  Gracenote VBF target region has ZERO slack (no room for an injected config
  entry); feasibility of changing/adding the app server is
  PLAUSIBLE-BUT-UNPROVEN — config locus + TLS trust are the two open gates —
  **inferred** — `docs/updates/research-app-install-server.md`.

## 9. Car-side integration (pointers only)

Detail lives elsewhere; listed so the boundaries are explicit.

- DIM (12.3" driver display) via `DIMmanager.exe`; OpenIHU reports phone nav
  on the DIM as done (needs 12.3" cluster + Sensus Navigation) —
  `docs/RESEARCH.md`, `docs/updates/research-ihu-dumps-executables-spa.md`.
- Vehicle functions (`VehicleFunction.exe`), telematics (`Telematics.exe`),
  camera (`CamRecv.exe`), radio/TEL/BT — process inventory only —
  `docs/apps/sensus-app-sdk.md` §1.1.
- Car-side extraction tracks (in-place access, EEL stick, engineering mode)
  are operational material, not architecture: `docs/updates/ihu-inplace-access.md`,
  `docs/updates/ihu-file-export-design.md`, `docs/PLAN.md` Track G.

## 10. Open questions

Aggregated from the graded **open** items above (each links back to its
section):

1. CPU/RAM per WinCE IHU revision (§3) — the reference unit now measured
   (Cortex-A15, ~2 GB, §3.1); still **open** per revision (no public
   figures, no P/N↔MY table).
2. OTA/LTE NTP sync (§7) — zero NTP on captured networks; unknown over LTE.
3. DHCP option 28 meaning (§7) — undecoded.
4. TTL 64/127 split (§7) — two stacks or per-protocol defaults.
5. `192.0.32.9:21` boot placeholder destination meaning (§7).
6. CSC-NS-by-IP: hardcoded or cached (§7).
7. The unit's own mDNS behaviour (§7) — an `mdns.exe` daemon IS present in the
   process list (log export), but its wire behaviour remains unobserved
   corpus-wide. See `docs/updates/research-ihu-log-export.md` §9.
8. Inbound-TCP enablement (§7/§5) — no telnet/SMB listening stock; eng-mode
   activation for SPA undocumented publicly.
9. App filesystem → USB-stick visibility/write (§6) — the export crux.
10. USB sideload acceptance of `SENSUS_APP` (§8) — F2.5.
11. VBF `0x10` verified unpacker (§8) — codec solved, unpacker open.
12. System-side artifacts (§4) — HDD image, VBF reload files, SBL, codes,
    eng-mode docs: not public; gated behind OpenIHU/Power6 contacts.
13. Production-shell PackageID acceptance without Volvo signing (§6).
14. eMMC-vs-ATA device roles (§3.1/§4.1) — resolved from the boot log: the
    eMMC (DSK0) carries the boot/OS + system apps, the ATA hard drive (DSK2)
    carries HDD1–HDD9. Remaining open: HDD1/HDD8/HDD9 contents unobserved.

## 11. Source map

| Section | Primary backing docs (detail lives there) |
|---|---|
| §2 platform | `docs/RESEARCH.md`, `docs/apps/sensus-app-sdk.md` §1, `tjs/README.md`, `docs/updates/research-no-mechanical-file-export.md` |
| §3 hardware | `docs/updates/research-ihu-dumps-executables-spa.md` (h1/h2/h6/h7/c2/c11), `docs/RESEARCH.md`, `docs/updates/research-ihu-log-export.md` |
| §4 storage/boot | `docs/updates/research-ihu-dumps-executables-spa.md` (c1/c2/c5), `docs/navigation/map-image-fat32.md`, `docs/apps/sensus-app-sdk.md` §1, `docs/updates/research-ihu-log-export.md` |
| §5 OS/runtime | `docs/RESEARCH.md`, `docs/apps/sensus-app-sdk.md` §1/§1.1/§2.1, `docs/updates/ihu-inplace-access.md`, `docs/updates/research-ihu-log-export.md` |
| §6 app platform | `docs/apps/sensus-app-sdk.md` §1/§2, `docs/RESEARCH.md`, `docs/updates/research-custom-app-vbf-file-export.md` |
| §7 network | `docs/updates/capture-analysis.md` §2/§3, `docs/updates/ihu-inplace-access.md`, `docs/updates/ihu-connected-services-dns.md`, `docs/updates/research-ihu-dumps-executables-spa.md` (c2/c4) |
| §8 updates | `docs/updates/research-ihu-files-shared-online.md`, `docs/updates/research-usb-install-package.md`, `docs/updates/ihu-usb-contract.md`, `docs/updates/sensus-update-tool-analysis.md` §5, `docs/updates/vbf-ihu-install.md`, `docs/updates/vbf-0x10-codec.md`, `docs/updates/research-app-install-server.md` |
| §9 car-side | `docs/RESEARCH.md`, `docs/updates/research-ihu-dumps-executables-spa.md`, `docs/updates/ihu-inplace-access.md` |

Conventions: artifacts (`artifacts/...`) are cited by name only (gitignored,
not redistributed); public URLs live in the TJs (`tjs/`) and the cited docs'
source lines; the public-repo version of this doc will cite public URLs only
and carry the scope/legal-stance note.

Freshness check 2026-12-21 (two web searches — NR-0V/NR-1V hardware; part
numbers 32247896/32343488): **no material change** vs the 2026-12-21 research
pass (`docs/updates/research-ihu-dumps-executables-spa.md`); hits were noise
(bench-tester listings, unrelated VCM threads). The repo record is the
baseline; re-run this check before treating §3 as current.
