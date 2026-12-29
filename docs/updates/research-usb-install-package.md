# research-usb-install-package.md — The complete SPA Sensus USB-stick install package: exact stick-root layout per product class, detection/acceptance rules, and the recommended combined layout

**Question:** What is a COMPLETE SPA Sensus USB-stick install package per the stock contract — the exact
stick-root layout per product class — and what should OUR combined package look like (Gracenote VBF as
carrier + installer + FileExport app under the `SENSUS_APP` convention)?

**Scope / target:** Volvo SPA-platform WinCE 7 / Qt 5.1.1 Sensus IHU.
Baseline cited, not re-derived: `docs/updates/ihu-usb-contract.md` (detection matrix + F2 blocked list),
`docs/updates/sensus-update-tool-analysis.md` §5 (delivery chain, CHECKSUM, VBF),
`tools/sensus_update.py` cmd_usb + StickPolicy, `docs/updates/research-app-install-server.md`
(Gracenote-carrier feasibility, ZERO target slack), `docs/apps/sensus-app-sdk.md` §9.4 (SENSUS_APP
convention), `apps/FileExport_app/build/package.json` (sensus-package-v1, package_id 0x00000080).
The parallel first-version package being built this session: `usb-package/v1/` (README.md + assemble.sh).

**Date:** 2026-12-19. Grades: **PROVEN** (fetched/measured/in-repo evidence), **INFERRED** (reasoned from
evidence), **CLAIM** (secondhand, not independently sourced), **OPEN** (needed, unresolved),
**NEGATIVE** (searched, absent).

**Provenance:** fresh clone of `bwesterb/volvo-sensus16-maps` (stock stick-writer source, Go — P3-era but
the layout convention; 8 files saved under `artifacts/research/usb-install-package/`). TJ 36745.1.1
extracted from `tjs/` (2023 TJ — base-map-first rule). Saved manifests re-verified (Benelux increment,
EU_904 image, Gracenote, P3 MCA contrast) and the CHECKSUM bytes re-measured (540 B, 60 lines, line 1
`fb00a43c`). Corpus-wide grep for `SENSUS_APP` + app-branch evidence: NEGATIVE outside the lab. Two fresh
web searches surfaced no new public pages. All sources saved under `artifacts/research/usb-install-package/`
(listed in §7).

## TL;DR — verdict table

| Sub-question | Verdict | Grade |
|---|---|---|
| (a) Stock stick-root layout per product class | Four classes, ALL flat at the stick ROOT, raw file names, no wrapper folder: (i) region increment = `<REGION>_<rel>.DBINFO` + `<REGION>_<rel>.zip` (split `_of_N` for large regions); (ii) market image = `CHECKSUM` + `DBINFO.ME` + `MapImageSPA.001..060` + `MelcoMapUpdateMain_SPA.dat` (63 files); (iii) speech = single `31494215AA.vbf`; (iv) Gracenote = single `31667039AA.vbf`. No manifest side-file on any stick; a CHECKSUM side-file exists ONLY with market images | **PROVEN** |
| (a') Writer/filesystem rules | FAT32/exFAT/NTFS; stock tool never formats; empty stick instructed; raw writes at the manifest's `f.Path` (root for SPA); one image XOR regional set per stick (writer-side `checkMix`); DBINFO.ME downloaded first as `.part`, renamed last; old releases removed first; read-back verification after write | **PROVEN** |
| (b) App branch / `SENSUS_APP` outside the lab | No public evidence of ANY app folder convention on the stick. `SENSUS_APP` appears only in lab files. Community matrix: apps = OTA/Download Center only. The commercial product (ihudeployment.com) = partner install + OTA updates, no USB route | **NEGATIVE** (external); sideload acceptance **OPEN** (F2.5) |
| (c) Detection order map-vs-VBF-vs-app | One documented instance: voice-control VBF installs BEFORE the map from the same stick (TJ 30991, type 256, `/spa/map/` download URL). Writer-side: image XOR regional. General order incl. the app branch | **OPEN** (F2.1); the voice-before-map instance **PROVEN** |
| (c') Acceptance/verification per class | Map: base map required first (TJ 36745.1.1 — "installation will not start" without it), newer-version + area-compatibility gates (Volvo article), all-zero `//Signature` (no signature enforcement — absence proven), CHECKSUM = per-part CRC32. VBF: no signature fields (absence); `file_checksum` CRC-32. App: unsigned EXEs ran in lab; production shell verification open | map rules **PROVEN**; system/app verification **OPEN** (F2.2) |
| (d) Gracenote/speech USB stick contents | VBF ALONE — the manifest lists exactly one file; no CHECKSUM, no DBINFO, no manifest side-file. Integrity data (`<checksums>`) rides INSIDE the manifest, not on the stick | **PROVEN** |
| (e) Recommended combined layout | `31667039AA.vbf` at root verbatim (stock carrier) + `SENSUS_APP/` alongside (our convention, acceptance OPEN) + `CHECKSUM` as our integrity side-file (stock CHECKSUM is market-image-only — the adaptation is our convention) | carrier **PROVEN**; `SENSUS_APP` **OPEN**; CHECKSUM adaptation **INFERRED-safe** |

**Bottom line:** the stock contract is fully described by the manifests + the stock writer source: every SPA
product is a set of raw files at the stick ROOT, one product class per stick, no manifest/checksum
side-files except the market image's CHECKSUM (per-part CRC32). No public evidence anywhere of an app
branch or an app folder convention — `SENSUS_APP` is ours alone, and its stick acceptance is the open
question (F2.5). For the combined package: the Gracenote VBF at root is the only Volvo-blessed element;
`SENSUS_APP/` alongside it is a reasoned extension (folders on the stick are not alien — P3-era packages
used them — but no stock SPA package ships one), and a CHECKSUM side-file is our integrity adaptation of
the stock map-path convention. Everything else (order, signature enforcement on the VBF/app path, whether
the IHU tolerates unknown stick contents) stays OPEN pending the G-track IHU binaries.

## 0. Baseline (cited, not re-derived)

- **Detection matrix + F2 blocked list** — `docs/updates/ihu-usb-contract.md` §1/§5: region increment
  (DBINFO+zip `.enc`), market image (MUD `EU_904`, all-zero `//Signature`), system VBF (single
  `<part>.vbf`, `sw_part_type=EXE`, `ecu_address=0x1201`), `SENSUS_APP/` OPEN. F2.1 = detection order,
  F2.2 = signature rules per class, F2.5 = sideload acceptance.
- **Delivery chain** — `docs/updates/sensus-update-tool-analysis.md` §5: bootstrap EXE
  (`GET https://sensusupdate.volvocars.com/windows/spa/{slug}`) → manifest XML
  (`cache.manifests.reloadedtech.com`) → node list → package files, plain HTTP no auth. CHECKSUM = 540 B,
  60 lines of 8-hex per-part CRC32 (market images only). VBF header `file_checksum` = CRC-32 IEEE over the
  blob region; no signature fields on the SPA path.
- **Stick writer** — `tools/sensus_update.py` cmd_usb + StickPolicy: raw files to stick ROOT (no wrapper
  folder), never formats, hard-blocks non-FAT32/exFAT/NTFS (`STICK_FSTYPES = {"vfat","exfat","ntfs"}`,
  line 54), warns on non-empty stick. Replicate, don't improve.
- **Gracenote carrier** — `docs/updates/research-app-install-server.md`: `31667039AA.vbf` re-downloaded
  (2,804,498,761 B, md5 `F981540EDA60E9338B65A2B2F1CF3610`, unchanged since 2017-05); target region
  ZERO slack; app install = Download Center/OTA; no USB app path documented.
- **App package** — `apps/FileExport_app/build/package.json`: format `sensus-package-v1`,
  `package_id` `0x00000080`, target `HDD3\Qt\0x00000080`, 5 files + `FileExport.exe` PENDING (Windows
  toolchain).
- **SENSUS_APP convention** — `docs/apps/sensus-app-sdk.md` §9.4: `<stick>/SENSUS_APP/{package.json,
  README.txt, 00000080/{app,data}}`; what the IHU does with it is the open question.
- **Parallel build** — `usb-package/v1/`: stock Gracenote VBF verbatim + `SENSUS_APP/` + CHECKSUM (our
  integrity manifest, 8-hex CRC32 lines); assemble.sh mirrors cmd_usb behaviour.

## 1. (a) Stock stick-root layout per product class

### 1.1 The four classes — exact names, root vs folder, side files

All four product classes write **raw files at the stick ROOT** — the stock writer copies each manifest
file to `filepath.Join(dest, f.Path)` and every SPA manifest path is a bare filename (no `/`). No wrapper
folder, no manifest side-file. **PROVEN** (manifest file lists + writer source, §1.2).

| Class | Stick-root files (exact) | Side files | Grade |
|---|---|---|---|
| (i) Region map increment | `<REGION>_<release>.DBINFO` + `<REGION>_<release>.zip`; large regions split: `<REGION>_<release>_<N>_of_<M>.zip` parts + main zip. Benelux: `EU_UR146_BE-LU-NL_1560.DBINFO` (3,333 B) + `EU_UR146_BE-LU-NL_1560.zip` (1,294,528,841 B). Germany: `_of_02`/`_of_03` + main. Russia: `_of_02.._of_06` | NONE — no CHECKSUM, no DBINFO.ME, no manifest | **PROVEN** |
| (ii) Market map image | `CHECKSUM` (540 B), `DBINFO.ME` (33,496 B), `MapImageSPA.001..060` (60 × 1,073,741,824 B except part 060 = 54,673,408 B), `MelcoMapUpdateMain_SPA.dat` (184 B) — 63 files total (EU_904) | `CHECKSUM` = 60 lines of 8-hex lowercase CRC32 (line 1 `fb00a43c` — re-measured from the saved bytes); `DBINFO.ME` carries the `MapVersion=<name>_<release>` identification line | **PROVEN** |
| (iii) Speech (voice control) | `31494215AA.vbf` (1,998,633,702 B) — single file | NONE | **PROVEN** |
| (iv) Gracenote | `31667039AA.vbf` (2,804,498,761 B) — single file; manifest lists exactly ONE `<file path=…>` entry | NONE on the stick; per-chunk `<checksums>` ride INSIDE the manifest XML (server-side), chunksize 4,194,304 | **PROVEN** |

Sources: `artifacts/research/usb-install-package/manifest_region_benelux_eu_ur146.xml` (2 files),
`manifest_market_image_eu904.xml` (63 files), `manifest_gracenote_31667039aa.xml` (1 file),
`checksum_eu904_market_image.txt` (CHECKSUM bytes), `packages_catalog_snapshot.json` (layout fields per
product). Stock writer regexes (saved as `bwesterb_regions.go` / `bwesterb_disk.go`):

```go
var mapFileName = regexp.MustCompile(`^([A-Z]+_UR\d+_.+?)_\d+(?:_of_\d+)?\.(?:zip|DBINFO)(?:\.part)?$`)
imageFile = regexp.MustCompile(`^(\._)?(CHECKSUM|DBINFO\.ME|MapImageSPA\.\d+|MelcoMapUpdateMain_SPA\.dat)(\.part)?$`)
const imageInfo = "DBINFO.ME"   // the image's identification file
var mapVersionLine = regexp.MustCompile(`(?m)^MapVersion=(.+)_(\d+)\s*$`)
```

Note the `.part` convention: during download a file exists as `<name>.part` and is renamed to the final
name after verification; for a market image, `DBINFO.ME` is downloaded FIRST as `.part` and renamed LAST
(`fetchCmd`: "A map image's DBINFO.ME goes first, as a .part file, and becomes final last") — the rename
is the writer's completion marker. **PROVEN** (`bwesterb_main.go` fetchCmd).

### 1.2 Stock writer behaviour (what "complete package" means operationally)

From `bwesterb/volvo-sensus16-maps` (fresh clone, saved under
`artifacts/research/usb-install-package/bwesterb_*.go`; public URL
https://github.com/bwesterb/volvo-sensus16-maps):

1. **Raw to root** — each manifest file is fetched to `filepath.Join(dest, f.Path)`; SPA paths are bare
   filenames → stick root. No repack step. **PROVEN** (`bwesterb_main.go` fetchCmd).
2. **One image XOR regional set per stick** — `checkMix`: "a stick holds one [image]"; an image "needs a
   stick without regional maps"; regional maps "need a stick of their own". **PROVEN** (`bwesterb_main.go`).
3. **Filesystems** — `carFilesystems = {msdos, vfat, fat32, fat, exfat, ntfs, ntfs3, fuseblk}`
   (`bwesterb_stick.go`). Volvo SPA pages: "The USB memory needs to have one of the following formats:
   FAT32, NTFS or exFAT" (US article); TJ 30991: "empty USB memory stick (64GB) in one of the following
   formats: FAT32, NTFS or exFAT". **PROVEN**.
4. **Never formats; empty stick instructed** — the writer picks/removes stale files but never formats;
   Volvo pages + our StickPolicy replicate the "empty stick" instruction (warn, don't reformat).
   **PROVEN** (source + pages).
5. **Old releases removed first** ("the car already has its maps installed"), capacity checked before
   download, read-back verification after write ("All files verified"), `._*` AppleDouble files stripped
   (`removeAppleDouble`). **PROVEN** (`bwesterb_main.go`, `bwesterb_disk.go`).
6. **No manifest/checksum side-file is ever written to the stick** — the manifest XML and node list stay
   on `cache.manifests.reloadedtech.com`; only the package's `Files` land. **PROVEN** (source; no manifest
   file appears in any of the four manifests' file lists).

### 1.3 Platform contrast: P3 used folders, SPA is flat

The P3-era "EUROPE MCA MAP" package (`5360bf009bafa20cf40b1589`, saved as
`manifest_p3_mca_europe_47_contrast.xml`) has 7,279 files: 6 at root (`ALLDATA.KWI`, `DBINFO.ME`,
`MelcoMapUpdateDele.dat`, `MelcoMapUpdateMain_47.dat`, `MelcoMapUpdateSenario_47.sce`,
`MelcoMapUpdateVersion_47.dat`) + `HDD2/` (6,849 files) + `HDD3/` (424 files) — folder paths mirroring
the target volumes. SPA packages are flat-root with SPA-specific names (`MelcoMapUpdateMain_SPA.dat`,
`MapImageSPA.NNN`). **PROVEN** (manifest contrast). Consequence for us: folders on a stick are not alien
to the stock ecosystem, but no stock SPA package ships one — `SENSUS_APP/` is our deviation (§5).

### 1.4 Volvo page corroboration

- UK Gracenote page (saved `volvocars_uk_gracenote_support.md`;
  https://www.volvocars.com/uk/support/downloads/gracenote/): "Download selected update to an empty USB
  memory stick … Save downloaded update on an empty USB memory stick … Insert the USB memory stick into
  the USB port … Follow instructions on center display … upload can take 15 minutes up to several hours."
  No file layout described, no side files mentioned. **PROVEN** (page text).
- UK Voice-Control page (saved `volvocars_uk_voice_control_support.md`;
  https://www.volvocars.com/uk/support/downloads/voice-control/): same three-step flow. **PROVEN**.
- US "Map download for Sensus Navigation" article (saved
  `volvocars_com_us_map_download_support_article.md`;
  https://www.volvocars.com/us/support/topic/24538ecca5706f84c0a801511cd04c90/): SPA section ("Sensus
  Navigation 2016") — formats FAT32/NTFS/exFAT; resumable install; "If there are two USB inputs, the
  second one must not be used at the same time." P3 section: "empty USB memory (32GB) with FAT32
  formatting". **PROVEN**.
- US Europe map page (saved `volvocars_com_us_europe_map_page.md`;
  https://www.volvocars.com/us/support/downloads/maps/spa/europe/): Europe 58 GB, version 1560,
  download for Mac/Windows from `sensusupdate.volvocars.com`. **PROVEN**.

## 2. (b) Does the IHU scan for APP packages on the stick? — NEGATIVE outside the lab

- **`SENSUS_APP` grep (corpus + vendor + tjs):** 13 files contain it, ALL lab-internal:
  `tools/sensus_sdk.py`, `usb-package/v1/{README.md,assemble.sh,SENSUS_APP/README.txt}`, lab `docs/*`,
  one `.hermes` plan. Zero public sources. **NEGATIVE** (external evidence absent).
- **Stock writer detection surface:** `stickContents`/`mapsOnStick`/`hasMaps` detect exactly two things —
  regional map files (`mapFileName`) and the market image (`readImageInfo` requires `DBINFO.ME`). There is
  NO app branch in the stock writer source. **PROVEN** (`bwesterb_regions.go`, `bwesterb_stick.go`).
- **Community install matrix (saved):** volvoforums 307817 (`community_install_matrix_volvoforums.txt`,
  https://www.volvoforums.org.uk/forum/technical-topics/general-volvo-and-motoring-discussions/307817-xc90-software-update):
  "'Car' software updates cannot be downloaded to a USB stick … Sensus application updates can be
  downloaded directly [when] the car is connected to the Internet. Satnav map updates CAN be downloaded
  to a USB stick." motortalk t7307155 (`community_install_matrix_motortalk.txt`, translated quote):
  "Downloads can possibly also be installed from a USB stick, namely UPDATES for system, voice and maps.
  Further apps that are NOT offered by the manufacturer cannot be installed." spaycetech tid519 (saved in
  `artifacts/research/custom-app-vbf-file-export/`): Spotify app installed via the download center
  ("download paused" problem), maps via USB. Grade: **CLAIM** (community, consistent across three
  sources).
- **TJ 31543.9.4** (saved `tj31543_9_4_p5spa_sw_guide.txt`): P5(SPA)/P6(CMA) software guide — maps/voice
  via the SPJ/USB route, "Install/Update apps in the Download Center". No app USB path. **PROVEN** (TJ).
- **The commercial product (ihudeployment.com)** (saved `artifacts/research/custom-app-vbf-file-export/
  ihudeployment_home.txt`): "Installed by installation partners … Over-the-air updates" — partner-installed
  app, OTA updates, NO USB-stick route documented. **PROVEN** (page) for its own route; no USB precedent.
- **OpenIHU kit** (saved `openihu_home_quotes.txt`, https://openihu.com): ships SBL + VBF reload files +
  drive image + executables; no app-folder-on-stick convention mentioned. **NEGATIVE** (page).

Verdict: **NEGATIVE** — no evidence outside the lab of an app folder convention (SENSUS_APP or otherwise).
Whether the IHU's own scanner has an app branch remains **OPEN** (F2.5): the stock PC tool has none, but
the IHU-side consumer (`MapUpdate.exe`/`OTAManager.exe`) is not in hand yet.

## 3. (c) Detection order + acceptance/verification rules per class

### 3.1 One documented ordering instance: voice VBF before map (PROVEN, with platform caveat)

TJ 30991 (saved `tj30991_xc90_courtesy_upgrade.txt`; XC90 Courtesy Upgrade, type 256, MY2016, chassis
201505-201545) documents the in-car flow from a single stick:

> "Download the Map file to a USB memory from:
> http://sensusupdate.volvocars.com/spa/map/Sensus_Update_SPA_North_America.exe … The map must be
> downloaded to an empty USB memory stick (64GB) in one of the following formats: FAT32, NTFS or exFAT."
>
> "C. USB Downloading: 1. Switch on the infotainment system (Usage mode Convenience or higher). Insert the
> USB memory stick in the USB port. 2. Press 'Yes' for **Voice control update**. … Download time is
> approximately 11 minutes. 3. **Maps file will start when voice control file is finished**, press
> 'Confirm'. Ignore the following message: 'File could not be read. Check USB and try again'. Map data
> file is now being installed. This will take approximately 40 minutes."

Reading: the IHU presents the voice-control (VBF) product FIRST and the map SECOND from one stick — the
only documented instance of two product classes on one stick. Also notable: the in-car error string
"File could not be read. Check USB and try again" exists on this path (shown and ignored here), and the
map download URL is labelled `/spa/map/` by Volvo itself.

Platform caveat: type 256 (XC90, MY2016) sits at the lab's P3/SPA boundary — the lab platform table groups
256 with the P3 "Sensus Connect" era (`docs/RESEARCH.md`, `docs/updates/research-app-install-server.md`
§1), while TJ 35058.1.4's attachment carries an "SPA/CMA Melco (P5/P6) (2016-)" section and TJ 36745.1.1
(2023) lists types 224/225/227 + 234/235/236/238/246/256/536 together. Grade: the voice-before-map
instance is **PROVEN** as documented procedure (primary TJ); generalising the order to our car (P5)
is **INFERRED**.

### 3.2 Writer-side mixing rules (PROVEN)

`checkMix` (stock writer): one image per stick; image + regional on one stick is rejected; a stick
already holding an image refuses regional maps. Note the asymmetry with TJ 30991: voice+map coexisted on
one stick IN-CAR, while the writer refuses image+region on the STICK — "one class per stick" is a
writer-side constraint, not a proven IHU constraint. The IHU tolerating multiple products (voice+map) is
**PROVEN** by TJ 30991; image+region IHU behaviour remains **OPEN**.

### 3.3 Map acceptance criteria (PROVEN — Volvo primary sources)

From the US "Map download for Sensus Navigation" article (saved
`volvocars_com_us_map_download_support_article.md`), SPA section:

> "For the installation to start, the following criteria must be met:
> - Selected area is included on the system's map. It's only possible to download the Scandinavia area if
>   the system already has a Europe map. If you download a whole new map then the previous map is
>   overwritten.
> - The version for the selected area is later than the one in the car.
> - Selected area is compatible with the car's software. …
> - Selected area is compatible with the existing map. …
> - If there are two USB inputs, the second one must not be used at the same time."

Plus: install is resumable ("If the installation isn't complete when the vehicle is turned off, it will
resume automatically"); a market-image update blocks navigation during the update while a region
increment allows it.

TJ 36745.1.1 (saved `tj36745_1_1_map_install_usb.txt`; 2023, types 224/225/227 + P3-era types):

> "Always install a base-map on the first installation (complete European, North American, China etc).
> After the base-map is installed, an increment map can be installed (if needed). If trying to install an
> increment map on an IHU with no map previously installed, **installation will not start**."

This closes the increment-acceptance rule (base map first) and matches the Volvo article's "area included
on the system's map" gate. Grade: **PROVEN**.

### 3.4 Signature / verification per class

- **Map path:** all-zero 40-hex `//Signature` in the MUD file → no signature enforcement (proven absence
  in artifacts, `docs/updates/ihu-usb-contract.md` §2); integrity via per-part CRC32 `CHECKSUM` (market
  images) — re-measured 540 B / 60 lines / line 1 `fb00a43c` (`checksum_eu904_market_image.txt`). Region
  increments: no CHECKSUM side-file; integrity is the manifest's per-file MD5 (verified by the writer's
  read-back). **PROVEN**.
- **VBF path (speech/Gracenote):** no signature fields anywhere (`sensus-update-tool-analysis.md` §5);
  `file_checksum` = CRC-32 IEEE over the blob region (baseline, §3 of `ihu-usb-contract.md`); per-chunk
  `<checksums>` in the manifest (Gracenote manifest, chunksize 4 MiB). Acceptance by
  MapUpdate/OTAManager: **OPEN** (F2.2).
- **App path:** unsigned SDK-example EXEs ran on real hardware (PackageID 0x7B, AppStatus=Debug —
  `research-app-install-server.md` (e)); production shell verification **OPEN** (`docs/PLAN.md` open
  question #4).

### 3.5 Verdict on detection order

Overall order map-vs-VBF-vs-app: **OPEN** (F2.1) — the blocked list in `docs/updates/ihu-usb-contract.md`
§5.1 (USB scanner strings: `DBINFO`, `MapImageSPA`, `MelcoMapUpdateMain`, `.vbf`, `CHECKSUM`, `EU_904`,
`SHA256SUMS`, USB mount points) is the closing instrument. What is now **PROVEN**: one ordering instance
(voice VBF before map, TJ 30991), the writer-side image-XOR-region rule, the map acceptance gates
(§3.3), and the map-path signature absence.

## 4. (d) Gracenote/speech USB stick: VBF alone — PROVEN

- The Gracenote manifest (package id `58e49cbda726d00dcc612cda`, versionId `590add9fa726d008582b1405`,
  version name `31667039AA`) lists **exactly one** `<file path=…>` entry: `31667039AA.vbf`
  (2,804,498,761 B, chunksize 4,194,304). Saved: `manifest_gracenote_31667039aa.xml`. **PROVEN**.
- The stock writer writes manifest files raw to the stick root → the stick carries the VBF alone.
  **PROVEN** (`bwesterb_main.go`).
- Volvo UK Gracenote page: "Save downloaded update on an empty USB memory stick" — no side files
  mentioned; the page describes the same three-step flow as Voice Control. **PROVEN** (page text).
- Speech (voice control) likewise: single `31494215AA.vbf` (1,998,633,702 B) per the catalog
  (`packages_catalog_snapshot.json`, layout field "single VBF"); same manifest structure. **PROVEN**.
- The integrity data for VBF products rides INSIDE the manifest (`<checksums>` hex blob), never as a stick
  side-file. The manifest XML itself lives on `cache.manifests.reloadedtech.com` and is not copied to the
  stick. **PROVEN**.

So: **VBF alone** — no CHECKSUM, no DBINFO, no manifest side-file for either VBF class. (Contrast: the
market image is the ONLY class with a CHECKSUM side-file, and it is per-part CRC32 over `MapImageSPA.NNN`.)

## 5. (e) Recommended combined layout for our package

Target: Gracenote VBF as carrier + installer + FileExport app (`SENSUS_APP` convention), first version at
`usb-package/v1/`. Most stock-conformant given the evidence:

| Element | Placement | Stock precedent | Grade |
|---|---|---|---|
| `31667039AA.vbf` | stick ROOT, verbatim (md5 `f981540eda60e9338b65a2b2f1cf3610`, 2,804,498,761 B) | STOCK Gracenote product; documented PC-download-manager → USB → in-car path; a VBF on a stick is a Volvo-blessed install format (speech/Gracenote today) | **PROVEN** (carrier path) |
| `SENSUS_APP/` (package.json + README.txt + `0x00000080/{app,data}`) | stick ROOT folder, alongside the VBF | NO stock SPA precedent (all four classes are flat-root); folders on sticks are not alien (P3 packages used `HDD2/`/`HDD3/`; the stock instruction string says "copy all files and folders"); our convention per `docs/apps/sensus-app-sdk.md` §9.4 + `tools/sensus_sdk.py usb` | acceptance **OPEN** (F2.5); external precedent **NEGATIVE** |
| `CHECKSUM` | stick ROOT, 8-hex lowercase CRC32 lines covering the package files in fixed order | STOCK CHECKSUM exists ONLY with market images (per-part CRC32, 60 lines). Our adaptation = integrity manifest over our package files — same line format, different coverage | **INFERRED-safe** (integrity only; see risk note below) |
| Flat-root rule for stock elements | VBF at root; no wrapper folder | stock writer behaviour (raw `f.Path` writes) | **PROVEN** |
| Filesystem | FAT32/exFAT/NTFS; never format; warn on non-empty | Volvo pages + TJ 30991 + `STICK_FSTYPES` | **PROVEN** |

**Why this is the most stock-conformant combined package:**

1. The only element with a Volvo-blessed in-car install path is the VBF — it goes at the root verbatim,
   exactly as the stock tool writes it. This is the carrier route the community model describes
   (`research-custom-app-vbf-file-export.md` Addendum C — installer rides the Gracenote update; **CLAIM**,
   secondhand) and the only route with documented in-car acceptance today.
2. `SENSUS_APP/` is the single deviation from the flat-root stock layout. It is defensible: the stock
   ecosystem uses folders on other platforms (P3), the stock instruction text says "files and folders",
   and our installer (once it lands) consumes it at `\HDD3\Qt\0x00000080`. But no stock SPA package ships
   a folder, and the IHU's reaction to an unrecognised folder is unproven — it could be ignored, or it
   could trigger the "File could not be read. Check USB and try again" class of message (that string is
   PROVEN to exist on the map path, TJ 30991). Grade: **OPEN** (F2.5).
3. The CHECKSUM side-file is our integrity adaptation, NOT stock: stock CHECKSUM accompanies market
   images only and is per-part CRC32. Risk note: `CHECKSUM` is one of the stock writer's image-marker
   names (`imageFile` regex) — a stray CHECKSUM without `DBINFO.ME`/`MapImageSPA.*`/
   `MelcoMapUpdateMain_SPA.dat` does NOT make an image in the writer's logic (`readImageInfo` requires
   DBINFO.ME), but the IHU-side scanner strings include `CHECKSUM` (F2.1 blocked list), so whether the IHU
   treats a lone CHECKSUM as a map indicator is **OPEN**. If the IHU mis-detects, drop the CHECKSUM from
   the stick and keep integrity in the manifest only.
4. One stick carries VBF + `SENSUS_APP/` + `CHECKSUM` — no stock instance of VBF+app coexistence exists;
   the ordering of an app branch vs the VBF branch is unknown (F2.1). The v1 plan does not depend on the
   IHU detecting `SENSUS_APP/` itself: the Gracenote VBF install is the documented path, and the
   installer's file-level work happens after the VBF is consumed (v1 README "Intended install flow").

**Alignment with the parallel v1 build (`usb-package/v1/`):** the v1 README + assemble.sh already
implement exactly this recommendation (VBF verbatim at root, `SENSUS_APP/` alongside, CHECKSUM as our
integrity manifest with a fixed file order, cmd_usb-mirroring writer). This research adds the graded
evidence for each element and the risk notes above (CHECKSUM/image-marker overlap; unknown IHU reaction
to folders; order unknown). No layout change is required for v1; the CHECKSUM risk note is worth adding
to the v1 README's open-questions list.

**What a stock-minimum package would be (for contrast):** `31667039AA.vbf` alone at the root — that is
the complete stock Gracenote stick (§4). Anything beyond it (SENSUS_APP, CHECKSUM) is our extension and
inherits the OPEN grades above.

## 6. Open questions (consolidated — cross-refs to F2 cells)

1. **F2.1 detection order** — does the IHU scan for app packages (`SENSUS_APP/` or otherwise) on the
   stick, and in what order (map vs VBF vs app)? One instance known (voice VBF before map, TJ 30991).
   Closing instrument: USB-scanner strings in the HDD image.
2. **F2.2 signature/verification per class** — map path: absence proven (all-zero `//Signature`, CRC32
   CHECKSUM). VBF/app path: no signature fields observed; production shell verification open
   (`docs/PLAN.md` open question #4).
3. **F2.5 sideload acceptance** — will the IHU tolerate/accept `SENSUS_APP/` + a lone `CHECKSUM` on an
   otherwise-stock stick? NEGATIVE external evidence; IHU-side answer needed.
4. **IHU reaction to unrecognised stick contents** — does the scanner ignore unknown files/folders or
   error ("File could not be read. Check USB and try again" exists on the map path)?
5. **Installer landing inside the Gracenote VBF** — ZERO target slack (PROVEN,
   `research-app-install-server.md` (b')); installer must extend/restructure the file or write elsewhere;
   needs the IHU drive image (OpenIHU kit).
6. **FileExport.exe build** — resolved: `emulation/build-box/guest.py package` builds it
   (setup: `emulation/README.md`). Running it on the IHU is still open.

## 7. Sources

Saved under `artifacts/research/usb-install-package/` (this pass):

| File | What it is | Public URL / origin |
|---|---|---|
| `bwesterb_stick.go`, `bwesterb_regions.go`, `bwesterb_main.go`, `bwesterb_disk.go`, `bwesterb_status.go`, `bwesterb_stick_test.go`, `bwesterb_README.md`, `bwesterb_LICENSE` | stock stick-writer source (fresh clone 2026-12-19) — layout convention: raw-to-root writes, image/region regexes, checkMix, carFilesystems, DBINFO.ME `.part`-last rule | https://github.com/bwesterb/volvo-sensus16-maps |
| `manifest_region_benelux_eu_ur146.xml` | region increment file list (2 files: DBINFO + zip) | https://cache.manifests.reloadedtech.com/manifests/54d0c8ef9bafa209404b32cd/current.xml |
| `manifest_market_image_eu904.xml` | market image file list (63 files incl. CHECKSUM) | https://cache.manifests.reloadedtech.com/manifests/546a1287ef91100850d3e1c3/current.xml |
| `manifest_gracenote_31667039aa.xml` | Gracenote manifest — exactly one file (`31667039AA.vbf`) | https://cache.manifests.reloadedtech.com/manifests/58e49cbda726d00dcc612cda/current.xml |
| `checksum_eu904_market_image.txt` | CHECKSUM bytes re-measured (540 B, 60 lines, line 1 `fb00a43c`) | local: `artifacts/europe/CHECKSUM` |
| `manifest_p3_mca_europe_47_contrast.xml` | P3-era MCA map — folder layout contrast (7,279 files: root + HDD2/ + HDD3/) | https://cache.manifests.reloadedtech.com/manifests/5360bf009bafa20cf40b1589/current.xml |
| `volvocars_com_us_map_download_support_article.md` | US map-download article — SPA acceptance criteria + formats | https://www.volvocars.com/us/support/topic/24538ecca5706f84c0a801511cd04c90/ |
| `volvocars_com_us_europe_map_page.md` | US Europe map page (version 1560, 58 GB) | https://www.volvocars.com/us/support/downloads/maps/spa/europe/ |
| `volvocars_uk_gracenote_support.md` | UK Gracenote page — empty-stick three-step flow | https://www.volvocars.com/uk/support/downloads/gracenote/ |
| `volvocars_uk_voice_control_support.md` | UK Voice-Control page — same flow | https://www.volvocars.com/uk/support/downloads/voice-control/ |
| `nodes_gracenote_partner.xml` | Gracenote partner node list | https://cache.manifests.reloadedtech.com/nodes/545be7f4ef9110081ce04fc2.xml |
| `tj30991_xc90_courtesy_upgrade.txt` | TJ 30991 — voice-before-map in-car sequence, `/spa/map/` URL, "File could not be read" message | Volvo TJ (local copy) |
| `tj31543_9_4_p5spa_sw_guide.txt` | TJ 31543.9.4 — P5(SPA)/P6(CMA) guide: maps/voice via SPJ, apps via Download Center | Volvo TJ (local copy) |
| `tj36745_1_1_map_install_usb.txt` | TJ 36745.1.1 — base-map-first acceptance rule (extracted 2026-12-19 from `tjs/` PDF) | Volvo TJ (local copy) |
| `community_install_matrix_volvoforums.txt` | community: car software = VIDA/OTA; apps = OTA; maps = USB | https://www.volvoforums.org.uk/forum/technical-topics/general-volvo-and-motoring-discussions/307817-xc90-software-update |
| `community_install_matrix_motortalk.txt` | community: USB = system/voice/map updates; third-party apps not owner-installable | https://www.motor-talk.de (thread t7307155) |
| `openihu_home_quotes.txt` | OpenIHU kit contents — no app-stick convention | https://openihu.com |
| `packages_catalog_snapshot.json` | lab catalog — per-product layout fields (speech/gracenote/region/image) | local: `tools/packages.json` |

Internal cross-refs (baseline, not re-fetched): `docs/updates/ihu-usb-contract.md`,
`docs/updates/sensus-update-tool-analysis.md` §5, `docs/updates/research-app-install-server.md`,
`docs/updates/research-custom-app-vbf-file-export.md`, `docs/apps/sensus-app-sdk.md` §9.4,
`tools/sensus_update.py`, `tools/sensus_sdk.py`, `apps/FileExport_app/build/package.json`,
`usb-package/v1/`, `artifacts/europe/` (CHECKSUM + manifests), `artifacts/research/ihu-files-shared-online/`
(saved volvo pages + TJs), `artifacts/research/custom-app-vbf-file-export/` (ihudeployment page +
community sources).
