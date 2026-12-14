# Analysis: Volvo Sensus Update toolchain (SPA Benelux)

Sources: `Sensus_Update_SPA_Benelux.exe` (user attachment, SHA-256 `84132af1…cdd`), its Wine run
(2026-12-08), REA/Hopper static analysis, and manifest-server responses.
Tools: manual PE parsing, `strings`, objdump, REA 7.0.0 (Hopper), Wine 11.22 Staging, 7z, curl.

## 1. The bootstrap exe

| Field | Value |
|---|---|
| Product / version | "Sensus Update" 1.3.0.9 |
| Company | Volvo Car Corporation (Authenticode: Volvo Car Corporation, DigiCert Assured ID Code Signing CA-1) |
| Copyright | Reloaded Technologies 2014 |
| Format | Native PE32 i386 GUI, ~2.3 MB; libcurl + OpenSSL + Boost.Asio; wxWidgets-free native UI bootstrapper |
| Purpose | **Downloader only** — fetches the update app + UI, then launches it |

### Embedded config (UTF-16 strings in .rdata)

- Region: `Benelux` (×2); product string: `Volvo/Sensus Update/SPA`
- Partner/package pairs:
  - `51f95bbbef91100514870060` / `54e40ff89bafa20b9035c67e` → **app runtime** (SensusCompressed.exe + .7z)
  - `52d4e92eef91100e689f9d22` / `54e3d4aeef911002344f2b5f` → **UI package** (Sensus.html, css/, img/)
  - `52d4e92eef91100e689f9d22` / `54d0c8ef9bafa209404b32cd` → **THE VEHICLE UPDATE** —
    `EU_UR146_BE-LU-NL` v1560, 1.29 GB (see §5.1). The `shortcuts\54d0c8ef….lnk` in the temp dir
    is the resume-shortcut for this download, not a separate package.
- Endpoints: `cache.manifests.reloadedtech.com` (manifests), `events.analytics.reloadedtech.com/geo-location`,
  `transfers.analytics.reloadedtech.com`
- SDK = `snd::` namespace = **Reloaded Technologies "Super Node Delivery"** (multi-CDN chunked
  delivery for large assets; reloadedtech.com / supernodedelivery.com)

## 2. Wine run results (2026-12-08)

Ran under Wine 11.22 Staging, dedicated prefix `cache/scratch/sensus_exe/wineprefix`.

**What worked:** geolocation (our IP → NL, geofence passed), manifest fetches, node lists (5 nodes),
and the download of both packages into
`C:\users\<user>\AppData\Local\Temp\Volvo\Sensus Update\SPA\`:

- `SensusCompressed.exe` — 137,856 B, SHA-256 `98d37e08fbfc75fa5dcfd7b938d009847971c47c908426fb7b9bac5c9e0e52f0`
- `SensusCompressed.7z` — 12,784,001 B, SHA-256 `4ced01db58db82c79b190486a621af3e5186999b75abf80964eafbe69020976d`
- UI package tree under `54e3d4aeef911002344f2b5f\` (Sensus.html, css/, img/ — jQuery UI 1.10.3)
- SDK JSON event log `logs\Log.2026.12.08.22.32.59.txt` (full transfer event stream — very useful)
- `transfers\*.json` (transferId/partnerId/packageId/versionId/destPath state), `shortcuts\*.lnk`

**What crashed:** launching `SensusCompressed.exe` (an NSIS-style launcher stub — strings show
NSIS runtime: WriteReg/CopyFiles/CreateShortCut/Exec). It page-faults under Wine:
`calll *0x408030` inside `sensuscompressed+0x3a02` (backtrace saved by user → `backtrace.txt`).
The CEF app never started. Everything above was downloaded before the crash, so the artifacts are
in hand regardless.

## 3. The app itself (inside SensusCompressed.7z)

Extracted to `cache/scratch/sensus_exe/artifacts/sensuscompressed/`:

| File | Notes |
|---|---|
| `SensusDownloadManager.exe` | 6,318,728 B, dated 2015-06-02. wxWidgets + CEF host; **SND SDK statically linked** (RTTI: `snd::StandardPackageManifest`, `snd::JsonHttpManifestSource`, `snd::XmlHttpManifestSource`, `snd::NodeManifest`, `snd::FileManifest`, `snd::GeolocationManifest`, `snd::VolumeImpl`, JSON manifest stores) |
| `libcef.dll`, `icudt.dll`, `locales/*.pak`, `devtools_resources.pak` | CEF from ~2014-08 (Chromium ~36 era) — explains the Wine crash class |
| `js/sensus.js` | The whole UI state machine (read in full — see §4) |
| `js/stats/*`, `stats/*` | D3/Bootstrap "stats" dashboard (Ctrl+Shift+S in-app) |

## 4. Update flow (from sensus.js + SensusDownloadManager strings)

UI states: `Initializing → NewOrVerify / NewExistingOrVerify → UsbOrHdd → DriveWaiting →
Transferring → Verifying → TransferCompleted → VerifyCompleted → Verified`.

Buttons: **New Download**, Resume Download, Check Download; destination: **USB (recommended)** or
Hard Disk; then browse → transfer → verify → finish. Native bindings include `setMapVersion`,
`geofenceInstructions`, `browseUsb/browseHdd`, `progressUpdate`, `createFolderVariation`, `showStats`.

The definitive instruction string (SensusDownloadManager.exe):

> "Copy the downloaded files to an empty USB with **FAT32, exFAT, or NTFS (version 3.1 or later)**
> format to update the vehicle. The download is currently located at: {1} … copy **all files and
> folders inside** to an empty USB … **Do not copy the enclosing folder** to the USB. When all
> files have been copied, **verify the download in Sensus Update**. Then update the vehicle by
> safely removing the USB from the computer and inserting the USB into the USB port in the vehicle."

So the stock flow is: download to a folder (USB or HDD) → the tool verifies → user plugs stick into
the car → **IHU auto-detects and installs**. The file layout on the stick is defined by the update
package's manifest file list (see §5).

## 5. Manifest API — cracked

**URL scheme:** `http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml`
(S3-backed; listing denied; exact keys only. Product-path guesses 403 — keys are package IDs.)

**Schema** (UTF-16 XML, from the live app-runtime manifest):

```xml
<?xml version="1.0" encoding="utf-16"?>
<package id="54e40ff89bafa20b9035c67e" partnerId="51f95bbbef91100514870060"
         versionId="556e0b4aef91100d841a5027" name="Sensus Update SPA"
         run="SensusCompressed.exe" arguments="" isActive="true">
  <version arguments="" id="556e0b4aef91100d841a5027" isActive="true" policy="None"
           run="SensusCompressed.exe" name="1.3.2">
    <countryCodes />
  </version>
  <size>12921857</size>
  <files>
    <file path="SensusCompressed.exe" chunksize="1048576" size="137856">
      <checksums>7A3155DE</checksums>            <!-- CRC32, 8 hex -->
      <md5>C482A03CF746BBD1D3ADD2C2FC060893</md5>
    </file>
    <file path="SensusCompressed.7z" chunksize="4194304" size="12784001">…</file>
  </files>
</package>
```

- `countryCodes` → per-version geofencing; `policy`, `isActive` → rollout control.
- Per-file: chunk size (1–4 MB), CRC32 + MD5 → the SDK's chunked transfer + verify pipeline.
- Node lists and chunk data: binary also contains `/nodes/` and `/packages/` path fragments
  (the latter next to JSON-parser error strings; "TransferOptimizer::GetNode received empty
  nodelist"). Exact node-manifest URL not yet cracked (probe guesses 403'd) — next RE target.

**Saved:** `artifacts/manifest_app-runtime_54e40ff8….xml`, `manifest_ui_54e3d4ae….xml`,
`manifest_update_EU_UR146_54d0c8ef….xml` (decoded; the declaration says utf-16 but bodies are
plain ASCII/UTF-8 — don't iconv them).

### 5.1 The vehicle update package — FOUND

Package `54d0c8ef9bafa209404b32cd` (partner `52d4e92eef91100e689f9d22`) is the actual Sensus
update for Benelux:

- `name="EU_UR146_BE-LU-NL"` — **EU Update Release 146**, Belgium/Luxembourg/Netherlands
- version id `6ac4ee52d0289e600597fae7`, `name="1560"`, `policy="Blacklist"`,
  `<countryCodes><countryCode>RU</countryCode></countryCodes>` (RU excluded)
- **size: 1,294,532,174 bytes (1.29 GB)**, two files:
  - `EU_UR146_BE-LU-NL_1560.DBINFO` — 3,333 B, CRC32 `4FBF6CA9`, md5 `B2DE9B75…`
    (small descriptor — almost certainly the IHU-relevant package description)
  - `EU_UR146_BE-LU-NL_1560.zip` — 1,294,528,841 B (1.22 GB), chunksize 4 MB,
    `checksums` field = very long hex blob (per-chunk hash chain, not a single CRC — the SDK's
    chunk verification data), md5 present
- **This zip's file list IS the USB stick layout the IHU auto-detects.** Getting the DBINFO and
  the zip's central directory is the direct route to understanding the IHU-side install trigger.
- Data-transfer URL scheme still unknown: node-list and `/packages/` probes 403'd. The node list
  (GetNodeListWork, count=5) must come from a URL we haven't cracked; RE target in
  SensusDownloadManager.exe / the bootstrap (`/nodes/` + `/packages/` fragments,
  "TransferOptimizer::GetNode").

### 5.2 Node list + data transfer — CRACKED (2026-12-09, proxy capture of a Wine re-run)

Re-ran the bootstrap under Wine (xvfb) through a local logging HTTP proxy
(`cache/scratch/sensus_exe/logproxy.py`, capture in `proxy_capture.jsonl`).
Full scheme, plain HTTP, **no auth anywhere**:

| Step | URL | Notes |
|---|---|---|
| Manifest | `http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml` | as §5 |
| Node list | `http://cache.manifests.reloadedtech.com/nodes/<partnerId>.xml` | per **partner**; `ArrayOfNodeInfo` with Host/NodeId/Path(`/packages/`)/Quota/Weight; 5 nodes observed |
| Data | `http://<nodeHost>/packages/<partnerId>/<packageId>/<versionId>/<filePath>` | HTTP 206 Range GETs at the manifest's per-file `chunksize`; clients spread across weighted nodes and fail over |

Live nodes (Dec 2026): `node9/node10/node12/node15.reloadedtech.com`, `node14.rti-cdn.com`
(weights 10–20). Analytics (`events.analytics…`, `transfers.analytics…`, `geo-location`)
is optional telemetry; downloads complete without it mattering.

**Checksum format decoded:** `<checksums>` is a chain of per-chunk CRC32s —
8 big-endian hex chars per `chunksize`-sized piece (1-chunk file → 8 hex,
4-chunk 12.7 MB file → 32 hex; the 1.29 GB zip's "very long blob" = ~309
chunks). `<md5>` is always whole-file.

**Enumeration is closed:** `/manifests/`, `/nodes/`, `/packages/`,
`/manifests/<id>/history.xml` etc. all return S3 403 — only exact keys are
served, no catalog/listing endpoint. New package IDs cannot be discovered by
probing; they must come from the IHU side or Volvo channels. The 24-hex strings
in SensusDownloadManager.exe are framework constants (one is the empty-string
MD5), not package IDs.

### 5.3 The vehicle-update payload — what's on the stick

Fetched `EU_UR146_BE-LU-NL_1560.DBINFO` (3,333 B, plain UTF-8 text, saved as
`artifacts/DBINFO_EU_UR146.bin`): a **HERE map** descriptor for SPA —
`Supplier=HERE`, `Version=EC4120-47`, `Release=261F0`, `MAP-PN=32433752 AA`,
`hmiver=EUROPE SPA 1560 260818.00`, `MapDeliveryType=2`, `Size=1780062253`
(uncompressed), RegionID=146, localized names/coverage for BE/LU/NL.

Range-fetched the last 4 MB of the 1.22 GB zip and parsed its central
directory (48 entries, list in `artifacts/zip_central_dir_list.txt`):
everything lives under `EU_UR146_BE-LU-NL/` and **everything is `.enc`** —
HERE NDS map data (`NDS/*.NDS.enc`, `EXTENSION/*M.NDS.enc` incl. 3D/routing/
traffic), Nuance TTS (`NUANCE/*.fcf.enc`), plus `DBINFO.ME.enc`,
`PRODUCT.NDS.enc`, `ROOT.NDS.enc`, `PICTURE.BMP.enc` and a
`sha256sums.txt.enc`. So map content is encrypted end-to-end (HERE licensing);
the IHU nav decrypts it internally. The stick layout the IHU auto-detects =
the DBINFO + zip exactly as the manifest lists them (no extra wrapping folder).

**Implication for us:** the *download* side of Sensus Update is now fully
reimplemented on Linux (`tools/sensus_dl.py`, tested byte-identical to the
Windows tool's output — both files sha256-match the Wine-run originals, per-
chunk CRC + MD5 verified). Any package whose ID we know can be fetched and
written to a stick. What remains unknown is the **IHU-side contract**: which
package IDs the IHU accepts for system software (vs maps), and what the IHU
verifies/signs — that lives in the IHU software itself (OpenIHU artifacts or
our own dump).

### 5.4 Official distribution + regional map catalog + IHU-side descriptors (2026-12-09, second pass)

The official support pages (e.g. `volvocars.com/nl/support/downloads/maps/spa/`)
are Akamai-blocked for bots, but their region subpages' "Download voor
Windows/Mac" buttons point at a dedicated, unprotected host:

- `https://sensusupdate.volvocars.com/<os>/spa/<region>` →
  `Sensus_Update_SPA_<Region>.exe` (Windows) / `.dmg` (osx). S3+CloudFront,
  no auth, Range-supported. Verified slugs: `benelux`, `europe`, `germany`,
  `france` (`europa`, `nordics` → 404).
- The Benelux EXE is **byte-identical** to the one analyzed here
  (sha256 `84132af1…`) — the RE was against the current official tool.
- All four regional EXEs share one structure (same 2,452,424 B size, distinct
  content): fixed .rdata layout with five UTF-16 24-hex ids
  (partner-app, partner-vehicle, **vehiclePkg**, uiPkg, appPkg) + the region
  string. App-runtime + UI packages are shared; **only the vehicle package
  differs**:

| region | vehicle packageId | product | layout |
|---|---|---|---|
| benelux | `54d0c8ef9bafa209404b32cd` | EU_UR146_BE-LU-NL | DBINFO + zip (1.2 GB) |
| europe | `546a1287ef91100850d3e1c3` | EU_904 | raw split image (59.1 GiB) |
| germany | `54d0c8b49bafa209404b32cb` | EU_UR142_DE | DBINFO + split zips (3.5 GB) |
| france | `54d0c9839bafa209404b32d3` | EU_UR149_AD-FR-MC | DBINFO + split zips (4.8 GB) |

All were current at map version **1560** on 2026-12-09. Catalog + extraction
recipe: `tools/packages.json`.

**IHU-side stick descriptors** (fetched the small files from the Europe
package — these are what the IHU's updater reads off the stick):

- `MelcoMapUpdateMain_SPA.dat` (184 B, `MelcoMUD_Ver.A`): identifier,
  **`//Signature` = 40 hex chars, shipped ALL-ZEROS by Volvo itself**, CRC,
  total size, divide size (1024 MB), file num (60), `Compress=0`.
- `CHECKSUM` (540 B): 60 lines of 8 hex = per-part CRC32 for the
  `MapImageSPA.001…060` raw 1 GiB parts.
- An all-zero signature on Volvo's own packages is strong evidence the IHU
  map path does **not** enforce signatures on USB content (integrity via the
  CRC files instead). Open item 4 downgraded accordingly — still unproven for
  non-map/system-software paths.
- All DBINFOs share the `DBINFO.ME_EU_Ver1.0` INI format; the Europe-wide
  `DBINFO.ME` adds ScrollableArea polygons, a FilePath map and `SW-ID=90009000`.
- Geofence data lives in the manifest per version: `policy` + `countryCodes`
  (benelux/DE/FR exclude RU; europe excludes IR/RU/TR). Geo endpoint:
  `events.analytics.reloadedtech.com/geo-location` → `{"country_code": …}`.

**Linux tool (subgoal: runnable Linux version of the update tool):**
`tools/sensus_update.py` + `tools/packages.json` — `list`, `inspect`,
`geofence`, `download` (resume + failover + chunk-CRC/MD5), `verify` (stock
"Check Download"), `usb` (auto-detect removable FAT32/exFAT/NTFS stick +
write + stock instructions), `bootstrap` (fetch official EXE/DMG for
provenance). Tested 2026-12-09: downloads byte-identical to the Windows
tool's output; verify catches single-byte corruption; geofence resolves for
all regions; bootstrap fetch sha256-matches the official file.

### 5.5 Non-map products in the Sensus Update channel — Voice Control + Gracenote (2026-12-09, third pass)

The volvocars.com download center carries SPA products beyond maps:
`/nl/support/downloads/voice-control/` and `/nl/support/downloads/gracenote/`
each serve a `Sensus_Update_SPA_*.exe` bootstrap (pages are Akamai-403 to
bots; the EXEs were downloaded by hand and analyzed). Both are the same
Reloaded/SND bootstrap family — same 5-ID `.rdata` layout (§5.4) — but with
**new product partners** and **VBF payloads instead of map zips**:

| Bootstrap | Size (B) | PE version | Product string | sha256 |
|---|---|---|---|---|
| `Sensus_Update_SPA_Voice_Control-3.exe` | 2,452,072 | 1.3.1.2 | "Sensus Update" / "Voice Control" | `7f8c0f45…c10b581` |
| `Sensus_Update_SPA_Gracenote.exe` | 2,805,864 | 1.3.5.0 | "Sensus Update SPA (Gracenote)" | `ebcf3dc8…24056919a6d3` |

Extracted IDs (fixed layout; the app-runtime pair is shared with the map
bootstraps):

| Slot | Voice Control | Gracenote |
|---|---|---|
| partner(app-runtime) | `51f95bbb…` (shared) | `51f95bbb…` (shared) |
| partner(product) | `545be7c7ef9110081ce04fbf` | `545be7f4ef9110081ce04fc2` |
| vehiclePkg | `54731c7eef91100c1c1bb479` | `58e49cbda726d00dcc612cda` |
| uiPkg | `5523a0c09bafa20c7482d8e5` | `58e7d324a726d00fd44bb0b4` |
| appPkg | `54e40ff8…` (shared) | `54e40ff8…` (shared) |

Both product partners' node lists resolve to the same 5-node CDN (§5.2).

**Manifests (fetched 2026-12-09, plain HTTP like §5.2):**

- Voice Control → `name="SPEECH DATA SPA"`, version `31494215AA correct
  version` (versionId `61e5fa218220d515004ab880`), `policy=None`, no country
  codes, `run=""` — **one file: `31494215AA.vbf`, 1,998,633,702 B** (4 MB
  chunks). uiPkg = "Sensus Speech Skin 2015" (Sensus.html tree).
- Gracenote → `name="SPA"`, version `31667039AA` (versionId
  `590add9fa726d008582b1405`), `policy=None` — **one file:
  `31667039AA.vbf`, 2,804,498,761 B**. uiPkg = "SPA Skin" (Sensus.html +
  css/img tree, 1.8 MB).

So the stick layout for these products = **a single VBF file** — the same
auto-detect USB flow as maps, but the payload is a system-software image, not
map data. First system-class package IDs found in the wild (§6.1), and proof
the IHU-side updater consumes VBFs.

#### 5.5.1 VBF v2.5 header — decoded (plaintext)

Range-GET of the first KB of both VBFs (no full download needed):

```
vbf_version = 2.5;
header {
    //**************************************************************************
    //*                  Volvo Car Corporation
    //*     This file is generated by Convert HB2 to VBF For SPA ver. 2.5.36
    //*                        DO NOT EDIT !
    //**************************************************************************
    sw_part_number = "31494215";        // speech;  gracenote: "31667039"
    sw_version = "AA";
    sw_part_type = EXE;
    data_format_identifier = 0x10;
    ecu_address = 0x1201;               // identical in both
    file_checksum = 0x25522EE8;         // speech;  gracenote: 0xC927EC16
}
<6 zero bytes><HB2 payload …>
```

- VBF = **Volvo Backup File**, the VIDA/DiCE reload container; the inner
  payload is **HB2** (Volvo's binary software-image format), converted by
  "Convert HB2 to VBF For SPA" v2.5.36 (speech) / 2.5.35 (Gracenote).
- `data_format_identifier = 0x10` identifies the inner HB2 format;
  `ecu_address = 0x1201` is the target module address in both packages;
  `sw_part_number` = Volvo part number (31494215 speech data, 31667039
  Gracenote DB), `sw_version = "AA"`.
- The header is **unencrypted plaintext** — an IHU-side VBF consumer can read
  part number/version straight off the stick (same detection pattern as the
  map DBINFO).
- Saved heads: `scratch/voice_control/vbf_head_128k.bin` (speech, 128 KB),
  `vbf_gracenote_head.bin` (4 KB).

#### 5.5.2 Attachment verification (map package)

The user-supplied `EU_UR146_BE-LU-NL_1560.zip` + `.DBINFO` are byte-identical
to CDN package `54d0c8ef…`: zip md5 `4A55A5079155F94C97679AAE663B4F5F`,
DBINFO md5 `B2DE9B7570A4E6F098DDF6E9C2882D50` — both match the §5.1 manifest
entries exactly (sizes 1,294,528,841 / 3,333 B). The full stick set is now in
hand locally.

#### 5.5.3 Map `.enc` containers — structural observations (NDS task handoff; *superseded by §5.6, 2026-12-10*)

All 48 zip members are `.enc`; headers/tails compared across the extracted
small members (`scratch/map_enc/`, 25 files):

- **NDS container geometry**: every `*.NDS.enc` has size ≡ 8 (mod 4096) →
  8-byte file header + N × 4 KiB blocks.
- **Per-family keystream**: identical 16-byte ciphertext prefixes within a
  family — NDS family `6f30ac69a8e654a16101d8a4145b2bec…`, POI_AGGREGATE
  `.db` shares the first 16 B then diverges, `.fcf` family `b00e8c5b32cdc27c`
  + per-file varying 8 B, `.zcf` family `6cf99288b5d950b0` + per-file 8 B;
  `DBINFO.ME.enc`, `PICTURE.BMP.enc`, `sha256sums.txt.enc` each unique.
- **Keystream repeats per 4 KiB block**: in `ROOT.NDS.enc`, 97.4% of sampled
  offsets satisfy `ct[i] == ct[i+4096]` (identical/empty blocks under an
  identical per-block keystream); the 16-byte pattern `921bb96a64e019af`
  occurs 10k–42k times per NDS file at 8-byte-aligned offsets.
- **Universal 8-byte tail**: ciphertext `849372da0a450648` ends ROOT/PRODUCT/
  SHARED/SHAREDM/NUANCEM (`.NDS`), POI_AGGREGATE_LUX (`.db`), FREQ_LUX_GED
  (`.fcf`) and sha256sums.txt — across four different families → a common
  trailer (plaintext or shared tail keystream).
- Not a short repeating XOR key (3.3 KB keystream derived from
  DBINFO.ME.enc vs the stick-DBINFO plaintext: no period ≤ 64), and the
  keystream is not global across families (PICTURE/DBINFO/sha256sums
  cross-checks disagree). NDS.Live's open specs (nds.live/specs) currently
  cover only tiling/math — the container format is not public.
- **Leads for the decryption task**: per-block counter-reset CTR (period
  4096) with per-family key/IV; known-plaintext anchors (stick DBINFO ↔
  DBINFO.ME.enc; sha256sums line structure; NDS 8-byte header once the magic
  is known); the IHU decrypt routine lives in the nav stack (MapUpdate/Navi)
  or OpenIHU artifacts.

#### 5.5.4 Gracenote VBF — full-file reverse engineering (2026-12-09/10)

Full download of `31667039AA.vbf` (2,804,498,761 B; 2m23s via node10; md5
`F981540EDA60E9338B65A2B2F1CF3610` = manifest value ✓) and RE of its
internals. Public VBF-format knowledge used: consp/vbfdecode (container
walk), EWYan/vbf-tool (CRC algorithms, VBT layout, `data_format_identifier`
semantics: **0x00 = Uncompressed, 0x10 = Compressed**), daftracing/VBFlasher
(P3-era flasher; CRC-16/CCITT-FALSE over blob data).

**Container — blob chain.** After the text header's `}` (payload starts at
0x246) the file is a chain of big-endian blobs:

```
[DATA_START u32][DATA_LENGTH u32][DATA …][DATA_CRC u16]   × N
```

A walk of all 7 blobs lands **exactly on EOF** (verified locally):

| # | Offset | DATA_START (loc) | Size | CRC field |
|---|---|---|---|---|
| 0 | 0x246 | 0x00000000 | 606 | `ae85` |
| 1 | 0x4AE | 0x00000000 | 72 | `de44` |
| 2 | 0x500 | 0x00000048 | 328,985,830 | `4135` |
| 3 | 0x139BF1F0 | 0x1E966848 | 71,429,541 | `1bad` |
| 4 | 0x17DDDF9F | 0x2931DC48 | 73,683,863 | `1ad8` |
| 5 | 0x1C423340 | 0x3077C448 | 21,214,563 | `9f9e` |
| 6 | 0x1D85E8AD | 0x323D8048 | 2,309,183,634 | `023c` |

`DATA_START` = **offset within the target (IHU) image** — monotonically
increasing across the five data blobs (blob0/1 = product-info + small record
at 0). The speech VBF by contrast: all loc=0 — [640 B info][1.998 GB image]
[9,688 B][85 B] — one image written at offset 0, EOF-exact as well.

**file_checksum — SOLVED.** `zlib.crc32(file[0x246:])` = `0xC927EC16` = the
header field **exactly**: standard CRC-32 (IEEE) over the entire blob region
(every blob header + data + CRC field, to EOF) — same algorithm as EWYan's
`CRC_32_IEEE802`.

**Per-blob 2-byte CRC — open.** Family is CRC-16 (EWYan: `CRC_16_IBM_3740`;
the catalogue equates it to poly 0x1021 / init 0xFFFF / no reflect =
CCITT-FALSE, check 0x29B1; VBFlasher uses CCITT-FALSE for P3 blobs). But
neither small blob's field matches CCITT-FALSE — nor 511 other
poly/init/reflect/xorout variants — over data-only, header+data, skip-offset
(1…256) or chained-init ranges. Leading hypothesis: **the CRC covers the
decompressed data** (the IHU verifies what it writes) — testable once the
payload codec is cracked.

**Payload codec (`data_format_identifier = 0x10`) — proprietary; decoder
IHU-side. [SUPERSEDED 2026-12-13 — §5.5.5: standard Okumura LZSS EI=10/EJ=4, cracked
locally; the negatives below were a first-pass decoder bug]** Exhaustive negatives on blob2 (329 MB; first 8–31 MB analyzed):
raw deflate / zlib / LZMA (dicts 1–512 MB, props-byte-derived lc/lp/pb,
offsets 0–32 incl. odd) / bzip2 / raw brotli — all fail at byte 0; no zlib
substreams at any offset; no fixed-position byte fields (residue classes mod
8…128); no repeated 4 KiB blocks; entropy 7.879 bits/B (compressed, not
encrypted). Positives:

- **0x7e record framing**: in the speech VBF's filler region a 0x7e marker
  occurs every 15 bytes, each followed by a counter byte `(17 + 34k) mod 256`
  and 0x3c/0x3d — the encoder's own record/position counter embedded in its
  output; filler units repeat with an exact 5877-byte period (20+ identical
  periods). In Gracenote blob2, 0x7e density is 0.17% (under-random 0.39% →
  escaped marker), delta-15 stays the dominant inter-marker distance, record
  spans vary 2…1920+ bytes.
- Sparse-bitmap-like leading region of blob2 (single-bit bytes dominate).
- Per-blob compression ratios 1.47–2.48× — dense source content (the
  Gracenote DB is already compact).

→ The 0x10 payload is a **proprietary Volvo "Convert HB2 to VBF" codec**; the
decoder lives in the IHU's updater (MapUpdate.exe / OTAManager.exe — OpenIHU's
HDD image or our own dump). No public tool unpacks it: consp, gorgiaxx, EWYan
(generator only) and VBFlasher all parse the container, and Sirse/VolvoTools
states it outright — *"Packed VBF not supported — images with data_format_identifier
!= 0 are rejected (no unpacker)."*  **[SUPERSEDED by §5.5.5 — 2026-12-13: the
codec is public-domain Okumura LZSS after all and `tools/vbf_inspect.py` unpacks it;
the parse-only tooling claim still stands. See below.]**

#### 5.5.5 Payload codec — SOLVED (2026-12-13, tools/vbf_inspect.py + tools/vbf_lzss.c)

Re-fetched head slices (scratch had pruned) and swept bit-level codecs on the
**small info blobs** (606 B / 72 B / 640 B) instead of blob 2 — they decode
byte-exact with the public-domain **Haruhiko Okumura LZSS** (EI=10, EJ=4:
1 KiB ring init `' '`, MSB-first flag bits, flag 1 = 8-bit literal, flag 0 =
10-bit pos + 4-bit len, copy len+2, pos 0 = stream end):

```
gracenote blob0 (606 B) -> 1123 B  crc16=AE85 match   (VBF header copy, file_checksum=0x00000000)
gracenote blob1 (72 B)  ->   72 B  crc16=DE44 match   (VEHICLE_INFO_Ver1.0 / [Version] DataName=CDDB v SPA/17/13/300)
speech blob0 (640 B)    -> 1147 B  crc16=A89D match   (same VBF header, ver 2.5.36)
```

**Per-blob CRC16 = CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflect/xorout)
over the DECOMPRESSED data** — the §5.5.4 leading hypothesis confirmed on all
three small blobs; the earlier 511-variant negatives were computed over
compressed data (wrong scope). On blob 2 itself, the first-pass Okumura attempts
failed for a subtle reason: my quick decoders mis-handled the **terminator
semantics** (pos-0 alone vs the (pos,len)=(0,0) pair in some public variants)
and/or the stream-exhaustion rule. Re-run with the corrected decoder on the
8 MiB head slice: decodes cleanly to 15,975,090 B (ratio 1.9×), maxback 1023
(full 1 KiB ring), entropy 6.32, and the decoded payload **starts with
`SQLite format 3`** — the Gracenote product payload is a SQLite music DB
(tables `gdb_info`, `album_storage`, `audio_work_storage`, `contrib_storage`;
`gnsdk_library_version 3.11.10`, `gdb_version 1.1.1.1363 (GL-9010)`). The
0x7e/counter record framing observed in §5.5.4 is a property of the *encoded*
stream over structured records, not a separate codec layer.

2026-12-13 UPDATE — `vbf_inspect.py decode-all` ran over the COMPLETE files
(both re-downloaded with chunk CRC + MD5 verify): **all 7 Gracenote blobs and
all 4 speech blobs decoded with `crc16 OK`** — the codec + CCITT-FALSE-over-decompressed
rules are proven on 4.8 GB, no exceptions. Payload contents (full-file decode):

| VBF | blob | decoded | content |
|---|---|---|---|
| gracenote | 0 | 1123 B | VBF header copy (`file_checksum=0x00000000`) |
| gracenote | 1 | 72 B | `VERSION_INFO_Ver1.0` INI — `DataName=CDDB`, `Version=SPA/17/13/300` |
| gracenote | 2 | 513 MB | SQLite: `album_storage` 198,295 · `contrib_storage` 215,868 · `audio_work_storage` 3,059 · `mood_mapping_table` 101 |
| gracenote | 3 | 178 MB | SQLite: gnsdk lists — `gdb_info` 608, `gnsdk_list_init_data_table` 567, ~570 `ldata_*` tables |
| gracenote | 4 | 122 MB | SQLite: text indexes — `track_table` 1,119,145 · `album_title_table` 189,797 · contrib word/name/album tables |
| gracenote | 5 | 30 MB | SQLite: `toc_table` 65,288 (CD track-order-of-content lookups) |
| gracenote | 6 | 2.04 GB | SQLite: `images_300x300` 114,537 rows — the album cover art (explains the 91%-literal, weakly-compressible stream) |
| speech | 0 | 1147 B | VBF header copy |
| speech | 1 | 1.98 GB | **MSDOS5.0 FAT volume image** (the SDS language/voice data laid out as a filesystem) |
| speech | 2 | 21 KB | ZIP: `SDS/ARS/Dummy.txtArabic…` — per-language dummy files (language manifest) |
| speech | 3 | 115 B | INI: `FORMATVERSION:2.0.0` · `SPCAPL,SPCDB,MAPDB` · `DBVER:2020100` |

So blobs 2-6 form the 2.98 GB Gracenote CDDB target image (the `loc` chain is contiguous);
the speech VBF writes a 1.98 GB FAT volume + 3 sidecar records. The Gracenote DBs are
directly queryable with sqlite3 (art covers readable as JPEG BLOBs) — full Phase-1
"what is on the box" data for the SDK plan, no car needed.
The IHU-side decoder hunt (F2.3) is confirmation only now; what remains IHU-side
is acceptance/ECU-address semantics (F2.1/F2.3 write targets).

**2026-12-13 — speech volume read with `tools/mapimg.py`** (it is a FAT32 volume:
bps=512 spc=16 rsvd=8222 fatsz32=12273, `totsec32=25165824` = 12 GiB declared vs 1.977 GB
actual → same declared-vs-used quirk as the Europe image, A4's geometry question again):
root tree = `ASR/` (`MODEL`, `SAMPA2_1`, `SOUND`, `VERSION TXT` = DataName1/2/3=CTX/DCT
ver 0307), `SDS/<LANG>/SPEECH~N.INI` (POI + dictation settings, J.D.Power 2018 vocab),
`TTS/` (`CLM`, `DSRC`, `LANGUAGE`, `LID` — `DATARE1.TXT` is the engine layout doc:
-VfA engine, CLCData, EngineLang Female/Male, Userdata, CLM/LID/TextPP mapping),
plus `CTX/`, `DCT/`, `PHONET~1/` (per-language `DAB_<LANG>.TXT` pronunciation tables),
`ICON/`. So the speech product = ABBYY/Nuance-style ASR+TTS data as a plain FAT filesystem
— `mapimg.py cat/extract` pulls any of it. No compression, no encryption in the payload
once the VBF codec is undone.

**Public VBF ecosystem (2026-12-09):**

| Project | What it gives |
|---|---|
| consp/vbfdecode | Container walk; Ford/Mazda VBF (CAN-frame ECU images) |
| gorgiaxx/vbf_extractor (MIT) | Volvo/Geely VBF; header fields incl. `sw_signature`, `verification_block_root_hash` (SHA-256 VBT) |
| EWYan/vbf-tool (Rust) | **Generator** bin→VBF: `file_checksum` = CRC-32 (IEEE) over payload; per-blob CRC-16/IBM-3740; VBT payload = 44 B `[addr,len,fmt,nblk,start,len,sha256,crc16]`; `data_format_identifier` semantics |
| daftracing/VBFlasher | P3 ECU flasher over J2534; CCITT-FALSE blob CRCs; Lark-grammar header parser |
| Sirse/VolvoTools | P3 fork; documents the packed-VBF gap |

**VBT / signatures**: the SPA VBFs carry neither `verification_block_*` nor
`sw_signature` fields (those appear on newer Geely VBFs) — integrity is
`file_checksum` CRC-32 + per-blob CRC-16 only. Same no-signature story as the
map path (§5.4, docs/apps/sensus-app-sdk.md §5.3).

**OpenIHU.com** (fetched 2026-12-09): artifact list confirmed — IHU security
codes, SBL, *complete VBF reload files for IHU and OS*, HDD image, AA/CarPlay
EXEs, engineering-mode docs; "You say QNX, we say Windows Embedded"; explicit
Aurora/IHU-Deployment split notice. Their VBF reload files are the same
format family — the IHU-side 0x10 decoder will be in that HDD image.

### 5.6 Map `.enc` payload — keystream cracked: per-family repeating 8-byte XOR (2026-12-10)

The 48 map-zip members are all `.enc` (§5.5.3 handoff; 25 small members in
`scratch/map_enc/`, full Benelux zip md5-verified §5.5.2). Known-plaintext +
filler analysis cracked the container encryption. **Supersedes §5.5.3.**

**The cipher — repeating 8-byte XOR keystream, per file family.**
NDS-family key: **`92 1b b9 6a 64 e0 19 af`**, repeating from byte 0.

Proof chain (each step re-runnable against `scratch/map_enc/` + the zip):

1. **Zero runs.** Empty NDS regions are zero plaintext; under an 8-byte key
   the ciphertext over a zero region *is* the key. ROOT.NDS.enc's dominant
   8-gram `921bb96a64e019af` (10,107×, 100% 8-byte-aligned) is the raw
   keystream: XOR it out and ROOT gains a **16,360 B consecutive zero run**
   (@0x4010; PRODUCT/SHARED/SHAREDM/NUANCEM: 16,376 B each @0x28008/0x10008/
   0xc008/0x8008). A wrong key can't produce 16 KB of zeros.
2. **Structured header.** All six small NDS-family members decrypt to the
   same 64-byte container header (table below): shared magic
   `fd2b1503cc064d0e f31a61ce70bb3243`, type field [16:24], per-file field
   [24:32], zero [32:40], group fields [40:56], universal `4deb2c8fc5c61c4b`
   [56:64]. SHAREDM's [24:32] equals its [40:48] group value — [24:32] acts
   like a content ID, [40:48] a reference.
3. **Common trailer.** All six end with plaintext trailer `1688cbb06ea51fe7`
   (ciphertext `849372da0a450648` = trailer ^ key ✓). The old "universal
   8-byte tail" (§5.5.3) was this trailer *encrypted*; the same tail closes
   FREQ_LUX_GED.fcf and sha256sums.txt.enc → those families share the key.
4. **Big members.** Head-256 KB of FTS/ROUTING/BMD/TIM/SPEECHM/NAME/POI
   `.NDS.enc` read straight from the zip: magic exact on all seven,
   9,363–31,234 zero units per head → the key holds across the full 1.2 GB
   (18 `.NDS` + 3 `.db` = 21 NDS-family members).
5. **Cross-check.** Zip-extracted SHARED.NDS.enc == `map_enc/` copy,
   byte-identical.

**NDS-family container header (decrypted, 64 B):**

| [off] | value(s) |
|---|---|
| 0:8 | `fd2b1503cc064d0e` — container magic (all six) |
| 8:16 | `f31a61ce70bb3243` (all six) |
| 16:24 | `fda0912469d1e161` (.NDS) · `8279c1552339ed53` (.db) |
| 24:32 | per-file: ROOT `ef39d0c76c75f73e` · PRODUCT `41726194d8c5f121` · SHARED `2414bbdb6b62e695` · SHAREDM `e049287101e4917e` · NUANCEM `9c734da9753e7e52` · .db `ea5bbb3a28b4dac5` |
| 32:40 | `0000000000000000` (all six) |
| 40:48 | ROOT/PRODUCT `ab6ae3411e43ca12` · SHARED/SHAREDM/NUANCEM `e049287101e4917e` · .db `7f5a06b9639e3344` |
| 48:56 | `0000000000000000` (.db: `f33a1d1b353f42fc`) |
| 56:64 | `4deb2c8fc5c61c4b` (all six) |

Geometry unchanged: `[8 B header][N × 4 KiB blocks]` (size ≡ 8 mod 4096);
the trailer lives inside the last block (NUANCEM ends `921b…×3 + trailer`).

**Per-family key table:**

| Family | Members | Keystream | Evidence | Status |
|---|---|---|---|---|
| NDS (`.NDS` + `.db`) | 21 | `921bb96a64e019af` | zero runs, header, trailer, 7 big members verified | **CRACKED** |
| Nuance `.zcf` | 6 | `921bb96a64e019af` | 2,971 / 2,977 zero units per file | **CRACKED** (same key) |
| Nuance `.fcf` | 18 | `921bb96a64e019af` | FREQ_LUX_GED trailer ✓; FREQ zero runs; CITY fillers (`b04b5f52…`×344) decrypt to a repeating plaintext record (`2250e638…`) under this key; no ASCII city names — binary format | probable |
| `sha256sums.txt` | 1 | `921bb96a64e019af` | tail = standard trailer ✓; body not ASCII at offsets 0 or 8 (binary record file?) | probable (tail) |
| `PICTURE.BMP` | 1 | open | candidates: `b4c5e4b2ac0d5250` (its raw filler ×10,277; 672 B zero run under it) or `921b…` (tail `27dd3a41…` ≠ standard trailer); no `BM` magic at 0/8 under either | OPEN |
| `DBINFO.ME` | 1 | **not 8-periodic** — longer keystream | known-plaintext vs stick DBINFO: 57-byte certain common prefix (`DBINFO.ME_EU_Ver1.0\r\n// Map Info\r\n[Map]\r\nDisplay<Market>=`) → first 57 B of ks recovered (`80787f22bb1be594…` align-0 / `22c3183aa5585c29…` align-8, pending the 8-byte-header question); no period < 800 | PARTIAL |

Different file types → different encryption, but most families collapse to
one shared key; `DBINFO.ME` and `PICTURE.BMP` are the exceptions (DBINFO.ME
a longer stream, BMP unresolved). Two readings fit the data: per-family keys,
or one default key with two exceptions — indistinguishable so far. The §5.5.3
negative result ("no period ≤ 64 in the DBINFO-derived keystream") was
family-confused: that stream is DBINFO.ME's own, not the NDS family's.

**Tool + artifacts:** `tools/map_enc.py` (key table, `verify`/`decrypt`/
`decrypt-dir`/`zip-member`, stdlib-only); decrypted small members in
`scratch/map_dec/`. REA 7.0 archive inventory of the full zip (48 members,
content-addressed, 0 integrity contradictions; zip sha256 `400eb5e5…`):
evidence `ev_6e32c6a3…` (summary `ev_5fbad1ef…`).

**External corroboration (search pass 2026-12-10):**

- `bwesterb/volvo-sensus16-maps` (MIT, Go) — independent downloader for the
  same channel: same manifest/nodes/packages scheme over HTTPS, region→
  package-ID catalog in `regions.go` (incl. market images + `russia`), stick
  naming `<MARKET>_UR<n>_<ver>.zip[_of_NN]` / `.DBINFO`, image marker
  `EU_904_DBINFO.ME`. Clone: `scratch/bw_maps/`.
- Volvo TJ 36745.1.1 (`scratch/ntsb_tsbs.pdf`): the base map must be installed
  before increments; an increment on a map-less IHU won't start.
- HERE blog (2017): Volvo SPA maps are NDS, incremental OTA delivered via
  the Volvo cloud.
- Sensus Navigation MY21 manual (TP33375): region updates vs full reinstall
  on map-structure change; USB requirements.
- gisarea forum: HERE SD-card map encryption (Nissan LCN2, Bosch) — related
  product family, different container.

**The update flow, end to end (assembled):**

1. **PC** — Sensus Update (Reloaded SND): manifest → node list → chunked CDN
   Range-GETs, per-chunk CRC32 chain + whole-file MD5 (§5, §5.2; reimplemented
   by `tools/sensus_dl.py`, independently by bwesterb).
2. **Stick** — region layout: `<…>.DBINFO` + `<…>.zip` (auto-detected); or
   market image: `EU_904_DBINFO.ME` + `MapImageSPA.001..060` (raw 1 GiB
   parts, `Compress=0`, per-part CRC32 in `CHECKSUM`) +
   `MelcoMapUpdateMain_SPA.dat`. Base before increment (TJ 36745.1.1).
3. **IHU** — `MapUpdate.exe`: detect → DBINFO (MAP-PN/version/RegionID/Size) →
   unzip → decrypt per family → NDS containers onto the map volume; `NUANCE/`
   = TTS city/POI pronunciation data; `PICTURE.BMP` = map preview;
   `sha256sums.txt` = integrity. No signatures on any path.
4. **System software** — Gracenote/speech ship as single-file VBFs through the
   same stick flow (§5.5); container cracked, 0x10 codec still IHU-side.

**Open:** BMP key; DBINFO.ME ks generator (57 B recovered — PRNG fit pending);
sha256sums body format; NDS container structure parse (HERE wrapper or
standard NDS? the open NDS.Live specs cover tiling/math only); full 1.2 GB
decrypt run; IHU-side detection/install logic (OpenIHU image / car dump);
VBF 0x10 codec. Note: the Europe *image* parts (`Compress=0` + per-part
CRC32) may be plaintext raw images — fetching part 001 would show whether the
whole *installed* (already decrypted) map filesystem is downloadable without
a car dump.

### 5.7 Manifest + container status (2026-12-12)

Update on the §5.6 "Open" list — full detail in
`docs/navigation/sha256sums-format.md` and `docs/navigation/map-image-fat32.md`:

1. **Europe volume manifest cracked.** `SHA256SUMS.TXT` (extracted from
   image part 001 — a raw FAT32 volume, `tools/mapimg.py`): 577 `;`-records
   `tree;market;package;region;category;name;date;time;size;sha256`.
   Hashes cover the *installed* content (63,362,663,663 B total vs 1.29 GiB
   stick) — container bytes ≠ installed bytes. 18 × ROOT.NDS (81,920 B) =
   per-region/per-package SQLite roots. Tool: `tools/sha256sums.py`.
2. **Full decrypt run done.** `map_enc.py decrypt-zip`: 48 members →
   `artifacts/map_full` (8 s); trailer OK 23/48, magic OK 21, raw copies 2
   (PICTURE.BMP, DBINFO.ME). Container families now mapped: NDS (21),
   ZCF (6 — magic `fee22be2d139491f`, NDS zeroruns), FCF (13 — magic
   `22153531562ddbd3`, mixed trailers), bare `sha256sums.txt`, 2 open.
3. **sha256sums body format still open** — 513 × 8 B slots + trailer;
   13 negative hypothesis families documented (XOR-period, digest/CRC/size
   searches, codecs, block hashes); the only structural signal is 19
   repeated 8-byte blocks. Decisive step: IHU consumer code (F2).
4. **Still open:** BMP + DBINFO.ME keys; install conversion (gates
   member-level digest verify); IHU detection/install logic; VBF 0x10 codec.

## 6. What's still missing (open questions)

1. ~~The vehicle-update package ID(s)~~ — **resolved for the public channel**:
   the Benelux map package (`54d0c8ef…`) is embedded in the bootstrap and fully
   fetchable (encrypted HERE map data), and §5.5 adds the two non-map products
   Volvo distributes — **SPEECH DATA SPA** (`31494215AA.vbf`) and **Gracenote**
   (`31667039AA.vbf`), both single-file VBF system images. First system-class
   package IDs found in the wild. The catalog is still closed (no listing
   endpoint), and the package that would carry a custom-app component
   remains undiscovered — IHU side (engineering mode / SBL / OpenIHU docs).
2. ~~Node/transfer URL scheme~~ — **resolved** (§5.2) and proven with
   `tools/sensus_dl.py`.
3. **IHU-side USB detection** — the *map* path is now mapped (§5.4: Melco MUD
   descriptors + CHECKSUM files on the stick; zip vs raw-split layouts). Still
   unknown: what the IHU looks for beyond maps (system software / sideloaded
   apps) — lives in the IHU software (OpenIHU artifacts / own dump).
4. ~~Whether the IHU verifies signatures on USB content~~ — **strong evidence
   it does not for the map path**: Volvo's own packages ship an all-zero
   40-hex `//Signature` field (§5.4), with integrity via CRC files instead.
   Unproven for non-map/system-software paths.

## 7. Linux-port path (owner's wish) — PROVEN

The download side is **done and tested**: `tools/sensus_dl.py` (stdlib-only)
fetches manifest → node list → chunked Range GETs across weighted CDN nodes
with resume + failover, verifies the per-chunk CRC32 chain + whole-file MD5,
and writes stick-ready files. Live test (2026-12-09): package
`54e40ff8…` (Sensus Update SPA 1.3.2) downloaded and **sha256-identical** to
the Windows tool's output (`98d37e08…` / `4ced01db…`). The HTML UI could be
replaced by this CLI or reused in a browser.

What the port still can't do: pick *which* system-software package the IHU
would install (no catalog — see §6.1), and it says nothing about IHU-side
acceptance/signing. For maps, the flow is complete end-to-end from Linux.

## 8. Artifact locations

- Repo: `tools/sensus_dl.py` (Linux downloader), `tools/sensus_update.py`,
  `tools/map_enc.py` (map `.enc` decryptor, §5.6), `tools/packages.json`
  (catalog incl. the §5.5 products), `docs/updates/sensus-update-tool-analysis.md`,
  `docs/apps/sensus-app-sdk.md` (tracked).
- User attachments (2026-12-09): `~/.hermes/profiles/prive/attachments/` —
  `EU_UR146_BE-LU-NL_1560.zip` + `.DBINFO` (md5-verified = CDN package
  `54d0c8ef…`, §5.5.2), `Sensus_Update_SPA_Voice_Control-3.exe`,
  `Sensus_Update_SPA_Gracenote.exe`.
- Scratch (update track): `/home/<user>/.hermes/profiles/prive/cache/scratch/`
  - `voice_control/` — voice/gracenote manifests (`manifest_voice_54731c7e.xml`,
    `manifest_58e49cbd.xml`, `manifest_58e7d324.xml`), node lists
    (`nodes_545be7c7.xml`, `nodes_545be7f4.xml`), VBF header captures
    (`vbf_head_128k.bin` = speech 128 KB, `vbf_gracenote_head.bin` = 4 KB),
    **`31667039AA.vbf`** (full Gracenote VBF, 2.6 GB, md5-verified),
    `vbf_gracenote_head_32m.bin` / `vbf_gracenote_tail.bin`,
    `speech_blob_tail_9688.bin` / `speech_blob_tail_85.bin`,
    `ui_spa_skin/` (SPA Skin UI package), `openihu.html`,
    `vbf_re/` (consp vbfdecode.py, gorgiaxx vbf_extractor.py, EWYan/vbf-tool
    Rust sources, VBFlasher sources, crc docs)
  - `map_enc/` — 25 small members extracted from the map zip + per-member
    header table (the `.enc` container observations, §5.5.3)
  - `map_dec/` — decrypted small members (§5.6; NDS family with the
    `921bb96a64e019af` key, PICTURE.BMP with the `b4c5e4b2ac0d5250` candidate)
  - `bw_maps/` — clone of `bwesterb/volvo-sensus16-maps` (MIT Go downloader;
    independent RE of the same channel, §5.6)
  - `ntsb_tsbs.pdf` — Volvo TJ 36745.1.1 "Sensus Navigation Map installation
    via USB" (base-map-before-increment rule)
- Scratch (map track): `/home/<user>/.hermes/profiles/prive/cache/scratch/sensus_exe/`
  - `wineprefix/…/Temp/Volvo/Sensus Update/SPA/` — raw Wine-run output (backtrace.txt, logs, transfers, packages)
  - `spa_backup_*/` — earlier Wine-run download dir (moved aside 2026-12-09)
  - `artifacts/` — SensusCompressed.exe/.7z, decoded manifests, extracted app (`sensuscompressed/`),
    `nodes_52d4e92e.xml` + `nodes_51f95bbb.xml` (node lists), `DBINFO_EU_UR146.bin`,
    `zip_central_dir_list.txt` (48-entry map zip layout), `zip_tail.bin`
  - `logproxy.py` + `proxy_capture.jsonl` — the proxy capture that cracked §5.2
  - `dl_test/` — downloader output (byte-identical to Wine-run originals)
  - `ascii.txt`, `utf16.txt` — bootstrap string dumps; `search_*.json`, `trace_*.json`, `decompile_*.json` — REA outputs
- These stay out of git (scratch is gitignored by the repo's `.gitignore` rules for `artifacts/`;
  the repo itself only tracks the markdown analyses).