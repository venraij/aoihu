# research-ihu-files-shared-online.md — Have real IHU files already been shared online?

**Question:** are actual files from a Volvo Sensus IHU (SPA platform, WinCE) already
published somewhere we can fetch TODAY — so we can shortcut our own extraction?

**Scope:** SPA Sensus WinCE IHU (our car: Volvo SPA car, type 225).
**Date:** 2026-12-17. All measurements made same-day; every source saved under
`artifacts/research/ihu-files-shared-online/` (106 files, 19 MB). Grades:
**PROVEN** (fetched/measured), **INFERRED**, **OPEN** (claimed, not publicly
reachable), **NEGATIVE** (searched, absent).

**Baseline cited, not re-derived:** (1) bootstrap EXE per region slug on
sensusupdate.volvocars.com; CDN paths closed; (2) bwesterb regions.go metadata;
(3) OpenIHU kit claims Discord-gated; (4) sls13n SDK example EXEs ran on hardware;
(5) VIDA "IHU Export Log Files" (TJ 31602.9.5 / TJ 31295.1.9); (6) no
ActiveSync/RAPI, USB host-to-host dead.

## TL;DR

- **YES for Volvo's delivery side:** the whole map/update chain is open plain HTTP,
  no auth — bootstrap EXE → manifest XML → node list → package files. The **actual
  map zips** (1.3–8.4 GB per region) and the official **Sensus Update SPA v1.3.2
  tool package** are fetchable now. **[PROVEN]**
- **NO for IHU internals:** no full SPA HDD image, no IHU/OS VBF reload files, no
  SBL, no security-code list, no stock app EXEs (AA/CarPlay), no engineering-mode
  docs are publicly downloadable anywhere. They exist but are gated behind the
  OpenIHU Discord (currently **closed**) or personal contact (Power6/OrBit).
  **[PROVEN gating / OPEN availability]**
- **sls13n/sensus-sdk** ships real WinCE 7.00 ARM executables + SDK sources +
  15 reverse-engineering reports, all fetchable from GitHub now. **[PROVEN]**
- **bwesterb regions.go** confirmed metadata-only. **[PROVEN]**

## (a) Files Volvo itself publishes — fetchable vs closed

The delivery stack (discovered by the lab 2026-12-09, `tools/sensus_dl.py`) is
**entirely public today** — verified end to end:

| # | Artifact | URL | Returns | Fetchable | Grade |
|---|---|---|---|---|---|
| a1 | Bootstrap EXE (Windows), per region | `https://sensusupdate.volvocars.com/windows/spa/{slug}` — e.g. `/benelux`, `/scandinavia`, `/italy`, `/russia` | 200, `application/x-msdownload`, **2,452,424 B** (russia 2,497,128 B); each embeds 5×24-hex ids (layout `[appPartner, vehiclePartner, mapPkg, uiPkg, appPkg]`, re-measured) | **yes** | PROVEN |
| a2 | Bootstrap (Mac) | `https://sensusupdate.volvocars.com/osx/spa/benelux` | 200, **3,174,769 B**, Apple DMG | **yes** | PROVEN |
| a3 | Official support pages | `https://www.volvocars.com/us/support/downloads/maps/spa/` (+ `/uk/`, `/za/`); region detail e.g. `/spa/europe/` | Region list + sizes (Europe 58 GB), "Download for MAC/WINDOWS" links pointing **directly at a1/a2 hosts**; Published 2026-07-10, **Version 1560**, planned update 2027-07-01 | **yes** (headless curl is Akamai-403; reader proxy works) | PROVEN |
| a4 | Manifest XML | `http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml` | 200 real XML: benelux `EU_UR146_BE-LU-NL` v1560 (3,373 B; DBINFO 3,333 B + zip 1,294,528,841 B); russia `EU_UR152_RU` v1560 (17,825 B; 8.4 GB); uiPkg `Sensus Skin 2015` (9,904 B); appPkg `Sensus Update SPA` v1.3.2 (935 B); legacy `EUROPE MCA MAP` (1,289,997 B) | **yes** | PROVEN |
| a5 | Node list | `http://cache.manifests.reloadedtech.com/nodes/<partnerId>.xml` | 200 (1,124 B): hosts `node9/10/12/15.reloadedtech.com` + `node14.rti-cdn.com` (added 2026-12-04) | **yes** | PROVEN |
| a6 | Package data files | `http://<node>/packages/<partnerId>/<packageId>/<versionId>/<file>` | **yes**: DBINFO full download (3,333 B — HERE map metadata: `Market=EU_UR146_BE-LU-NL_1560`, `Supplier=HERE`, `Version=EC4120-47`); map zip Range GET 206 with `PK\x03\x04` magic on node10 **and** node14.rti-cdn.com; `SensusCompressed.exe` full download (137,856 B, PE32 i386 GUI); `SensusCompressed.7z` Range 206 with `7z` magic (12,784,001 B) | **yes** | PROVEN |
| a7 | **Sensus Update SPA v1.3.2** (the official updater itself) | appPkg `54e40ff89bafa20b9035c67e` @ node10 (see a6) | 12.9 MB package: `SensusCompressed.exe` + `SensusCompressed.7z` | **yes** | PROVEN |
| a8 | Closed paths on sensusupdate.volvocars.com | `/`, `/manifests/`, `/packages/`, `/history.xml` | `/` → meta-refresh to volvocars.com; the rest → **404** + Volvo 404 HTML (measured 2026-12-17; lab baseline recorded S3-403 — either way: no directory listing). Partner ids as manifest paths → **403** "Permission Denied — Reloaded Technologies" page | no | PROVEN (closed) |
| a9 | Older-generation bootstrap EXE mirror | archive.org item `sensus-update-mca-europe` → `https://archive.org/download/sensus-update-mca-europe/Sensus_Update_MCA_Europe.exe` | 200, 2,452,424 B — different build: mapPkg `5360bf009bafa20cf40b1589` = `EUROPE MCA MAP` (manifest live, 1.29 MB), uiPkg `54e3d426…`, appPkg `54e40f87…` (older id suffixes vs live `…2b5f`/`…c67e`); sha256 `ee019067…` ≠ live benelux `84132af1…` | **yes** | PROVEN |

Invalid slugs 404 (`/windows/spa/eu`, `/sweden`, `/na` → 404). Naming convention
corroborated by a minkara owner note: `Sensus_Update_SPA_Japan.exe`
(minkara.carview.co.jp/userid/3405966/car/3205532/6689236/note.aspx, 2026-12-11 —
carview 403 to fetch; content via search snippet). **[PROVEN via snippet]**

**Net (a):** Volvo publishes the *map data* and the *updater* openly; it publishes
no IHU OS/app VBF, SBL or HDD image (VIDA-only — baseline (5)).

## (b) Community-shared IHU files

| # | What | Where | Format / size | Fetchable now | Grade |
|---|---|---|---|---|---|
| b1 | **OpenIHU starting kit**: generic IHU security codes, SBL, complete VBF reload files (IHU + OS), internal-drive HDD image (mapping, applications), EXEs incl. Android Auto & CarPlay, docs incl. engineering-mode activation | openihu.com → **Discord (currently CLOSED, no invite link)**; GitHub `x119/OpenIHU` = README only (59 B) | claimed artifacts, no public copies | **no** — all subpaths 404 (`/download /files /kit /wiki /docs /story /github /discord`); wayback 2025-03-02 snapshot shows the same kit list + "Join the Discord" | claim PROVEN, artifacts **OPEN/gated** |
| b2 | **Power6 (OrBit) HDD extraction**: "I have extracted the HDD of a Sensus, and a good portion of the system files as well… compiled Windows EXEs and DLLs… the system uses Qt for the GUI… I can give you what I got" | swedespeed thread 663122 p11 post #208 (2023-03-24); spaycetech (OrBit forums) thread 96 | SPA WinCE IHU — most relevant to our car | **no attachment posted** — offered via contact/PM | claim PROVEN, availability **gated** |
| b3 | `930680849/volvo-sensus-firmware` — "Archive of Volvo Sensus infotainment firmware packages" | GitHub, created 2026-12-10 | **README only (2,051 B), zero file blobs** | repo fetchable but **empty** | NEGATIVE (promised, empty) |
| b4 | **Full HDD image + ATA password (Sensus Connect era)**: Zoran #42 (2023-08-10) MEGA link `https://mega.nz/file/1gBzQKIJ#TNOhgEJBuk2LyqsfizS8qMQK3j9e22Cj_EmQY7l5HRs` — 3.75 GB backup (V40 2016 "globe" Sensus Connect, SATA); unlock password (hex, 64 ch): `B2BAB3BCB0DFACBEB1BBBEDFB2BCBEDFB19E8996DFAA8C9A8DDFDFDFDFDFDFDF` (hdparm `--security-unlock` / HDAT / Victoria) | volvov40club thread 22873 p3 (wayback 2025-03-03 snapshot fetched) | raw disk image, 3.75 GB | **yes** (MEGA link live; object itself not downloaded — 3.75 GB) | PROVEN (link+password in thread); platform caveat: **Sensus Connect, not SPA WinCE** |
| b5 | mhhauto: "VOLVO VBF AND SBL FILES" (2024-10-05) | request only, 2 replies, **no files**; "Volvo SDA Tool & VBF software Required" (2023-06): 82 B `volvo.txt` attachment + Google Drive link (later dead); "Volvo V40 2018 SENSUS CONNECT IHU" (2023-07): HDD image + password requested, no offer; "Volvo VBF decryption (SV2)" (2025-11-17): VIDA-side session capture analysis (encrypted VBF, `DownloadInstruction.json`, JWT, `ConsumerMap.json`, `root.pem`) — VIDA data, not IHU-side files | — | mhhauto attachments login-gated; Cloudflare blocks headless/reader fetches | mostly NEGATIVE, attachments **gated** |
| b6 | **VBF Tool 2.2.0.7z** (3.36 MiB, downloaded 314×) — community VBF convert/decrypt tool (Windows) | matthewsvolvosite thread 85611, phpBB attachment `download/file.php?id=40116` | 7z | direct fetch **403** (Cloudflare); wayback snapshot of the thread exists but the attachment itself 404s in the archive | **gated/unverified** — a tool, not IHU content |
| b7 | `consp/vbfdecode`, `gorgiaxx/vbf_extractor` — Python VBF parsers/extractors (Volvo/Ford/Mazda) | GitHub | tools only; **no sample VBF files in repos** (trees verified) | **yes** (code) | PROVEN (tools), NEGATIVE (no VBF files) |
| b8 | **PF00_SUBLOCKS.zip** — fasser (2017) extracted the P2-era Sensus screen software file and split ~26 MB firmware into ~175 named blocks (`*_PROG_NAVI_MAIN_*`, `*_MstrApp_*`, `*_MIUT_*`); shared via wikisend `http://wikisend.com/download/241726/PF00_SUBLOCKS.zip` | volvo4life.es thread 84710 (fetched, 124 KB) | zip of extracted firmware blocks | **link dead (404 — wikisend service gone)** | PROVEN (thread+link), file **dead** — pre-SPA era |
| b9 | **RTI HDD knowledge + image offer**: fasser (2018-07-14) — PATA IDE HDD, ATA user password `siihakawhc2o6937` (32 chars incl. trailing space, confirmed in fetched thread), partition map (SLOT0 28 GB FAT32 nav data + `LOADING.KWI` firmware; SLOT1 CD-ID DB; SLOT3 backups; SLOT4 `MM_DIAG`); offers the 25 GB image or "the 50 MB interesting bits" via PM | volvo4life.es thread 88103 (fetched, 108 KB) | disk image via PM | **no** (PM only) | PROVEN (thread), image **gated** — pre-SPA (RTI, 2010–2014) |
| b10 | **drive2.ru SPA HDD decryption article** (FriedrichPutrid, 2025-03-05): ATA passwords per drive generation (pre-2017 Firebolt 4 easiest; 2018 Firebolt 6 NVRAM-only read; OpenIHU's Toshiba disk recovered with a German data-recovery utility), Victoria HDD, image mountable under Windows, "some even pull applications out of it, e.g. VolvoID"; SSDs (Kioxia) from 2019; IHU reload is image-based, not 1:1 copy | drive2.ru/l/699004347949778030 (DDoS-Guard blocks fetch; content via search snippet) | article, no file attachments | **no files published** | knowledge PROVEN via snippet, files NEGATIVE |
| b11 | volvoforums.org.uk 319217 "Sensus post-2014 HDD backup and replacement" | question only — is the post-2014 password known / can the drive be cloned? No answer with files (fetched) | — | — | NEGATIVE |
| b12 | swedespeed 613163 (BHTeam, XC70 2013 retrofit): P3-era IAM HDD image ~40 GB, `LOADING.KWI` market file, shared via PM ("sharing is not easy on the free platforms") | swedespeed (search snippet) | disk image via PM | **no** | GATED — pre-SPA (P3) |
| b13 | **ihudeployment.com** — commercial full-screen CarPlay receiver app for IHU 3.0/3.1/3.2 (released 2026-12-15), software-only, installed by listed partners (TorqueLogic 219 €, NRS Techniek, iNordic, MOD.LT, VSHIN, Navi Iasi, VTool); self-install "planned later", Ko-fi donors get self-install materials free first | ihudeployment.com (fetched, 46 KB) | commercial app install | **no** (partner-installed; not a system-file dump) | PROVEN (site), artifact **gated** |
| b14 | minkara: テリー3 note (2026-12-11, V90) — official free map update flow via `Sensus_Update_SPA_Japan.exe`, ~20 GB maps, 32 GB+ USB; 凰呀 blog (2018-09-28) — pre-2014 RTI nav: paid software update (¥29,700) enables free USB map downloads until 2020-06 | minkara.carview.co.jp (403 to fetch; via search snippets) | notes/blogs | confirms naming + official flow, **no files** | PROVEN via snippet |

**Net (b):** the complete SPA WinCE package (HDD image, VBFs, SBL, codes, stock
EXEs, eng-mode docs) exists in exactly two places — the **OpenIHU Discord**
(closed) and **Power6's bench** (offer via contact). The only full-HDD image with
a live public link is a **Sensus Connect** (2016, non-SPA) unit on MEGA (b4),
useful for the unlock technique, not for our OS.

## (c) SDK / example files — sls13n/sensus-sdk (all fetchable now)

Repo `sls13n/sensus-sdk`, branch `master`, **no license file**
(`gh_repo_sls13n.json` → `license: None`). Per baseline (4) the example EXEs ran
on real hardware over the telnet/SMB path. **[PROVEN — downloaded + `file`-verified]**

- `examples/helloworld_app/app/HelloWorld.exe` — **56,320 B** —
  `PE32 executable for MS Windows CE 7.00 (EXE), ARMv4T, 4 sections` —
  sha256 `e54f5e2273553b8a33b53639ef2e527313ffc2cca6d917504666823bc3193545`
  raw: `https://raw.githubusercontent.com/sls13n/sensus-sdk/master/examples/helloworld_app/app/HelloWorld.exe`
- `examples/transparent_hole_app/app/TransparentHole.exe` — **224,256 B** —
  PE32 WinCE 7.00 ARMv4T — sha256 `cd8ca7caa840cbfb25ea3cc0684248d8a0afb07309c919b7e7dd363d067d9d99`
  (+ `src/main.cpp` 3,029 B)
- `ManifestFile.ini` — real IHU app manifest contract: `FormatVersion = 4`,
  **`QtVersionRequirement = 511`** (Qt 5.1.1 — matches our platform),
  `ApplicationCategory = 3`, `EnableMaximizedTile = 1`, `ViewProcessName`.
- QML + translations: `main.qml` (9,530 B), `fullscreen_probe.qml`,
  `hmi_enums_probe.qml`, `stage_e_payload.qml`, 27 `.qm` language files
  (ar_AE…zh_TW), `icon.png`/`tile.png`, `.pro` project files, `LocalSettings.ini`.
- SDK sources: `sdk/spa/src/SpaApplicationViewer.cpp` (57,324 B),
  `ShellQmlObjects.cpp` (29,782), `HmiShellBridge.cpp` (14,831),
  `NativeSpaTypes.cpp` (14,614), `SensusSpaAppMain.cpp`, `DeviceLog.cpp` +
  headers; `sdk/spa/sensus_spa.pri`; `include/reconstructed/qivisystemui.h`;
  `lib/ce7-arm/IVIExtension.{def,exp,lib}` (CE7 import library).
- **15 reverse-engineering docs** (`docs/`): `Reconstructed_SDK_Documentation.md`
  (23,148 B), `SPA_QML_Frontend_Guide.md` (20,657),
  `VolvoID_Native_SPA_Component_Analysis.md` (14,648),
  `SPA_Native_QML_Type_Recovery_Plan.md` (6,620), `SpaApplicationViewer_*`
  parity/RE reports (largest 29,552), `Shared_SPA_SDK_Runtime.md`, `BUGS.md`.

**Net (c):** the only place today where genuine WinCE-7-ARM IHU *binaries* are
publicly fetchable — SDK/example binaries, not stock Volvo apps.

## (d) Metadata-only

- **bwesterb/volvo-sensus16-maps** (MIT, Go, `main`, 0 releases): `regions.go`
  15,487 B / 393 lines — `builtinRegions` table of ~72
  `{slug, market, 24-hex packageId, mapName}` rows, commented "everything on
  Volvo's map download pages (read October 2026, release 1560)"; README:
  unofficial downloader, "downloads the same free map updates as Volvo's own
  downloaders, from the same servers". **Metadata + fetch tool, no IHU file
  content. Confirmed by reading the file. [PROVEN]**
  raw: `https://raw.githubusercontent.com/bwesterb/volvo-sensus16-maps/main/regions.go`
- Official support map pages (a3) are metadata (region list, sizes, version
  numbers, publish dates) + direct EXE links.
- **False positive excluded:** `klausen-tech/sensus-cli` + `sensus-firmware` are
  the Sensus **soil/plant sensor** (serial, COB, CRC16, DFU) — not Volvo IHU.

## (e) Forum attachments/posts summary

| Forum | Thread | Real IHU files attached/linked? | Status |
|---|---|---|---|
| swedespeed | 663122 p11 #208 (Power6, 2023-03) | HDD extracted; EXEs+DLLs+Qt claim; **no attachment** | gated (contact) |
| swedespeed | 414177 (roadmap sticky) | official update info + Volvo support links; no IHU files | PROVEN (fetched via reader) |
| swedespeed | 613163 (BHTeam) | P3 IAM image ~40 GB via PM | gated, pre-SPA |
| volvov40club | 22873 p3 | **MEGA 3.75 GB image + hex ATA password** (Sensus Connect 2016) | link PROVEN |
| volvoforums.org.uk | 319217 | none — question only | NEGATIVE |
| mhhauto | 4 threads (VBF/SBL, SDA, V40 IHU, VBF-decryption-SV2) | none downloadable; attachments login-gated; Drive links dead | NEGATIVE/gated |
| matthewsvolvosite | 85611 | `VBF Tool 2.2.0.7z` attachment id=40116 | gated (403; not archived) |
| volvo4life.es | 84710 (2017, P2) | `PF00_SUBLOCKS.zip` via wikisend | **link dead (404)** |
| volvo4life.es | 88103 (2018, RTI) | ATA password + PM image offer | gated, pre-SPA |
| drive2.ru | 699004347949778030 (2025, SPA) | HDD-decryption knowledge; no files | NEGATIVE |
| minkara | map-update notes/blogs | naming + official flow confirmation; no files | PROVEN via snippet |
| spaycetech (OrBit) | tid 96 / t1472 | Power6 HDD-extraction offer; "VBF — it's Windows CE7. OpenIHU.com… house rules: don't ask for updates" (t1472 archive snippet; live thread 404) | gated |

## Search coverage / negatives

- **GitHub repo search** (anonymous API works; code search returns
  `Requires authentication` — NEGATIVE method limit): `sensus+volvo` 8,
  `volvo+ihu` 1 (x119/OpenIHU README only), `vbf+volvo` 2 (tools),
  `sensus+update` 9, `openihu` 1, `volvo+sensus+dump`/`hdd+image`/`reload`/
  `spbh`/`8428888`/`ce7` 0. **No repo ships actual IHU file content** besides
  sls13n (SDK) and the VBF tools.
- **Sourcegraph** public API: 0 matches for `sensusupdate.volvocars.com`,
  `SensusCompressed`, `Sensus_Update_SPA` (query-syntax caveat applies).
- **archive.org**: `volvo vbf` 0 hits, `volvo ihu` 0, `volvo windows ce ihu` 0;
  only real file = the MCA Europe EXE item (a9).
- **grep.app**: Vercel checkpoint (blocked).
- **Not found anywhere public:** full SPA WinCE HDD image, IHU/OS VBF reload
  files, SBL, security-code list, stock app EXEs (AA/CarPlay), `Version.log`
  and other log samples, engineering-mode docs.
- Volvo itself publishes no VBF/SBL download (VIDA-only; baseline (5)); the
  "IHU Export Log Files" VIDA sequence remains the only Volvo-documented
  file-out covering type 225 (baseline (5); see
  `research-no-mechanical-file-export.md`).

## Practical implications — what the shortcut buys us

**Fetchable now, no car session:**
1. Real **map packages** — the biggest genuine "IHU files" available today
   (per-region zips 1.3–8.4 GB; EU full 58 GB) via the a4→a5→a6 chain;
   `tools/sensus_dl.py` already implements it.
2. The official **Sensus Update SPA v1.3.2** updater package (12.9 MB, a7).
3. Bootstrap EXE/DMG per region (a1/a2) — useful for version/reference work.
4. **sls13n SDK**: CE7 ARM EXEs + sources + 15 RE docs (c) — the only public
   WinCE-ARM binary corpus.
5. bwesterb metadata (d) and the Sensus Connect MEGA image + ATA password (b4)
   — different platform, same unlock-technique family.

**Still requires a car session (or OpenIHU Discord / Power6 contact):**
full SPA HDD image, IHU+OS VBF reload files, SBL, security codes, eng-mode
activation docs, stock app EXEs, log samples. Our extraction effort still earns
its keep for the system side; Volvo's *delivery* side is fully open.

## Source index

All sources under `artifacts/research/ihu-files-shared-online/` (106 files).
Key ones: `su_spa_{benelux,italy,russia,scandinavia}.exe`,
`su_osx_benelux.exe`, `archive_Sensus_Update_MCA_Europe.exe`,
`manifest_benelux_current.xml`, `manifest_probe_*.xml` (7 ids),
`nodelist_*.xml`, `package_DBINFO_benelux.txt`, `zip_head_probe.bin`,
`zip_head_node14.bin`, `apppkg_SensusCompressed.exe`, `apppkg_7z_head.bin`,
`sls13n/{HelloWorld.exe,TransparentHole.exe,ManifestFile.ini,main.qml}`,
`bwesterb_regions.go`, `bwesterb_README.md`, `gh_*` (repo/tree/search JSON),
`openihu_com.html`, `wayback_openihu_2025.html`, `wayback_matthews_85611.html`,
`wayback_volvov40club_p3.html`, `forum_*` (spaycetech, mhhauto, volvo4life,
drive2, minkara, volvov40club, matthewsvolvosite), `jina_*` (volvocars pages,
swedespeed roadmap/p11), `ihudeployment_com.html`, `klausen_*.py` (false
positive), `sourcegraph_*.sse`, `grepapp_sensusupdate.json`,
`archive_org_search_*.json`, `wayback_openihu.json`.
