# research-app-install-server.md — Can the Gracenote update channel change or ADD the server the IHU installs apps from?

**Question:** On SPA Sensus, in-car apps install via the Download Center / OTA (Remote Update Service).
The community reportedly injects a package installer through the Gracenote update product. Can that
Gracenote update channel be used to install extra software that **CHANGES or ADDS THE SERVER** the IHU
installs apps from — so the IHU could fetch our own apps from **our own server**? What is the
app-install server/endpoint today, is it configurable, and what precedents exist?

**Scope / target:** Volvo SPA car, WinCE 7 / Qt 5.1.1 Sensus IHU (SPA, type 225).
Owner wants a route to serve third-party apps from a self-hosted server. Baseline cited, not
re-derived: `docs/updates/sensus-update-tool-analysis.md`,
`docs/updates/research-custom-app-vbf-file-export.md` (Addenda A3/A4/C),
`docs/apps/sensus-app-sdk.md`, `docs/updates/capture-analysis.md`,
`docs/updates/ihu-connected-services-dns.md`.

**Date:** 2026-12-19. Grades: **PROVEN** (fetched/measured/in-repo evidence), **INFERRED** (reasoned
from evidence), **CLAIM** (secondhand/owner-relayed, not independently sourced), **OPEN** (needed,
unresolved), **NEGATIVE** (searched, absent).

**Provenance:** this pass re-downloaded the full Gracenote VBF (`31667039AA.vbf`, 2,804,498,761 B,
md5 `F981540EDA60E9338B65A2B2F1CF3610` — byte-identical to the December baseline; manifest still live,
same versionId/size, product unchanged since 2017-05) and measured its slack to answer the
"injected-blob landing" sub-question. New primary sources fetched and saved under
`artifacts/research/app-install-server/`: volvocars.com UK Gracenote + Voice-Control support pages,
TJ 30991 (XC90 Courtesy Upgrade / Remote Update Service), TJ 36626.1.0 (Connectivity Certificates),
the live manifest + node list, the OpenIHU home page, and the polestar-forum Volvo-API thread (which
pins the c3/MQTT backend to Ericsson CVC). All sources are listed in §8.

## TL;DR — verdict table

| Sub-question | Verdict | Grade |
|---|---|---|
| (a) What server/endpoint lists + fetches in-car apps on SPA | Catalog is **server-driven from Volvo's cloud**; documented app channel = Sensus-cloud → VCM → IHU (Remote Update Service), NOT a direct IHU HTTP fetch; the IHU *does* carry its own network stack that resolves the `c3.volvocars.com` chain (`cepdld` = download endpoint) | catalog server-driven **PROVEN**; cloud-mediated model **PROVEN** (P3-era TJ 30592; INFERRED-for-SPA — SPA side evidenced by TJ 31543.9.4 + MY20 manual); exact catalog host/format **OPEN** |
| (b) Is the app-install server configurable | Hostnames are **DNS-resolved** (not hardcoded IPs) → repointable at the network layer; the catalog *content* is server-decided; config locus (EXE string / registry / config file) unidentified | DNS-repointable **INFERRED**; config locus **OPEN** |
| (b') Could the Gracenote VBF carry an injected entry | The Gracenote target region is **dense** — zero inter-blob slack, all SQLite DBs page-aligned with no freelist pages → no spare offsets inside the declared region; an injected installer must extend/restructure the file or let the installer write elsewhere | zero slack **PROVEN**; landing constraint **INFERRED** |
| (c) Precedents of changing/ADDING the app server | **None found.** Precedents are: installer-via-Gracenote-channel (Addendum C, CLAIM), deep-flash SBL/VBF + drive image (OpenIHU, PROVEN page), partner/self-install (commercial product, PROVEN page) | no server-change precedent **NEGATIVE**; commercial-product OTA implies Volvo-cloud update server **INFERRED** |
| (d) Trust — could the IHU accept our self-hosted server | Modern TLS stack has **pinned trust** (`TLSV1_ALERT_UNKNOWN_CA` ×6 vs our self-signed MITM); app/OTA delivery rides the modern `c3`/`cepdld` chain; a self-hosted server needs a cert the pinned store accepts | pinned trust **PROVEN**; acceptance of our server **OPEN** |
| (e) Package acceptance from a non-Volvo server | No per-app signature check observed; SDK example EXEs ran **unsigned** on real hardware (PackageID 0x7B, AppStatus=Debug) | unsigned ran **PROVEN** (lab); production shell verification **OPEN** |
| (f) Feasibility — Gracenote carries installer → IHU fetches our apps | **Plausible but unproven.** The channel can carry an installer (container decoded, forgeable); the network layer is DNS-repointable; the blockers are (1) where the app-server config lives, (2) whether pinned trust accepts a non-Volvo cert | overall **INFERRED-leaning**, two OPEN gates |

**Bottom line:** nothing here proves the Gracenote channel can *repoint* the app-install server, and no
public precedent shows anyone changing or adding that server. What IS established: the Gracenote VBF is
a decoded, forgeable container (an installer can mechanically ride it), the IHU's app catalog is
Volvo-server-driven, the app hostnames are DNS-resolved (so repointing is possible at the network
layer), and unsigned third-party EXEs have run on the unit. The two decisive unknowns are **(1)** where
the app-install server hostname/config actually lives, and **(2)** whether the pinned TLS trust will
accept a certificate for our own server. Both need a car session or an OpenIHU/Power6 contact. The
Gracenote route is the best *carrier* for an installer, but the "change the server" step is the
unproven link.

## 0. Baseline (cited, not re-derived)

- **Delivery chain** (`sensus-update-tool-analysis.md` §5): bootstrap EXE
  (`GET https://sensusupdate.volvocars.com/windows/spa/{slug}`) → manifest XML
  (`cache.manifests.reloadedtech.com`) → reloadedtech node list → package files, plain HTTP, no auth.
  VBF structure (§5.5): blob chain `[loc u32 BE][size u32 BE][data][crc16 u16]`; plaintext header
  (`sw_part_number`, `sw_version`, `data_format_identifier=0x10`, `ecu_address=0x1201`,
  `file_checksum`=CRC-32 over blob region); 0x10 payload = Okumura LZSS (cracked 2026-12-13).
- **Gracenote product** = `31667039AA.vbf`, 2.61 GiB, payload = 5 chained SQLite DBs across ~3.3 GB of
  `loc` offsets (§5.5.4/§5.5.5).
- **Install-path crux** (`research-custom-app-vbf-file-export.md` Addendum A3/A4): Volvo-supported SPA
  app install is OTA/Download-Center only; USB = system/voice/map only; VBF = image/offset writes at
  `loc` offsets, **no file table/paths** → custom VBF carrying app files = INFERRED-leaning-NEGATIVE.
- **Addendum C** (secondhand, owner-relayed, graded): community injects a package installer through the
  Gracenote update; the installer installs "as a media app" (third parties get no WiFi certification);
  main partition untouched (apps live as `0x000000XX` slots under `\HDD3\Qt`); future OTA for the
  commercial product directly via in-car WiFi; per-IHU-model installer headers.
- **App packaging** (`sensus-app-sdk.md`): apps under `\HDD3\Qt\0x000000XX` (`app/` + `data/` +
  `ManifestFile.ini`); `QtArbiter.exe` discovers/launches; `OTAManager.exe` = the OTA path; no evidence
  of per-app signature checks; SDK example EXEs ran unsigned (PackageID 0x7B, AppStatus=Debug).
- **Network** (`capture-analysis.md` + `ihu-connected-services-dns.md`): resolver walks
  `cnep.volvocars.com → cnep.prod.c3.volvocars.com → AWS ELB eu-west-1`; TWO TLS stacks (legacy 97 B
  no-SNI, modern 517 B SNI `1.cep`/`cepdld`); modern stack has PINNED TRUST
  (`TLSV1_ALERT_UNKNOWN_CA` ×6 vs self-signed MITM); MQTT `:8883` fires only after a `:443` handshake.

## 1. (a) What server/endpoint lists and fetches in-car apps on SPA?

**The Download Center is the in-car app UI — PROVEN.** The MY20 V60 owner's manual routes app install,
update and uninstall through the Download Center app (launched from the App view), and states
*"To download apps the vehicle must be connected to the internet"* (saved
`artifacts/research/no-mechanical-export/volvo/V60_manual_MY20.txt`). TJ 31543.9.4 (P5/P6 software download guide,
saved `TJ31543.9.4_MC-10249344-9999.txt`) and TJ 30991 (XC90 Courtesy Upgrade C-10006, saved
`TJ30991_MC-10205669-9999.txt`: *"Additional Apps available via Remote Update Service"*, *"Download
and/or Update Apps using the Remote Update Service"*, *"Download time is approximately 11 minutes"*)
confirm apps ride the Remote Update Service / Download Center, not a stick.

**The catalog is server-driven from Volvo's cloud — PROVEN.** Power6 (tid519, saved
`spaycetech_tid519_ihu.html`): *"The update notification comes from the VOLVO servers, it does not
check the actual installed version in the IHU, it checks the last record in their database"* and
*"Available applications for download also comes from the VOLVO."* The IHU keeps a record of installed
apps internally and Volvo ties the IHU, the VIN and the installed app versions together. So the
Download Center list is not local — it is whatever Volvo's server says.

**Documented app channel = Sensus cloud → VCM → IHU, NOT a direct IHU HTTP fetch — PROVEN (2016
vintage, type 256); INFERRED-for-SPA by analogy.**
TJ 30592 (saved `tj30592_incar_apps_remote_update.txt`, type 256, MY2016) describes app delivery through
the Sensus cloud with VCM involvement; its remedies are IHU Reload SP 31444445 / VCM Reload SP 31427694,
and *"the Sensus cloud will not allow the vehicle to connect"* on a wrong date/time, with a ~90 s
cloud-connect window after wake. **Platform caveat (tjs/README type table):** type 256 groups with the
P3 "Sensus Connect" era; SPA = types 224/225/227 — so the VCM-mediated model is PROVEN for its own
vintage and INFERRED-for-SPA. The SPA side stands on independent evidence: TJ 31543.9.4 (P5(SPA)/P6(CMA)
guide, saved this pass — flowchart ends "Install and/or Update Apps in the Download Center") + the MY20
V60 owner's manual (Download Center app; "To download apps the vehicle must be connected to the
internet"). Net: the documented SPA app-install path is **Download-Center/cloud-mediated OTA**, not the
IHU pulling from a URL.

**But the IHU does carry its own network stack that reaches the cloud directly — PROVEN (captures).**
The capture evidence shows the unit resolving the `c3` chain itself: `cnep.volvocars.com →
cnep.prod.c3.volvocars.com → AWS ELB eu-west-1`, with `cepdld` appearing as a distinct download
endpoint name and `cepmobsig.eu.c3.volvocars.com:8883` (MQTT) gated behind a `:443` handshake. The
polestar-forum Volvo-API thread (saved `polestar_forum_volvo_api_thread.md`) pins the MQTT/TLS backend
to **Ericsson Connected Vehicle Cloud**: *"the hostname on the TLS certificate on the server is
`cepmobsig.eu.ericssoncvc.com`"* and *"Actuals are received via mqtt `mqtts://cepmobsig.eu.c3.volvocars.com`,
port 8883"*. So the c3/cep* chain is Volvo's connected-car (Ericsson CVC) backend.

**Distinguishing the two models — INFERRED.** For apps specifically, the *documented* channel is the
cloud-mediated Remote Update Service (Sensus cloud → VCM → IHU). The IHU's own direct network stack
exists and resolves the c3 chain, so a direct-fetch path is available at the network layer, but the
app-install *payload* path that is documented is cloud-mediated. The exact host that serves the app
catalog and the catalog format were **not captured** (no payload observed; the DNS gate + TLS trust
blocked deeper observation). **OPEN.**

**Host / protocol / catalog format summary:**
- Host: Volvo connected-car cloud — `*.c3.volvocars.com` / `cep*` names, AWS ELB eu-west-1, backend
  Ericsson CVC (`ericssoncvc.com`). **PROVEN** (captures + polestar thread).
- Protocol: HTTPS `:443` + MQTT `:8883`. **PROVEN** (captures).
- Catalog format: **OPEN** — not captured; the Download Center is an in-car UI.

## 2. (b) Is the app-install server configurable?

**DNS-resolved hostnames → repointable at the network layer — INFERRED.** The c3/cep* names are resolved
by DNS (the unit walks CNAME chains and caches the DHCP nameserver), not hardcoded IPs. So the server
*address* could in principle be repointed via DNS. However, the catalog *content* is server-decided
(§1), so repointing DNS alone changes *where* the catalog comes from, not *what* is in it — unless we
serve a compatible catalog. **INFERRED.**

**Config locus — OPEN.** Whether the app-install server hostname lives in a hardcoded EXE string, a
registry key, or a config file is unidentified. The VBF header carries `sw_part_number` /
`ecu_address` but **no server URL**. No RE of the app-fetch path has located the config. **OPEN.**

**Could the Gracenote VBF / an injected installer change or add an entry?**

*The Gracenote target region is dense — zero slack — PROVEN (this pass).* Re-downloading and measuring
the VBF (`lab/artifacts/gracenote/`) shows the payload tiles its target with **no inter-blob gaps**:

| blob | file_off | loc | compressed | decompressed | crc16 | content |
|---|---|---|---|---|---|---|
| 0 | 0x246 | 0x0 | 606 | 1,123 | ae85 | VBF header text copy |
| 1 | 0x4AE | 0x0 | 72 | 72 | de44 | `VERSION_INFO` (`DataName=CDDB`, `Version=SPA/17/13/300`) |
| 2 | 0x500 | 0x48 | 328,985,830 | 513,173,504 | 4135 | SQLite (album/contrib/audio/mood) |
| 3 | 0x139BF1F0 | 0x1E966848 | 71,429,541 | 177,959,936 | 1bad | SQLite (gnsdk lists) |
| 4 | 0x17DDDF9F | 0x2931DC48 | 73,683,863 | 122,021,888 | 1ad8 | SQLite (track/album tables) |
| 5 | 0x1C423340 | 0x3077C448 | 21,214,563 | 29,735,936 | 9f9e | SQLite (toc_table) |
| 6 | 0x1D85E8AD | 0x323D8048 | 2,309,183,634 | 2,135,382,016 | 023c | SQLite (images_300x300) |

Each blob's decompressed length equals the next blob's `loc` delta exactly → the payload tiles
`[0x48, 2,978,273,352)` with **zero inter-blob slack**; the only head slack is `[0,72)` = 72 B. Every
SQLite DB is page-aligned (`page_size=1024`, `npages = file_size/page_size`) with `freelist_trunk=0`
and `freelist_pages=0` → **maximally dense, no internal free pages**. **PROVEN.**

**Consequence — INFERRED.** There is **no spare/slack offset region inside the declared Gracenote
payload** to drop an extra config entry. An injected blob cannot fit without overwriting existing
content, so an injected installer must either (a) extend/restructure the file into a region whose
semantics we have not identified, or (b) ride the Gracenote channel only as a *carrier* and let the
installer do the file-level work elsewhere (e.g. a `\HDD3\Qt` slot + registry/config). This matches
Addendum C's refinement: carry the *installer* in the Gracenote product and let the installer do the
file-level work — sidestepping the VBF no-paths objection (A4). **INFERRED.**

**Where could an injected blob land — OPEN.** The VBF has no file table; it writes at `loc` offsets into
the target image region. Given the dense tiling, the candidate landings are: (i) a tail region beyond
the declared 2.98 GB **if the IHU-side target region is larger** (target size not identified in the VBF
— OPEN); (ii) overwriting the tail of blob6 (the images DB); (iii) replacing the blob0/blob1 metadata;
or (iv) inside a DB (which would require repacking, since there is no freelist). Which of these the
IHU-side consumer actually interprets is **unproven** (consumer artifact-blocked). **OPEN.**

## 3. (c) Precedents

**No public precedent of changing or ADDING the app-install server — NEGATIVE.** Searches across the
local corpora and the public surface (volvocars.com, swedespeed, digital-kaos, OpenIHU, spaycetech,
volvoforums, motor-talk, the commercial product site) found **no** instance of anyone repointing or
adding the server the IHU installs apps from. The precedents that exist are carriers, not server changes:

- **Installer-via-Gracenote-channel — CLAIM (Addendum C, owner-relayed, secondhand).** The community
  reportedly injects a package installer through the Gracenote update, which installs "as a media app"
  (third parties get no WiFi certification; Spotify `0x30` is a certified stock app). Main partition
  untouched; apps live as `0x000000XX` slots under `\HDD3\Qt`. Per-IHU-model installer headers map onto
  the VBF per-product header fields. The source is unnamed (likely OpenIHU or a commercial install
  partner); the procedure is not documented publicly. **CLAIM** (procedure); **INFERRED** (plausible —
  consistent with the decoded container).
- **OpenIHU deep-flash — PROVEN (page), mechanism OPEN.** The OpenIHU kit (openihu.com, saved
  `openihu_home_2026-12-19.html`) ships "SBL, so we could load software and make changes", "Complete VBF
  reload files for the IHU and OS", "An image of the internal drive: mapping, applications and more",
  "The executables, including Android Auto and CarPlay", and "Documentation, including how to activate
  engineering mode". This is a **deep-flash** route (SBL/VBF reload + drive image), not a server
  repoint. The Discord gate keeps the procedure unrecovered. **OPEN** (content).
- **Commercial product (ihudeployment.com) — PROVEN (page), OTA implication INFERRED.** The site states
  "Installed by installation partners" and "Self-install: Planned" on the roadmap, and
  *"Updates can be delivered over the air, depending on your location, service availability and
  internet connection services."* The "depending on your location / service availability" wording ties
  the OTA to **Volvo's cloud infrastructure** (which varies by location/service), **not** a custom
  self-hosted server. So the commercial product's update server appears to be Volvo's, not ours.
  **INFERRED** (from the wording).
- **OrBit / Power6 — PROVEN (quotes), mechanism OPEN.** Power6 (tid96, saved
  `spaycetech_tid96_sensus_icup.txt`): *"With OrBit I have the distribution/installation method already
  in place for any hack that can be achieved on the Sensus system."* OrBit v1.2.0 release notes (tid1137):
  *"Software flashes can be loaded from a Package File provided by us."* Power6 tid519: IHU flashing
  *"most complex and secured… not supported in OrBit today"*, *"adding IHU flashing for some software to
  the next version."* OrBit has a Sensus install/distribution mechanism and was working toward IHU
  flashing; the mechanism is undocumented publicly, and its channel is OBD DoIP (13400), not IHU WiFi.
  **OPEN** — contacting Power6 is the highest-value external lever.

**What the commercial product's OTA implies about its update server — INFERRED.** "Depending on your
location, service availability and internet connection services" reads as dependence on Volvo's
connected-car service (which varies by location/service), i.e. the OTA rides Volvo's infrastructure
rather than a custom server. It does not say "from our servers". **INFERRED** (CLAIM-level wording).

## 4. (d) Trust — could the IHU accept our self-hosted server?

**Pinned trust on the modern TLS stack — PROVEN.** The capture evidence shows the modern stack (517 B
hello, SNI `1.cep`/`cepdld`) rejects our self-signed MITM with `TLSV1_ALERT_UNKNOWN_CA` ×6. The legacy
stack (97 B hello, no SNI) is pending test against strict TLSv1 + SHA-1. **PROVEN** (modern pinned).

**App/OTA delivery rides the modern `c3`/`cepdld` chain — INFERRED.** `cepdld` (the download endpoint)
appears in the modern SNI class, and the c3 chain is what the unit resolves for connected services. So
the app/content delivery path most likely uses the **modern, pinned-trust** stack. **INFERRED.**

**Connectivity certificates — PROVEN (TJ 36626.1.0).** TJ 36626.1.0 "Connectivity Certificates" (saved
`TJ36626.1.0_MC-10238645-9999.txt`, 2023) documents that the IHU/TCAM/VCM hold connectivity
certificates: *"Change Market Certificate - affects all certificates for the IHU and TCAM (except TCAM
root certificates)"*, *"IHU Reload - affects all certificates for the IHU"*, *"TCAM root certificates are
automatically downloaded via OTA after TCAM factory reset or replacement (up to 20 minutes)"*, and a
VIDA "Cloud certificate summary" showing **3 certificates (Sensus)** / 5 (Android). Market certificates
are revoked when software downloads are ordered. So the IHU's TLS trust involves Volvo/market
certificates tied to the market and the module. **PROVEN** (primary).

**Would our self-hosted server be accepted — OPEN.** If the trust is pinned to Volvo's CA/SPKI, a
self-hosted server needs a certificate chaining to that CA (hard without Volvo's CA) or the pinning must
be bypassed. Whether the store is a per-hostname SPKI pin or a CA store, and whether a public-CA
certificate for our server would pass, is **OPEN** — pending a car session test. The legacy no-SNI stack
is the alternative lever (pending test). **OPEN.**

## 5. (e) Package acceptance from a non-Volvo server

**No per-app signature check observed — INFERRED / NEGATIVE.** No evidence of a per-app signature gate
was found in the app-packaging RE. **INFERRED** (no gate observed); **NEGATIVE** (no signature check
found).

**Unsigned SDK EXEs ran on real hardware — PROVEN (lab).** The vendored sensus-sdk example EXEs
(`HelloWorld.exe`, `TransparentHole.exe`) ran unsigned on the unit (PackageID 0x7B, AppStatus=Debug;
`docs/apps/sensus-app-sdk.md`). So the shell accepted unsigned third-party packages in the lab.
**PROVEN** (lab hardware).

**Production shell verification — OPEN.** Whether the production shell verifies packages differently is
`docs/PLAN.md` open question #4. **OPEN.**

**Per-IHU app records — PROVEN (tid519).** The IHU keeps a record of installed apps internally and
Volvo ties the IHU, VIN and installed app versions together (tid519). A third-party app slot must
coexist with Volvo's per-IHU app records. **PROVEN** (quote).

## 6. (f) Feasibility verdict

**(i) Can the Gracenote update carry an installer that repoints/adds the app server — PLAUSIBLE,
mechanism OPEN.** The Gracenote VBF is a decoded, forgeable container (blob chain + `file_checksum`;
an appended/injected blob is mechanically easy to forge — PROVEN structure). The community precedent
(Addendum C) is that an installer rides the Gracenote channel and does the file-level work, sidestepping
the VBF no-paths objection. **But** the Gracenote target region is dense (zero slack — PROVEN §2), so
the installer cannot be dropped into spare offsets; it must extend/restructure the file or write
elsewhere. Whether that installer can actually **repoint/add the app server** depends on where the
server config lives (§2, OPEN). **PLAUSIBLE** (INFERRED); the repoint step is the unproven link.

**(ii) Can the IHU then fetch our apps from our server — PLAUSIBLE-BUT-UNPROVEN, two gates.** The
network layer supports repointing (DNS-resolved hostnames — INFERRED §2), and unsigned third-party
packages have run (§5). The two gates are: **(1)** the app-server config locus is unidentified (OPEN);
**(2)** the pinned TLS trust on the modern stack must accept a certificate for our server (OPEN §4).
Until both are resolved, "fetch our apps from our server" is not proven. **PLAUSIBLE-BUT-UNPROVEN.**

**Minimum evidence chain (what would settle it):**
1. **Identify the app-install server config locus** — a car session or an IHU file/registry dump
   locating the hostname (EXE string / registry key / config file). *(Resolves §2.)*
2. **Test TLS trust with our own server** — a car session pointing the c3/cep* hostnames at our server
   (via DNS) with a certificate our stack can satisfy, and observing whether the pinned trust accepts
   it. *(Resolves §4.)*
3. **Confirm the Gracenote-injected installer route** — an OpenIHU or Power6 contact describing how the
   installer is carried and whether it repoints the server. *(Resolves §3 / Addendum C.)*
4. **Obtain the IHU drive image** (OpenIHU kit) — to measure the target-region size (tail slack) and the
   app-slot layout. *(Resolves §2 landing.)*

**What stays OPEN pending a car session / OpenIHU / Power6 contact:** the config locus, the trust-pinning
strictness, whether the Gracenote-injected installer is real (Addendum C is secondhand CLAIM), and the
production shell's package verification. None of these can be resolved from the local corpora alone.

## 7. New measurements this pass (Gracenote VBF re-download)

- **Re-download verified:** `lab/artifacts/gracenote/31667039AA.vbf`, 2,804,498,761 B,
  md5 `F981540EDA60E9338B65A2B2F1CF3610` — **byte-identical to the December baseline** and to the live
  manifest's md5. Manifest still live, same versionId `590add9fa726d008582b1405`, same size → product
  unchanged since 2017-05.
- **Header:** `file_checksum` = CRC-32 IEEE over `file[0x246:]` = `0xC927EC16` (match);
  `data_format_identifier=0x10` (Okumura LZSS, cracked 2026-12-13); `sw_part_number=31667039`,
  `sw_version=AA`, `ecu_address=0x1201`.
- **Blob chain:** 7 blobs, all file-contiguous; per-blob CRC16 (CCITT-FALSE over decompressed data) all
  verified (table in §2).
- **Slack:** zero inter-blob slack; payload tiles `[0x48, 2,978,273,352)`; head slack `[0,72)` = 72 B;
  all SQLite DBs page-aligned, no freelist pages → maximally dense.
- **blob0/blob1 content:** blob0 = 1,123 B VBF header text copy; blob1 = 72 B `VERSION_INFO`
  (`DataName=CDDB`, `Version=SPA/17/13/300`).

## 8. Sources

**Primary, fetched and saved under `artifacts/research/app-install-server/` (this pass):**
- `volvocars_uk_gracenote_support.md` — https://www.volvocars.com/uk/support/downloads/gracenote/
  (Gracenote 2 GB, all markets; release 05/05/2017, DB version 31667039AA; SPA model list; PC download
  manager → USB stick → in-car install; upload 15 min to several hours).
- `volvocars_uk_voice_control_support.md` — https://www.volvocars.com/uk/support/downloads/voice-control/
  (Voice control 1 GB; release 01/12/2020, version 31494215AA; same SPA USB flow).
- `TJ30991_MC-10205669-9999.txt` — XC90 Courtesy Upgrade C-10006 (2016): "Additional Apps available via
  Remote Update Service"; "Download and/or Update Apps using the Remote Update Service"; ~11 min
  download / ~40 min map install; Apple CarPlay installed with the software.
- `TJ31543.9.4_MC-10249344-9999.txt` — P5(SPA)/P6(CMA) software download guide (flow ends "Install and/or
  Update Apps in the Download Center").
- `TJ35058.1.4_MC-10210717-9999.txt` — Sensus/Sensus Connect navigation base map versions (map delivery
  chain, for the map-vs-app distinction).
- `TJ36626.1.0_MC-10238645-9999.txt` — Connectivity Certificates (2023): IHU/TCAM/VCM certificates;
  market certificates; "3 certificates (Sensus)"; TCAM root certs via OTA; types incl. 225 (V60 II),
  256 (XC90/S60).
- `manifest_gracenote_58e49cbd_current.xml` — live Gracenote manifest (versionId
  `590add9fa726d008582b1405`, size 2,804,498,761, file `31667039AA.vbf`, md5).
- `nodes_545be7f4_gracenote.xml` — node list (node9/10/12/15.reloadedtech.com, node14.rti-cdn.com).
- `openihu_home_2026-12-19.html` — OpenIHU home page (kit contents: SBL, VBF reload files, drive image,
  executables incl. CarPlay/Android Auto, engineering-mode docs; Discord-gated).
- `polestar_forum_volvo_api_thread.md` — polestar-forum Volvo-API thread: `cepmobsig.eu.c3.volvocars.com:8883`
  MQTT; TLS cert `cepmobsig.eu.ericssoncvc.com` (Ericsson Connected Vehicle Cloud).

**Large package (this pass), under `lab/artifacts/gracenote/`:**
- `31667039AA.vbf` (2,804,498,761 B, md5 `F981540EDA60E9338B65A2B2F1CF3610`), `download.log`,
  `decode.log`, `decoded/blob0.dec`…`blob6.dec` (all CRC-verified).

**Cross-referenced local sources (saved under `artifacts/research/custom-app-vbf-file-export/`):**
- `tj30592_incar_apps_remote_update.txt` — SPA "In-car apps via Remote Update Service" (Type 256,
  MY2016; Sensus cloud → VCM → IHU; IHU Reload SP 31444445 / VCM Reload SP 31427694; 90 s cloud-connect
  window).
- `spaycetech_tid519_ihu.html` — Power6 IHU thread: app catalog + update notifications come from the
  VOLVO servers; IHU/VIN/app-version binding; IHU keeps installed-app records internally.
- `spaycetech_tid96_sensus_icup.txt` / `spaycetech_tid1137_orbit_v120.html` /
  `spaycetech_tid160_orbit_flash.html` — OrBit/Power6 distribution/installation method; "Software flashes
  can be loaded from a Package File provided by us"; IHU flashing "not supported in OrBit today".
- `ihudeployment_home.txt` — commercial product (ihudeployment.com): "Installed by installation
  partners"; "Self-install: Planned"; OTA "depending on your location, service availability and internet
  connection services".
- `volvo_forum_nl_gekraakt.html` — volvo-forum.nl "Sensus gekraakt": community expects USB-stick install
  ("Het lijkt erop dat het via USB-stick geïnstalleerd kan gaan worden").
- `motortalk_t7307155_key_quotes.txt` — USB stick installs "UPDATES to System, Sprache und Karten";
  non-Volvo-offered apps cannot be installed by the owner.
- `volvoforums_307817_search_render.txt` — community install matrix (car SW not USB-installable; Sensus
  app updates direct when connected; satnav maps USB-installable).

**Internal cross-refs (baseline, cited not re-derived):**
- `docs/updates/sensus-update-tool-analysis.md` (§5 delivery chain, §5.5 VBF structure, §5.5.4/§5.5.5
  Gracenote + codec crack).
- `docs/updates/research-custom-app-vbf-file-export.md` (Addenda A3/A4/C).
- `docs/apps/sensus-app-sdk.md` (app packaging, QtArbiter/OTAManager, stock inventory, unsigned EXEs).
- `docs/updates/capture-analysis.md` + `docs/updates/ihu-connected-services-dns.md` (c3 chain, TLS
  stacks, pinned trust, MQTT gate).
- `docs/updates/vbf-ihu-install.md` (VBF/SPA variant, checksum fields).

## 9. Open questions

1. **App-server config locus** — where does the IHU store the app-install server hostname (EXE string /
   registry / config file)? *(§2 — car session or IHU dump.)*
2. **TLS trust strictness** — is the modern-stack pinning a per-hostname SPKI pin or a CA store; would a
   public-CA certificate for our server pass? *(§4 — car session with our server.)*
3. **Gracenote-injected installer reality** — is the Addendum C route (installer carried in the Gracenote
   product, repointing/adding the server) real, and how is it performed? *(§3 — OpenIHU/Power6 contact.)*
4. **IHU target-region size** — is the Gracenote target region larger than the declared 2.98 GB (tail
   slack for an injected blob)? *(§2 — IHU drive image.)*
5. **Production shell package verification** — does the production shell verify packages differently from
   the lab (which accepted unsigned EXEs)? *(§5 — `docs/PLAN.md` open question #4.)*
6. **Catalog format** — what format serves the Download Center app catalog, and from which exact host?
   *(§1 — car session capture.)*
