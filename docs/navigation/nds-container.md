# NDS container / HERE Volvo-wrapper format — public-source research (D3)

Researched 2026-12-10 against public sources only (no car, no IHU binaries).
Question: **does any public spec or public RE document the container format of
the Volvo SPA Sensus map delivery members** — the 64-byte-header, 4 KiB-block,
trailer-topped containers revealed by decrypting the `.enc` members with the
repeating 8-byte XOR key `921bb96a64e019af` (docs/updates/sensus-update-tool-analysis.md §5.6)?

Companion files: `docs/updates/sensus-update-tool-analysis.md` §5.5.3–§5.6 (local findings),
`docs/navigation/map-image-fat32.md` (Track A notes), plan Track D (D1 parser,
D2 installed-vs-delivery, D3 = this doc).

## 0. Known / unknown — up front

| # | Question | Verdict | Confidence |
|---|---|---|---|
| Q1 | Do the NDS.Live open specs describe a container/filestore layout matching 8 B header + 4 KiB blocks + trailer? | **No.** The only open NDS.Live spec is *Coordinates & Packed Tile IDs* (verified live 2026-12-10; saved copy byte-identical). NDS.Live explicitly "does not specify a physical storage format"; FileStore is a member-level, SQLite-based concept. No public spec has the 8 B/4 KiB/trailer layout. | proven (negative) |
| Q2 | Any public spec for a HERE/Volvo delivery wrapper with these characteristics? | **None found.** No public spec; no public RE of this exact container. Closest public relatives: `mynetx/mib2-navi-psf` (HERE NDS 2.5.4 `.psf` files on VW MIB2 SD cards — LZMA blocks, plaintext index, no encryption), `sapphire-bt/lcn2kai-decompress` (Nissan Connect 3, `CPRNAV_2`, 16 KiB blocks), gisarea/Bosch `CRYPTNAV` (Nissan LCN2). All are per-OEM RE of *different* containers over NDS-family data. | proven (negative) + inferred relatives |
| Q3 | `bwesterb/volvo-sensus16-maps`: container handling? | **None.** Pure delivery-channel downloader: manifest/nodes/packages fetch, chunk CRC32 + MD5 verify, stick write by filename regex. Zero issues/PRs (GitHub API, 2026-12-10). Corroborates stick naming (`<MARKET>_UR<n>_<ver>.zip`, `MapImageSPA.NNN`, `MelcoMapUpdateMain_SPA.dat`, `EU_904_DBINFO.ME`) but adds no container knowledge. | proven |
| Q4 | Magic bytes as hex strings on the web? | **No hits.** `fd2b1503cc064d0e`, `f31a61ce70bb3243`, `4deb2c8fc5c61c4b`, `1688cbb06ea51fe7`, `fda0912469d1e161` (plus type/universal/trailer variants) searched across exa/ddgs web search, Sourcegraph, searchcode, grep.app, GitHub code search — nothing. Local probe: not an MD5/SHA1/SHA256 digest of ~40 candidate name strings (any offset/endianness). | proven (negative) |
| Q5 | `MapImageSPA` / `MelcoMapUpdate` / `Melco MUD` format references? | **No format spec; strong lineage corroboration.** "Melco" = Mitsubishi Electric, Volvo's navigation supplier (Microsoft 2002 press release). The `MelcoMapUpdate{Dele,Main,Senario,Version}` family is the map-update descriptor set of the Melco/Sensus nav platform, shared with Mercedes NTG4.5; forum-documented `MelcoMapUpdateMain_45.dat` carries `//Identifier` + `//crc` lines — the same comment-line style as our 184 B `MelcoMUD_Ver.A`. SPA's MUD file is a descendant of that family. No public spec of the MUD format itself. | forum-corroborated (labeled) + 1 primary source (Melco identity) |
| Q6 | Volvo SPA map NDS structure generally? | **Well attested at the product level, undocumented at the container level.** HERE supplies Volvo SPA maps in NDS since 2015 (NDS Association blog); HERE blog 2017: NDS format, incremental updates, OTA via Volvo cloud; NDS Conference 2020 HERE slides: "Update Region packages and incremental patches" — the `EU_UR146` naming = EU Update Region 146. TJ 36745.1.1: base map before increment. The *container* around the NDS files stays undocumented. | proven (product level) |

**What stays open until IHU binaries are in hand:** §8 — the header-field
semantics, the block-map/index location, wrapper-vs-installed byte layout, the
key/keystream implementation, and what the NDS reader inside the IHU does with
the wrapper-stripped body.

Source numbering `[S#]` in the table below resolves at §9.

---

## 1. Q1 — NDS.Live open specifications

### 1.1 What is actually open

The saved copy `$SCRATCH/voice_control/nds_specs.html` (8,586 B) is
**byte-identical to the live page** `https://www.nds.live/specs` as fetched
2026-12-10 (`cmp`, both 8,586 B) [S1][S2]. Its complete spec inventory is one
entry:

- *Coordinates & Packed Tile IDs* — "How NDS.Live encodes WGS 84 coordinates
  as integers, derives Morton codes, divides the Earth into a global tiling
  scheme, and packs Tile IDs into 32 bits" [S1]. The detail page
  `nds.live/specs/tiling-and-coordinates` covers: coordinate encoding
  (x = floor(lon·2³⁰/90), 32-bit signed), Morton codes, tile levels/matrix,
  the 32-bit packed tile ID, and reference code in six languages
  (`ndslive-math`, github.com/ndsev/ndslive-math) [S3].

The page's own framing: "Foundational parts of the NDS.Live specification are
now fully open… **We'll add more topics here as further parts of the format
are opened up**" [S1] — i.e. the open set is deliberately small and currently
contains no container, filestore, or data-service layout. This matches the
§5.5.3 local finding ("the open NDS.Live specs cover tiling/math only").

### 1.2 NDS.Live deliberately does not specify a storage format

NDS Association blog, *NDS.Live: How we enable sharing data* (2020-04-21),
verbatim: **"NDS.Live does not specify a physical storage format for the map
data, such as a file format. It is left to each node in the NDS.Live ecosystem
to persist data in a way that best suits its requirements"** — interfaces are
defined in zserio; persistence is per-node [S4].

So even a complete NDS.Live spec read would not name our container: the
container is an ecosystem/persistence choice, not a spec artifact.

### 1.3 The NDS.Live "FileStore" (member-level, SQLite-based)

The closest public "container" concept in the NDS.Live world:

- TomTom NDS.Live glossary: **"File store — A full NDS.Live map delivered as
  one large file… It stores each tile with its ID and its header"**; the
  *Ways to get map data* page adds: "A file store is a database file that
  holds the tiles of an NDS.Live map, together with the metadata a Smart Layer
  Tile Service would provide… Each file store has a smart layer tile table"
  (columns: Tile, header) [S5][S6].
- NDS Association, *NDS.Live Python SDK* (2026-01-30): the SDK supports
  "SmartLayer tile generation and **Registry filestore creation**", serves
  from "local directories, **SQLite filestores**", and `nds-mapviewer`
  (PyPI) views "NDS.Live, GeoJSON, and NDS.Classic (**member edition**)" —
  a `.ndslive` filestore is the NDS.Live bulk format [S7][S8].
- NDS Association, *NDS.Live and NDS.Classic: What's the deal?*
  (2022-09-21): **NDS.Classic was designed for embedded use — data stored on
  a data carrier (DVD, USB, HDD, SD card) — "the obvious choice was to define
  a storage format as a database. NDS.Classic can be used as an embedded
  database that can be incrementally updated"**; deployed in millions of cars
  of 30+ brands [S9].
- NDS Association, *NDS Tools* (2019-10-01): DatabaseInspector inspects
  "NDS.Classic **SQLite** databases… reveals content of optimized binary NDS
  blobs"; the NDS **SQLite reference engine** "uses the open-source version of
  SQLite as base… **Multiple compression and encryption features are added on
  top**" [S10].
- Springer chapter *Digital Maps in Navigation Data Standard Format*
  (§22.6): "The NDS database preferably uses a **custom SQLite engine**… the
  NDS committee has called for and implemented the addition of the
  'multiplexing' function to the SQLite engine" [S11].

**Match against our container:** none of these describe an 8-byte file header
+ 4 KiB blocks + 8-byte trailer. The NDS.Live FileStore is a SQLite database
of tiles; NDS.Classic is a (custom-SQLite) database. Local negative check
(2026-12-10, this task): **no `SQLite format 3\0` magic within the first
4 KiB of any of the 8 decrypted members** in `$SCRATCH/map_dec/` (ROOT,
PRODUCT, SHARED, SHAREDM, NUANCEM `.NDS`, POI_AGGREGATE_LUX `.db`,
PICTURE.BMP, sha256sums) — so the wrapper body is not a plain SQLite file at
offset 64; if NDS.Classic SQLite multiplexing/compression is involved it sits
deeper, or the body is not SQLite at all. (D1 will say what it is.)

**Q1 answer:** the open NDS specs do not describe the container; the public
NDS-world containers (NDS.Live FileStore, NDS.Classic database) are
SQLite-shaped and member-spec'd; nothing public matches 8 B header + 4 KiB
blocks + trailer.

## 2. Q2 — HERE NDS / NDK / FileStore: the Volvo/HERE delivery wrapper

### 2.1 Product-level provenance (all primary)

- HERE blog, *HERE takes to the sky with over-the-air map updates for Volvo
  cars* (2017-07-07, fetched live 2026-12-10): "The maps provided by HERE are
  compiled in **Navigation Data Standard (NDS), a format which supports
  incremental updates**… delivered globally via the Volvo cloud to connected
  models fitted with the Sensus Navigation system, including the Volvo XC90,
  S90, V90, V90 Cross Country and the new XC60", 130+ countries [S12]. Plus
  the matching press release (here.com/about/press-releases/2017-07-07) [S13].
- NDS Association, *Always Up to Date – Over the Air!* (2019-07-08): "NDS
  association member **HERE provides monthly map updates in the NDS format to
  their customers like Volvo**. With NDS supporting incremental map updates…"
  [S14].
- NDS Association, *HERE Technologies, a pioneer of NDS development*
  (2021-01-28): HERE "has been supplying a comprehensive navigation map
  dataset in NDS with global coverage (including Korea and China) **since
  2015**" to Volvo; HERE "took a driving influence in defining the map format
  specification **versions 1 and 2 of what is now called NDS.Classic**" [S15].
  → The SPA generation is **NDS.Classic-era**, not NDS.Live.
- NDS Public Conference Sept 2020, HERE slides *HERE Navigation Map in NDS*
  (nds-association.org/wp-content/uploads/2020-10-20200924-NDSConf-05b_NDS.Classic_HERE.pdf):
  "**Update Region packages and incremental patches** are provided with each
  release" [S16]. → `EU_UR146_BE-LU-NL` = **EU Update Region 146**; the
  per-region increments in the Benelux zip and in the installed-volume
  manifest (`EU_UR142_DE` … `EU_UR264_TR`, `docs/navigation/map-image-fat32.md`
  §A3b) are HERE "Update Region" packages. The installed manifest's per-region
  file set (10 NDS + 6 EXTENSION NDS + NUANCEM + PRODUCT/ROOT + DBINFO.ME +
  PICTURE.BMP) is the HERE product's delivery unit.
- HERE blog, *HERE Navigation Map delivers NDS promise…* (2021-05-11): HERE
  provides "an **NDS Filling Specification** in conjunction with the NDS Format
  Specification" — the producer↔customer contract (cf. the public
  `ndsev/ndslive-fspec-schema` repo, "Normative JSON Schema for the NDS.Live
  filling specification exchange format") [S17][S18]. Filling specs describe
  *content*, not the delivery container.

### 2.2 Public RE of neighbouring HERE-NDS containers (different OEMs)

No public RE of the *Volvo* wrapper was found, but three public projects
document the same species — block containers over HERE NDS map data:

| Project | Data | Container | Relation to ours |
|---|---|---|---|
| `mynetx/mib2-navi-psf` (README + FINDINGS.md, verified in VW/Audi MIB2 head unit) | HERE/NavTeq **NDS 2.5.4** | `.psf` per region: header + plain-text (offset,length) index + **76,003 LZMA-alone blocks** with 13-byte headers; **no encryption, no signature** — modified files accepted in-car | Closest public analogue of a HERE NDS map-file container: block-indexed, tile-bbox headers, NDS tile grid georeferencing. Different OEM, different compression, no wrapper/trailer. |
| `sapphire-bt/lcn2kai-decompress` | Nissan Connect 3 (Bosch) SD card | `CPRNAV_2` signature, **16 KiB blocks**, per-block offset table, mode compressed/stored; decoder found in `DAPIAPP.OUT` (symbols intact) | Block-container + per-block-offset-table pattern — structurally the nearest relative of "N × 4 KiB blocks", one block size away. |
| gisarea thread *what is HERE map encryption system?* (2017) + `richard.burtons.org` lcn-patcher (2021-04-26) | Nissan Connect LCN2 (Bosch) HERE SD card | `CRYPTNAV` tree, `RBCM_SIGNATURE` XML (Bosch signatures, revoked keys, operator public key), per-file hash list (`sdx_meta.dat`), signature verified by `BPCL_EC_DSA_Verify` in `libosal_linux_so.so`; patcher bypasses the check | Corroborates that **HERE delivers encrypted/signed NDS-family map containers** per OEM — i.e. our encryption+wrapper is a family trait, not a one-off. Different product (SD-card LCN2), AES/signature-based, not XOR. |

Citations: mib2-navi-psf README (github.com/mynetx/mib2-navi-psf) [S19];
lcn2kai-decompress README (github.com/sapphire-bt/lcn2kai-decompress) [S20];
gisarea topic 7157 (gisarea.com/forums/topic/7157-…) [S21]; burtons post
(richard.burtons.org/2021-04-26/allowing-map-modifications-on-nissan-connect/)
[S22].

**Q2 answer:** no public spec or RE documents the Volvo/HERE delivery wrapper
with the `fd2b1503cc064d0e` magic. The wrapper is (inferred, labeled) a
**Volvo/HERE delivery-channel container**: a per-file 64-byte header
(magic, type, content-ID, group/reference), 4 KiB block body, end trailer —
wrapping NDS.Classic files for the Sensus Update/Melco MUD install pipeline.
The §5.6 field semantics (SHAREDM `[24:32] == [40:48]`, content-ID vs
reference) fit a delivery-system content-addressing scheme, not an NDS spec
structure; nothing in the NDS ecosystem docs names it.

## 3. Q3 — `bwesterb/volvo-sensus16-maps`

Clone: `$SCRATCH/bw_maps/` (github.com/bwesterb/volvo-sensus16-maps, MIT,
Go; created 2026-10-17, single commit `2c6da99`, **0 issues, 0 PRs**, 0 stars
— GitHub API 2026-12-10 [S23]).

Code audit for container handling (`regions.go`, `stick.go`, `disk.go`,
`download.go`, `main.go`, `status.go`):

- **No `.enc`/NDS/trailer/header handling anywhere.** The tool never opens a
  map file's contents; verification is channel-level: per-chunk CRC32 on
  arrival, per-file MD5 before final rename, read-back from the stick
  (README "Design notes"; `download.go`).
- Stick identity is **filename-regex based**:
  - regional maps: `^([A-Z]+_UR\d+_.+?)_\d+(?:_of_\d+)?\.(?:zip|DBINFO)(\.part)?$`
    (`regions.go:393`) — e.g. `EU_UR142_DE_1560_of_02.zip`;
  - whole-market images: fixed names
    `^(CHECKSUM|DBINFO\.ME|MapImageSPA\.\d+|MelcoMapUpdateMain_SPA\.dat)(\.part)?$`
    (`regions.go:335`);
  - image identity from the `MapVersion=<name>_<release>` line inside
    `DBINFO.ME` (`regions.go:336`); Japan's image has no MapVersion line and
    is recognized by the DBINFO.ME **md5** instead (`regions_test.go:88`).
- `DBINFO.ME` is downloaded first as `DBINFO.ME.part` so a half-done image is
  recognizable but not taken for done (`regions.go:324-332`, `main.go:385`).
- Region lookup: package IDs extracted as UTF-16 24-hex strings from the
  region's Windows downloader EXE, then the manifest whose file list contains
  a `DBINFO` path wins (`regions.go:225-277`) — independent confirmation of
  the §5.4 five-ID bootstrap layout.
- Korea/China: "their maps come from Volvo's own servers in those countries,
  which don't serve elsewhere" (`regions.go:266` error path; README) —
  matches the §5.4 partner-ID structure.
- README "How Volvo's downloader works" section restates the manifest/nodes/
  packages scheme (HTTPS variant of §5.2) and the "no catalogue of packages"
  fact [S24].

**Q3 answer:** bwesterb is an independent reimplementer of the *delivery
channel* only (same scheme as `tools/sensus_dl.py`), not of the container.
It corroborates stick naming/layout (region zips vs market images, the exact
`MapImageSPA`/MUD/CHECKSUM/DBINFO.ME image file set) and adds no container
information. Its `stick_test.go` fixtures encode the same image-file set we
have locally.

## 4. Q4 — magic bytes as hex strings

Searched 2026-12-10 (backends: exa + ddgs-fallback web search; Sourcegraph
stream API; searchcode API; grep.app; GitHub code-search API):

| Query | Result |
|---|---|
| `fd2b1503cc064d0e` | no hits (web search returned unrelated SEO pages; Sourcegraph: none; grep.app: Vercel checkpoint wall; GitHub code search: 401 unauth; searchcode: API dead/404) |
| `f31a61ce70bb3243` | not indexed separately (covered by the combined query below) |
| `4deb2c8fc5c61c4b` / `1688cbb06ea51fe7` / `fda0912469d1e161` | combined OR-query: no hits; Sourcegraph: none |
| `MelcoMapUpdateMain` / `MelcoMUD` | Sourcegraph: none; web search → forum threads only (§5) |
| `MapImageSPA` | Sourcegraph re-query: none (first pass returned two false-positive repos, empty on detail) |

Local negative probe (this task, 2026-12-10): MD5/SHA1/SHA256 of ~40
candidate strings (`ROOT.NDS`, `.NDS`, `.db`, `NDS`, `FileStore`,
`MAP_DATA`, `HDD2`, `MelcoMapUpdateMain_SPA.dat`, …) × byte offsets 0–24 ×
both endiannesses vs all 15 observed 8-byte header values → **no hits**. The
magics are not plain digests of file/type names; origin unknown (could be
hashes of content, of the delivery record, or arbitrary constants — see §8).

**Q4 answer:** the magics are invisible to public code search. No public
artifact contains them.

## 5. Q5 — `MapImageSPA`, `MelcoMapUpdate`, `Melco MUD`

### 5.1 Melco = Mitsubishi Electric (primary)

Microsoft Source press release (2002-04-29): "Mitsubishi Electric Corp.
(**MELCO**), the preferred navigation supplier of Volvo, delivers… navigation
systems based on Microsoft technology" for the 2002 Volvo S60/S80 line [S25].
Corroborating forum claims (labeled): Melco head units + MELBUS bus on P2
Volvo (swedespeed S40 CD-changer thread) [S26]; "DENSO — hard drive for Navi,
MELCO — audio amplifier" on a 2011 Volvo (swedespeed Premium sound thread)
[S27]. The `MelcoMapUpdate*` file family therefore descends from the
**Mitsubishi Electric Sensus navigation platform** — the same platform line
that carried Volvo Sensus nav (and, per the NTG4.5 threads, Mercedes NTG4.5
map sticks) into the SPA era.

### 5.2 The MelcoMapUpdate family on real sticks (forum-corroborated)

Multiple independent forum reports of the pre-SPA / Sensus-Connect stick and
HDD layout (all labeled forum evidence):

- Stick/HDD contents: `ALLDATA.KWI`, `DBINFO.ME`, folders `HDD2` + `HDD3`,
  `MD5_RC-0700-00_update.md5`, `MelcoMapUpdateDele.dat`,
  `MelcoMapUpdateMain_47.dat`, `MelcoMapUpdateSenario_47.sce`,
  `MelcoMapUpdateVersion_47.dat` — mhhauto *Installing Volvo maps on NTG4.5*
  (2019-02-26) [S28]; volvo-forum.nl *Sensus Navigation map update* thread
  (2016-12) [S29]; volvo-forum.nl *Update Sensus 31676528* (2017-11) [S30];
  motor-talk.de Sensus Connect thread (2020-01) [S31].
- `MelcoMapUpdateMain_45.dat` is a text file with `//Identifier` and `//crc`
  lines; the identifier encodes the map edition (e.g. `ES134003_1110621`)
  cross-referenced from DBINFO/ALLDATA — mhhauto *NTG 4.5 Maps update disks
  collection* (2019-03-28) [S32]. Factory maps have no `MelcoMap*` files
  inside the HDD2 partition (same thread) [S32].
- SPA-era image sticks: `MapImageSPA.001…` + `MelcoMapUpdateMain_SPA.dat`
  (184 bytes) at the stick root — Volvo Owners Club *Sensus Map Update
  failure* thread [S33]; Swedish volvoforum thread ("i roten skall det finnas
  filer som DBINFO.ME MAPImageSPA.001 …") [S34]; volvo-forum.nl PSA-flashdrive
  thread (2019-09) [S35].

**Lineage reading (inferred):** our 184-byte `MelcoMUD_Ver.A`
(`//Identifier EU_904`, `//Signature`, `//CRC`, `//Total Size(byte)`,
`//Divide Size(MB)`, `//File Num`, `//Compress` — verbatim in
`docs/navigation/map-image-fat32.md`) is the SPA descendant of the
`MelcoMapUpdateMain_<NN>.dat` descriptor family: same comment-line INI style,
same role (update descriptor naming the map edition + integrity data), grown
from a few lines to a structured MUD ("Map Update Data" — expansion inferred)
header with size/divide/file-num for the split-image install. The installed
Europe image's FAT32 **volume label `HDD2`** is the same `HDD2` name the
Melco platform used for the map HDD partition (S28/S32 above) — the installed
map volume kept the platform's partition naming. No public spec of the MUD
format exists; the only MUD file in the wild is the 184-byte one we hold.

### 5.3 `MapImageSPA`

Forum-only attestation (S33–S35 above) + bwesterb's `imageFile` regex
(§3) + the Europe package's 60 parts. No format spec anywhere — it is the raw
split of the installed IHU map volume (`Compress=0`, per-part CRC32 in
`CHECKSUM`), i.e. a *volume image*, not a container format. Track A
(`docs/navigation/map-image-fat32.md`) covers its geometry.

## 6. Q6 — Volvo SPA map NDS structure, generally

- HERE blog + press release 2017 (§2.1) [S12][S13]: NDS, incremental, OTA.
- NDS Association 2019/2021 posts [S14][S15]: HERE→Volvo NDS since 2015;
  NDS.Classic v1/v2 lineage.
- NDS Conference 2020 HERE slides [S16]: Update Region packages + incremental
  patches; NDS Filling Spec [S17].
- **Volvo TJ 36745.1.1** (local: `$SCRATCH/ntsb_tsbs.pdf`, issued
  2023-10-25, Technical Service, market US/Canada): "Always install a
  base-map on the first installation (complete European, North American, China
  etc). After the base-map is installed, an increment map can be installed…
  If trying to install an increment map on an IHU with no map previously
  installed, installation will not start." CSC codes 7N/EO/IC; vehicle types
  224–536 (SPA chassis, MY2016–2022) [S36]. → base-before-increment rule,
  and the term **IHU** is Volvo-official for the head unit.
- Volvo support pages (volvo.custhelp a_id/9156, a_id/9378; volvocars.com
  support topic): download-tool flow, "map must be downloaded to an empty USB
  … FAT32/exFAT/NTFS", map version naming (`32319167 AA`, `1506`), base-map
  contents list [S37][S38].
- Local cross-reference: the installed-volume manifest
  (`SHA256SUMS.TXT`, 577 records, decoded in `docs/navigation/map-image-fat32.md`
  §A3b) shows the per-region delivery set and the `EU_904`/`WOM_900`/`APP_999`
  product split — the install-side view of the same NDS structure.

**Q6 answer:** product-level structure is well attested (NDS.Classic, HERE,
Update Regions, base+increment, IHU install). Container-level (the wrapper)
remains undocumented everywhere public.

---

## 7. Synthesis — what the 64-byte wrapper most likely is

*Labeled inference* (no public source names it; assembled from §1–§6 +
§5.6 local facts):

1. The delivery members are **NDS.Classic-era HERE map files** (HERE→Volvo
   since 2015 [S15], NDS confirmed [S12]) wrapped per-file in a
   **Volvo/HERE delivery-channel container**: `[8-byte file header][N × 4 KiB
   blocks]`, size ≡ 8 (mod 4096), with a 64-byte decrypted header spanning
   the file header + first 56 bytes of block 0, and an 8-byte plaintext
   trailer `1688cbb06ea51fe7` in the last block.
2. Header fields behave like **delivery-system content management**: shared
   16-byte magic, a type word (`.NDS` vs `.db`), a per-file content ID
   (`[24:32]`), a group/reference field (`[40:48]`; SHAREDM's ID == its group
   value — a manifest-file-references-itself pattern), a universal constant
   `4deb2c8fc5c61c4b` at `[56:64]` (container/schema version marker?), and
   the trailer as end-of-container marker.
3. It is **not** an NDS spec artifact: NDS.Live specifies no storage format
   [S4], NDS.Classic storage is SQLite-shaped [S9][S10][S11], and no SQLite
   magic appears in the first 4 KiB of any decrypted body (local check §1.3).
   The NDS content itself starts deeper inside the blocks (D1's job).
4. The encryption (repeating 8-byte XOR, per-family) is **licensing/protection
   for the HERE content in the delivery channel** — the family trait is
   attested (Bosch/Nissan `CRYPTNAV` encryption of HERE maps [S21][S22]), the
   mechanism (XOR) is Volvo/Reloaded-pipeline-specific and undocumented.
5. The **Melco MUD** file + `DBINFO` + zip (or `MapImageSPA` parts) is the
   install descriptor layer on top (stick contract, F1), with the MUD format
   descending from the Mitsubishi Electric `MelcoMapUpdateMain_*` family (§5).

Local geometry notes for D1 (observed 2026-12-10, `$SCRATCH/map_dec/`):

- Installed sizes are **exact multiples of 4096** (ROOT 81,920 = 20×4096;
  SHARED 344,064; SHAREDM 65,536; PRODUCT 376,832; NUANCEM 49,152), delivery
  = installed + 8 → the installer strips exactly 8 bytes (trailer, or header —
  A6/D2 decides which end).
- `POI_AGGREGATE_LUX.db` (292,872 B) ≡ 2056 (mod 4096): the `.db` family
  carries a 2048-byte larger header region (2056 = 8 + 2048) — the `.db`
  geometry differs from `.NDS` beyond the type field.
- Bytes `0x50–0x77` after the 64-byte header are high-entropy in every member;
  `0x60` holds the same value `4e827343f23a2a10` in both
  `POI_AGGREGATE_LUX.db` and `NUANCEM.NDS` (adjacent qwords differ) — a
  fixed field or coincidence; D1 should test across all members.
- `.db` repeats the universal `4deb2c8fc5c61c4b` at `0x40` as well as `0x38`.
- The 16-byte magic pair is **not** an MD5/SHA1/SHA256 of candidate names
  (§4 local probe).

## 8. What stays open until IHU binaries are in hand

Open questions (all need IHU-side code or artifacts):

1. **Header field semantics** — what are `[24:32]` (content ID?) and
   `[40:48]` (group/reference?) referencing; is there a block map / file index
   after the header; why do `.db` files carry +2048 bytes of header region and
   a repeated universal field.
2. **Trailer semantics** — `1688cbb06ea51fe7`: end marker, checksum of
   something, or container-version tail; and which 8 bytes the installer
   strips (header end vs trailer end) to get the installed files.
3. **Wrapper vs installed body** — does the installed volume keep the 64-byte
   wrapper (A6/D2: installed files are 4096-multiples, so most likely *no
   wrapper*, but the first bytes decide).
4. **The XOR implementation** — where the `921bb96a64e019af`-family keys live
   (per-family constants in the updater? derived from DBINFO/MAP-PN?); why
   DBINFO.ME/PICTURE.BMP use longer/other keystreams.
5. **The NDS reader** — what the body inside is (NDS.Classic SQLite-multiplexed
   DB? compressed NDS blobs? raw NDS tiles?) and which IHU library parses it.
6. **Magic origin** — `fd2b1503cc064d0e`/`f31a61ce70bb3243`: constant, content
   hash, or delivery-record hash (no public trace, §4).
7. **MUD format spec** — the full `MelcoMUD_Ver.A` field semantics (what
   `//CRC ad5e9d6b` covers — Track A A1 found it is not CRC32 of the parts,
   CHECKSUM file, MUD file, or DBINFO.ME in any byte order).

**Expected RE entry points** (when OpenIHU HDD image / car dump lands):

- **Targets:** `MapUpdate.exe` and `OTAManager.exe` (process names per
  docs/apps/sensus-app-sdk.md §1.1) in the OpenIHU HDD image; the map-volume writer may also live
  in a nav-stack DLL. Tools: REA 7.0 / Hopper `--armv7` (docs/apps/sensus-app-sdk.md §7).
- **Strings to grep:** `DBINFO`, `MapImageSPA`, `MelcoMapUpdateMain`,
  `MelcoMUD`, `SHA256SUMS`, `CHECKSUM`, `.NDS`, `.db`, `NUANCE`, `PICTURE.BMP`,
  `EU_904`, `MAP_DATA`, `HDD2`; the magic as raw bytes `fd 2b 15 03 cc 06 4d
  0e` and as hex text `fd2b1503cc064d0e`; the XOR key bytes `92 1b b9 6a 64
  e0 19 af`; the trailer `16 88 cb b0 6e a5 1f e7`.
- **Function shapes to look for:**
  - a header validator comparing 16 bytes against the two magics (immediate
    operands or `.rdata` constants);
  - an 8-byte-key XOR loop (period-8 keystream generation, likely the same
    code for all families with a key-table lookup by extension);
  - a 4096-byte block copy/verify loop (block count = (size−8)/4096);
  - a trailer check at size−8;
  - the stick scanner: FAT32/exFAT/NTFS mount + the three product detections
    (DBINFO+zip / MUD+MapImageSPA / VBF) — F1/F2.1;
  - an NDS/database open routine on the wrapper-stripped body (SQLite-header
    check or NDS-runtime open) — identifies the inner format (Q5 above);
  - the `SHA256SUMS.TXT` writer (post-install integrity manifest, 10-field
    `;` records per docs/navigation/map-image-fat32.md §A3b) — cross-checks the installed
    file set.
- **Verification target:** reproduce the delivery→installed transform
  (decrypt → strip 8 B → write) byte-exactly against the Europe image's
  installed bytes once A5 lands.

## 9. Sources

Primary (specs, repos, owner blogs/press):

- [S1] Open Specifications | NDS.Live — https://www.nds.live/specs (saved:
  `$SCRATCH/voice_control/nds_specs.html`; fetched live 2026-12-10,
  `cmp`-identical; saved copy `$SCRATCH/d3_res/nds_specs_live.html`).
- [S2] Same page, local clone comparison — `cmp` output, 2026-12-10.
- [S3] NDS Coordinates & Packed Tile IDs — https://www.nds.live/specs/tiling-and-coordinates
  (saved `$SCRATCH/d3_res/nds_tiling.html`); reference code
  https://github.com/ndsev/ndslive-math.
- [S4] NDS Association, *NDS.Live: How we enable sharing data*, 2020-04-21 —
  https://www.nds-association.org/sharing-data/ (saved
  `$SCRATCH/d3_res/nds_sharing.html`).
- [S5] TomTom NDS.Live docs, *Glossary* —
  https://docs.tomtom.com/nds-live/documentation/concepts/glossary (saved
  `$SCRATCH/d3_res/tomtom_glossary.html`).
- [S6] TomTom NDS.Live docs, *Ways to get map data* —
  https://docs.tomtom.com/nds-live/documentation/architecture/ways-to-get-map-data/
  (saved `$SCRATCH/d3_res/tomtom_ways.html`).
- [S7] NDS Association, *NDS.Live Python SDK*, 2026-01-30 —
  https://www.nds-association.org/nds-live-python-sdk/ (saved
  `$SCRATCH/d3_res/nds_py_sdk.html`).
- [S8] `nds-mapviewer` PyPI — https://pypi.org/project/nds-mapviewer/
  (NDS.Live + NDS.Classic member edition; `.ndslive` filestore).
- [S9] NDS Association, *NDS.Live and NDS.Classic: What's the deal?*,
  2022-09-21 — https://www.nds-association.org/nds-classic-nds-live-maps/.
- [S10] NDS Association, *NDS Tools*, 2019-10-01 —
  https://www.nds-association.org/nds-tools/; and *DatabaseInspector*,
  2022-09-15 — https://www.nds-association.org/nds-classic-databaseinspector/.
- [S11] Springer, *Digital Maps in Navigation Data Standard Format*,
  §22.6 — https://link.springer.com/chapter/10.1007/978-3-658-45276-6_22.
- [S12] HERE blog, *HERE takes to the sky with over-the-air map updates for
  Volvo cars*, 2017-07-07 —
  https://www.here.com/learn/blog/takes-sky-air-map-updates-volvo-cars
  (saved `$SCRATCH/d3_res/here_blog.html`).
- [S13] HERE press release, 2017-07-07 —
  https://www.here.com/about/press-releases/2017-07-07.
- [S14] NDS Association, *Always Up to Date – Over the Air!*, 2019-07-08 —
  https://www.nds-association.org/incremental-nds-updates/ (saved
  `$SCRATCH/d3_res/nds_incremental.html`).
- [S15] NDS Association, *HERE Technologies, a pioneer of NDS development*,
  2021-01-28 — https://www.nds-association.org/here-technologies/.
- [S16] NDS Public Conference 2020, HERE slides *HERE Navigation Map in NDS*
  — https://www.nds-association.org/wp-content/uploads/2020-10-20200924-NDSConf-05b_NDS.Classic_HERE.pdf.
- [S17] NDS Association, *HERE Navigation Map delivers NDS promise…*,
  2021-05-11 — https://www.nds-association.org/here-navigation-map/.
- [S18] `ndsev/ndslive-fspec-schema` —
  https://github.com/ndsev/ndslive-fspec-schema (README: filling-spec
  exchange format, v0.4).
- [S19] `mynetx/mib2-navi-psf` — https://github.com/mynetx/mib2-navi-psf
  (README + FINDINGS.md; HERE/NavTeq NDS 2.5.4 `.psf`, LZMA blocks,
  in-car verification).
- [S20] `sapphire-bt/lcn2kai-decompress` —
  https://github.com/sapphire-bt/lcn2kai-decompress (README: `CPRNAV_2`,
  16 KiB blocks, `DAPIAPP.OUT` decoder).
- [S23] `bwesterb/volvo-sensus16-maps` —
  https://github.com/bwesterb/volvo-sensus16-maps (clone
  `$SCRATCH/bw_maps/`; GitHub API: created 2026-10-17, 0 issues/PRs).
- [S24] Same, README "How Volvo's downloader works" + design notes.
- [S25] Microsoft Source, *Microsoft's Leading Automotive Technology Fuels
  New Volvo In-Car Computing Devices*, 2002-04-29 —
  https://news.microsoft.com/source/2002-04-29/…/ (MELCO = Mitsubishi
  Electric, Volvo nav supplier).
- [S36] Volvo TJ 36745.1.1 *Sensus Navigation Map installation via USB*,
  2023-10-25 — local `$SCRATCH/ntsb_tsbs.pdf` (read 2026-12-10).

Forum / secondary (corroborating claims, labeled as such):

- [S21] GISarea topic 7157, *what is HERE map encryption system?*, 2017-08-19
  — https://www.gisarea.com/forums/topic/7157-… (Nissan LCN2 HERE SD-card
  `CRYPTNAV`/Bosch `RBCM_SIGNATURE` XML).
- [S22] richard.burtons.org, *Allowing map modifications on Nissan Connect*,
  2021-04-26 — https://richard.burtons.org/2021-04-26/… (`BPCL_EC_DSA_Verify`,
  `libosal_linux_so.so`, lcn-patcher).
- [S26] SwedeSpeed, *S40 CD changer* (MELBUS/Melco head units) —
  https://www.swedespeed.com/threads/s40-cd-changer.2838/.
- [S27] SwedeSpeed, *Premium sound system* (Melco/Denso parts list) —
  https://www.swedespeed.com/threads/premium-sound-system.153628/.
- [S28] MHH AUTO, *Installing Volvo maps on NTG4.5*, 2019-02-26 —
  https://mhhauto.com/Thread-Installing-Volvo-maps-on-NTG4-5 (stick/HDD file
  list incl. HDD2/HDD3 + MelcoMapUpdate* set).
- [S29] Volvo-Forum.nl, *Sensus Navigation map update*, 2016-12 —
  https://www.volvo-forum.nl/viewtopic.php?t=67618 (HDD2/HDD3 + 6 loose
  files incl. 4× MelcoMapUpdate).
- [S30] Volvo-Forum.nl, *Update Sensus 31676528*, 2017-11 —
  https://www.volvo-forum.nl/viewtopic.php?t=76439 (same set; FAT32 +
  stick-copy rules).
- [S31] Motor-Talk.de, *Sensus Connect neues Kartenupdate 31676580*,
  2019-11 —
  https://www.motor-talk.de/forum/info-sensus-connect-neues-kartenupdate-31676580-nov2019-verfuegbar-t6742511.html
  (HDD2/HDD3 + ALLDATA/DBINFO/4× MelcoMap on stick).
- [S32] MHH AUTO, *NTG 4.5 Maps update disks collection*, 2019-02-26/03-28 —
  https://mhhauto.com/Thread-NTG-4-5-Maps-update-disks-collection
  (`MelcoMapUpdateMain_45.dat` `//Identifier`/`//crc` lines; factory maps
  lack MelcoMap* in HDD2).
- [S33] Volvo Owners Club, *Sensus Map Update failure* —
  volvoownersclub forum (MapImageSPA.051 + MelcoMapUpdateMain_SPA.dat 184 B
  stick layout; found via web-search snippet).
- [S34] Sveriges Volvoforum, *Lyckas inte uppdatera karta med USB* —
  (DBINFO.ME + MapImageSPA.NNN at stick root; search snippet).
- [S35] Volvo Forums (SE), *PSA flashdrive*, 2019-09-13 —
  (mapImageSPA.001 files + melcomapupdateMain-SPA.dat on stick; snippet).
- [S37] Volvo custhelp a_id/9156, *Download the Latest Maps* —
  https://volvo.custhelp.com/app/answers/detail/a_id/9156/ (MCA flow).
- [S38] Volvo custhelp a_id/9378, *Download the Latest Maps* —
  https://volvo.custhelp.com/app/answers/detail/a_id/9378/ (SPA flow,
  sensusupdate.volvocars.com links, base-map contents).

Local sources:

- `docs/updates/sensus-update-tool-analysis.md` §5.5.3, §5.6 (crypto + container geometry; header table).
- `docs/navigation/map-image-fat32.md` (Track A: MUD verbatim, volume geometry,
  SHA256SUMS.TXT format, A6 size deltas).
- `$SCRATCH/map_dec/` (8 decrypted members; header hexdumps re-checked
  2026-12-10 for this doc).
- `$SCRATCH/bw_maps/` (clone; code audit §3).
- `.hermes/plans/2026-12-10_140500-sensus-map-crypto-and-ihu-track.md`
  (Track D scope).

### Search-index negatives (method note)

Web search backends: exa + ddgs fallback (the configured `ddgs` backend
errored intermittently; exa served results). Sourcegraph stream API
(`sourcegraph.com/.api/search/stream?q=context:global+<q>`): no hits for the
five magics, `MelcoMUD`, `MelcoMapUpdateMain`, `MapImageSPA` (re-query).
searchcode.com API: 404 (service appears dead). grep.app API: Vercel
security-checkpoint wall. GitHub code-search API: 401 without auth. The
`scottzhang1111/QGIS-Plugin-for-NDS-Live-Map-Evaluation` repo (seen in an exa
crawl with a `zs/smart/filestore.zs` NDS.Live zserio filestore schema) is now
404 (repo deleted/renamed; no wayback snapshot; owner's remaining repos
checked 2026-12-10) — recorded as a lead that evaporated; NDS.Live
filestore = zserio-in-SQLite per [S5]–[S7] regardless.