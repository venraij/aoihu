# research-ihu-dumps-executables-spa.md — IHU dump files & executables for SPA: what is reachable TODAY

**Question:** are full IHU disk/dump artifacts (HDD images, unit dumps, VBF reload
dumps, NK.nb0/EBOOT.nb0/SBL boot files) and executables (system EXEs, stock
CarPlay/Android-Auto EXEs, updater EXEs, engineering-mode tools) for the SPA
platform publicly reachable TODAY — and has any known gate opened up? Secondary
(owner objectives, 2026-12-21): what public evidence now exists for (1) folder/drive
structure + network shares, (2) inbound/outbound network-service mapping, (3) VBF
install mechanism, (4) exact hardware spec per IHU revision + coupled model years.

**Scope:** SPA Sensus WinCE IHU (our car).
Other non-SPA hits carry a platform label (Sensus Connect, P1 ECU, Nissan Leaf).
**AAOS/iCUP-era material is out of scope for this repo at the moment** (owner
decision 2026-12-21): those rows were dropped from this doc, but every source
remains saved under `artifacts/research/ihu-dumps-executables-spa/` for a later
pass.
**Date:** 2026-12-21. All measurements made same-day; every source saved under
`artifacts/research/ihu-dumps-executables-spa/` (160 files — 113 official-channel
+ 48 community/forum under `forums/`). Grades:
**PROVEN** (fetched/measured), **INFERRED**, **CLAIM** (asserted, artifact not
fetched), **NEGATIVE** (searched, absent), **OPEN** (claimed but gated).

**Baseline cited, not re-derived:** `research-ihu-files-shared-online.md`
(2026-12-17, 106 sources): delivery side fully open (bootstrap EXE per slug →
manifest → nodes → packages; Sensus Update SPA v1.3.2 = SensusCompressed.exe +
.7z); OpenIHU kit Discord-gated; sls13n/sensus-sdk only public WinCE-7-ARM
corpus; Sensus Connect MEGA image + ATA password; mhhauto/volvo4life/swedespeed
BHTeam negative-or-gated; no public SPA WinCE full HDD image / VBF reload files /
SBL / security codes / stock AA+CarPlay EXEs / eng-mode docs as of 2026-12-17.
Also cited: `research-no-mechanical-file-export.md`, `vbf-ihu-install.md`,
`vbf-0x10-codec.md` (0x10 = Okumura LZSS, SOLVED; unpacker OPEN),
`research-usb-install-package.md` (stock stick contract PROVEN),
`ihu-connected-services-dns.md` + `capture-analysis.md` (network baselines).

## TL;DR

- **Dumps/EXEs: still nothing new in the public file layer.** No public SPA WinCE
  full HDD image, no IHU/OS VBF reload files, no SBL/NK.nb0/EBOOT.nb0, no
  security-code list, no stock AA/CarPlay EXEs, no eng-mode docs — all unchanged
  from the 2026-12-17 baseline. **[PROVEN NEGATIVE / OPEN gating]**
- **The OpenIHU gate is still closed but the site moved:** openihu.com now reports
  full-screen CarPlay + phone maps on the DIM as DONE ("SPA and CMA platform
  cars"), carries a disambiguation section for the commercial product
  (ihudeployment.com), and states the Discord is closed with **no invite link**.
  One invite leaked in the wild (swedespeed, Nov 2026: `discord.gg/BFtwZuTAj`)
  but the Discord API says **EXPIRED**. **[PROVEN]**
- **Delivery side unchanged:** Sensus Update SPA appPkg manifest is byte-identical
  to 2026-12-17 → still **v1.3.2**; no newer version. New region slugs
  (spain-portugal, germany, japan + 8 more probed) all serve bootstrap EXEs with
  the same 5-embedded-id layout. **[PROVEN]**
- **NEW for objective (4): a public hardware-spec layer now exists** — Volvo's own
  RED Declaration-of-Conformity page (updated 2025-01-20) + its DoC PDFs +
  community part-number threads establish IHU 3.x = WinCE SPA (NR-0V / NR-1V,
  Mitsubishi Electric Sanda Works), plus community WinCE SPA IHU part numbers
  (36010346 = 2018-only; 36010929/36010930 = 8F11/8F12 exchange units; 36011649
  umbrella; 32247688 = 2019+ "faster hardware"). Still NO public CPU/RAM numbers
  for the WinCE revisions (storage TYPE is now community-evidenced: 90 GB HDD →
  120/128 GB SSD across generations, c2) and no official P/N↔model-year table.
  **[PROVEN (page/PDFs) / CLAIM (community PNs)]**
- **NEW from the community pass (c-rows):** the r/CarHacking SPA thread was fully
  recovered — an owner **HAS pulled an SPA HDD image** (SATA-password removal) and
  reports **most of the OS image lives on the on-board flash chip** (HDD carries
  maps/apps); the image was never posted publicly. Also recovered: the spaycetech
  519 hardware matrix (best public per-revision evidence), the v-spa.net forum
  shutdown (manifesto: VIDA [Crypt] redaction + config-match lockout warning), and
  the commercial product's now-LIVE community Discord (no files shipped).
  **[PROVEN]** (`forums/pullpush_uu00hd_*.json`, `forums/spaycetech_519_*`)

**First-hand system logs now in hand (2026-12-22).** The unit's own logs were
exported to USB (`docs/updates/research-ihu-log-export.md`) — closing the
long-standing "no system log samples" gap. Read from inside, they corroborate
the community hardware matrix: **digital mics** (SH.LOG "Mic type is digital",
consistent with the digital-mic split for MY2020+ / IHU 3.2, c2).
**[PROVEN (first-hand)]**

## Objectives — evidence status vs what a dump/EXEs would settle

| # | Objective | Current evidence (public) | What a full dump or the stock EXEs would uniquely settle |
|---|---|---|---|
| 1 | Folder/drive structure + network shares | Baseline only: `\HDD3\Qt\` app tree + `0x000000XX` slots (sensus-sdk sources); RTI SLOT layout is pre-SPA. NEW (community, c-rows): owner-confirmed SPA HDD image
pull via SATA-password removal — **OS on on-board flash, HDD carries maps/apps**
(c1, PROVEN; image never posted); spaycetech 519: disk cloneable but
password-protected, paid unlock needed first (c2); volvoforums 5046252 (P2-era,
same technique): SLOT0/MAPDATA0 + ATA password + diskimager/clonezilla (c5). |
Mount points and full drive layout; whether any share protocol (SMB/telnet) is
stock vs disabled; HDD3 vs other volumes; the flash-vs-HDD OS split
| 2 | Inbound/outbound network services | Baseline captures (cited, not re-derived): CENP MQTT-over-TLS :8883, :443 app-gateway gate, inbound TCP filtered 1–65535 unit-wide, DHCP opt60 `udhcp 1.24.1`, hostname `ISTA-VCC[...]`. NEW (community): spaycetech 519 IMAY2023
Wireshark capture — IHU↔Volvo servers **TLSv1.2**, download requests carry the
**VIN**, Volvo matches VIN↔IHU unique number and blocks on mismatch (c2);
v-spa.net manifesto: config-match enforcement against Volvo PIE servers (c4). |
The complete service/port/hostname/URL list as shipped (strings in system EXEs +
config), incl. what the stock unit listens on when eng-mode/telnet is enabled;
the server-side VIN↔IHU binding rule
| 3 | VBF install mechanism (Gracenote + speech) | Baseline: `vbf-ihu-install.md` (detection/install flow), `vbf-0x10-codec.md` (0x10 = Okumura LZSS SOLVED, verified unpacker OPEN), stock stick contract PROVEN (`research-usb-install-package.md`); Gracenote VBF (2.8 GB) + speech VBF held locally. NEW (community): spaycetech 519
— VIDA reload software is **encrypted packages**; VIDA runs scripts to **decrypt
and unpack the individual VBFs** (c2); spaycetech 460 — module VBFs are
**config-coupled** (wrong flash bricks the module) (c9); swedespeed 711762 —
OpenIHU full-screen maps install via **USB stick copy** (CLAIM, walled) (c7). |
Where VBFs land/are applied on the internal drive (staging paths, post-install
state), the installer logic in the stock EXEs, and the decrypt/unpack chain VIDA
uses
| 4 | Hardware spec per IHU revision + coupled model years | **Advanced this pass** (rows h1/h2/h6/h7/c2): IHU 3.2↔NR-0V (Volvo's own DoC-page label, MY2020+), NR-0V/NR-1V = Mitsubishi Electric "Audio Navigation Unit"; WinCE SPA PNs 36010346 (2018-only), 36010929/36010930 (8F11/8F12), 36011649, 32247688 (2019+ faster). NEW (community, c2/c11): spaycetech 519 gives the **best public hardware
matrix** — P/N 32247896 AA / HW 31667665 AA (built 18/08, 90 GB 3.5" HDD, CD
connector at rear) vs 32343488 AA / HW 32343493 AA (built 21/02, 120 GB SSD, no
CD connector); "HW 3.0 Sensus 31483226" → "HW 3.2 Sensus 32343493, 128 GB SSD,
no CD plug (green FAKRA)"; analog mics pre-MY2019 vs digital (32265871 L /
32265869 R); current
SPA SW 5.0.5 (c11). Gaps: no public CPU/RAM numbers for WinCE revisions; no
official P/N↔MY table; storage form factor now community-evidenced (HDD→SSD
generation change) but no CPU/RAM figures. | Exact board revision, CPU/RAM/storage per revision as fitted; ties SW version strings (in stock EXEs / Version.log) to HW revisions — closes the per-revision matrix from the inside |

## Findings

| # | Lead | What | Format/size | Access | Platform | Grade | Source |
|---|---|---|---|---|---|---|---|
| d1 | OpenIHU kit (codes, SBL, VBF reload IHU+OS, HDD image, EXEs incl. AA & CarPlay, eng-mode docs) | Site rebuilt: full-screen CarPlay + DIM maps reported DONE; "SPA and CMA platform cars"; commercial-product (ihudeployment.com) disambiguation; Discord closed, **no invite link**; kit list unchanged | claimed artifacts, still no public file links (page has anchor links only) | gated | SPA (+CMA mention) | OPEN (gate) / PROVEN (site state) | `openihu_com_now.html`, `openihu_com_now.txt` — https://openihu.com/ |
| d2 | x119/OpenIHU GitHub | README-only (59 B), new commit 2026-12-11 "Update README.md" (content = title + openihu.com link), 3 commits total, 0 releases, no wiki, 1 fork (achilleswu, unchanged 2025-01) | repo JSON | public | SPA | PROVEN (state), artifacts OPEN | `gh_repo_x119_OpenIHU_now.json`, `gh_commits_x119_OpenIHU.json`, `gh_tree_x119_OpenIHU_now.json`, `readme_x119_OpenIHU_now.md`, `gh_forks_x119_OpenIHU.json` — https://github.com/x119/OpenIHU |
| d3 | Leaked Discord invite `discord.gg/BFtwZuTAj` | Posted in swedespeed 711762 (Nov 5, 2026, "beta testers are posting photos"); Discord API v9: **"Invite is expired"** (code 50270) | API JSON | public (expired) | SPA | PROVEN (expired) / CLAIM (thread) | `swedespeed_711762_openihu_full.md`, `discord_api_invite_BFtwZuTAj.json`, `discordgg_BFtwZuTAj_status.txt` — https://www.swedespeed.com/threads/openihu-full-screen-maps-for-sensus.711762/ |
| d4 | r/Volvo 1x79ga8 "Sensus beats AAOS" (~Oct 2026) | OpenIHU beta-tester thread (445 upvotes / 283 comments); snippets say members asked for a NEW discord link ("some have already posted the links") — a working invite may be inside the comments | reddit (wall) | **WALLED** (interstitial; pullpush empty; redlib instances dead; browser tool unavailable in subagent) | SPA | CLAIM (snippets) | `reddit_snippets_wall.md` — https://www.reddit.com/r/Volvo/comments/1x79ga8/sensus_beats_aaos/ |
| d5 | Sensus Update SPA version check | appPkg `54e40ff89bafa20b9035c67e` current.xml **byte-identical** to 2026-12-17 save → still **v1.3.2** (versionId 556e0b4aef91100d841a5027) | XML 919 B | public | SPA | PROVEN (NEGATIVE for a new version) | `manifest_appPkg_now.xml` — http://cache.manifests.reloadedtech.com/manifests/54e40ff89bafa20b9035c67e/current.xml |
| d6 | New bootstrap slugs | `/windows/spa/spain-portugal` 2,452,424 B; `/germany` 2,452,424 B; `/japan` 2,497,128 B (all 200, x-msdownload, sha256 prefixes 0bd33496/9fa7f13d/a19ebebc); HEAD-200 for france/finland/baltic/north-america/india/turkey/africa-and-middle-east/south-america; embedded-id layout unchanged `[appPartner 51f95bbb…, vehiclePartner 52d4e92e…, mapPkg, uiPkg 54e3d4ae…, appPkg 54e40ff8…]` | EXEs | public | SPA | PROVEN | `su_spa_spain-portugal.exe`, `su_spa_germany.exe`, `su_spa_japan.exe`, `su_spa_slug_probe_summary.txt` — https://sensusupdate.volvocars.com/windows/spa/<slug> |
| d7 | New-region manifests | spain-portugal `EU_UR154_ES-PT` v1560; germany `EU_UR142_DE` v1560; **japan `SPA_JP` version `26w46`** (week-based versioning, policy None — different scheme from the EU_UR release-number scheme) | XML | public | SPA | PROVEN | `manifest_probe_54d0cc619bafa209404b32d9_spain-portugal.xml`, `manifest_probe_54d0c8b49bafa209404b32cb_germany.xml`, `manifest_probe_56409fdeef91100b9c3ac7e5_japan.xml` — http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml |
| d8 | sls13n/sensus-sdk | Remote HEAD = `ec6be7f` (2026-07-26) = our clone HEAD → **no new commits** since baseline | git | public | SPA (WinCE SDK) | PROVEN (NEGATIVE) | `gh_commits_sls13n_now.json`, `local_sls13n_clone_state.txt` — https://github.com/sls13n/sensus-sdk |
| d9 | 930680849/volvo-sensus-firmware | Still README-only (2,051 B, pushed 2026-12-10); wiki enabled but **empty** (wiki git repo not found) | repo | public | SPA | PROVEN (NEGATIVE — promised archive still empty) | `gh_repo_930680849_now.json`, `gh_tree_930680849_now.json`, `wiki_refs.txt` — https://github.com/930680849/volvo-sensus-firmware |
| d10 | GitHub code search for EXE names | `QtArbiter` → 4 hits, ALL sls13n/sensus-sdk docs; `HDbugif.exe` 0; `SensusCompressed.exe` 0; `MelcoMapUpdateMain_SPA` 0; `serviced.exe volvo` 0; `MapUpdate.exe`/`OTAManager.exe`/`Perf_log.exe`/`systemwatcher.exe` → noise only (top hit neutrinus/OSM2Leaf = **Nissan Leaf Clarion** WinCE project, not Volvo) | code search | public | — | PROVEN (NEGATIVE: no stock EXE blobs anywhere on GitHub incl. gists) | `gh_code_*.json` (12 files) — https://github.com/search?q=… |
| d11 | GitHub repo searches (13 queries: volvo sensus ihu / spa ihu / sensus wince / ihu dump / volvo hdd image / nk.nb0 / eboot volvo / qtarbiter / sensus firmware / openihu / volvo vbf / sensus sdk / volvo ce7 ihu) | Only known repos: x119/OpenIHU (README), 930680849 (empty), sls13n (SDK), consp/vbfdecode, gorgiaxx/vbf_extractor, bwesterb, klausen-tech (soil sensor — false positive, baseline); `nk.nb0`/`eboot volvo` hits are non-Volvo WinCE hobby projects (RaduTek CEonPi/CE-on-iPod) + `Alain94W/VolvoSBLUploaderTool` (**P1-platform 9S12(X) ECU** SBL uploader — ECU SBL, not IHU SBL) | repo search | public | mixed | PROVEN (NEGATIVE for new IHU-content repos) | `gh_repo_search_*.json`, `gh_repo_Alain94W_VolvoSBLUploaderTool.json`, `readme_Alain94W_VolvoSBLUploaderTool.md` |
| d12 | archive.org (4 NEW queries only) | `volvo ihu dump`, `sensus hdd image`, `volvo spa wince`, `volvo ihu exe` → **0 hits** on both advancedsearch (metadata) and the scrape API; baseline queries not repeated | JSON | public | — | PROVEN (NEGATIVE) | `archive_search_*.json` (4), `archive_scrape_*.json` (2) — https://archive.org |
| h1 | Volvo RED DoC page (en-om support topic 435efc2f…, "Updated 01/20/2025") | **Volvo's own labels (SPA WinCE line):** "NR-0V 002 **IHU 3.2** EU Declaration of Conformity" (Melco) under *MY2020+*; "NR-1V (No RQZY4-0064)" under *MY2021+*; "RED NR-0V 2021" under *MY2021+*; "RED NR-0V 2023" under *MY2023+*; general section lists undated NR-0V + NR-1V DoCs and Volvo Ref 31438104/31472201/31483411/31483412/31483416 (NB1948). The page also carries IHU-4-0 + "MAM" entries under MY2020+ (AAOS-era — out of scope, sources retained) | HTML page + PDF links | public (curl 403 Akamai wall; captured via reader proxy) | SPA WinCE | PROVEN | `volvocars_dock_page_extract.md` — https://www.volvocars.com/en-om/support/topic/435efc2f723398d6c0a801514b97e33a/ |
| h2 | DoC PDFs (scanned; vision-transcribed) | **NR-0V** = "Audio Navigation Unit", Mitsubishi Electric Corporation **Sanda Works** (Sanda-city, Hyogo Japan): issued 7 Sep 2020 (RQZY4-0036, UL Japan cert ULAR2009119 — the file Volvo labels "IHU 3.2 Melco" MY2020+); type **2021** issued 7 Dec 2021 (RQZYY4-0119); issued 10 Mar 2023 (RQYY4-0170). **NR-1V** = same manufacturer, issued 23 Feb 2021 (RQZ7Y4-0064). (The IHU-4-0 DoC on the same page — Aptiv "Car Radio Infotainment-System" HW/SW PF10, Aug 2019 — is AAOS-era, out of scope, sources retained.) | 4 PDFs (scans, no text layer) + page-1 renders | public (blob.core.windows.net, no wall) | SPA WinCE line (per h1 labels) | PROVEN (transcription) | `doc_NR-0V_002_IHU_3.2_Melco_MY2020plus.pdf/.png`, `doc_NR-0V_2021.pdf/.png`, `doc_NR-0V_2023.pdf/.png`, `doc_NR-1V_RQZY4-0064.pdf/.png` — links in `volvocars_dock_page_extract.md` |
| h6 | WinCE SPA IHU part numbers (drive2 imp070, 2021-10-05, XC60 2G MY2018) | 2018 cars: **one** IHU option only (photo PNs 36010346 + accessories); 2019+: **4 options** incl. 36011649 (umbrella) and **32247688** ("the newest"); author bought 32247688 from Poland (~13.5k RUB delivered), swapped into a 2018 car: unit booted in Polish, **software reload REFUSED** (new IHU not offered as replacement for that VIN — config-component check), certificates loaded OK, Polestar mode restored, SRS errors after reassembly (unresolved); swedespeed background: "from 2019 the hardware changed to something faster", someone claims re-soldering the newer CPU into the older IHU works; commenter asked about SSD swap (author: no) | article (fetched via reader; DDoS-Guard blocks plain curl) | public | **SPA WinCE** | PROVEN (article) | `drive2_600252810612705764_ihu_upgrade.md` — https://drive2.ru/l/600252810612705764/ |
| h7 | WinCE SPA IHU part numbers (swedespeed 677453, Mar 2024, 2017 S90) | Exchange units **36010929** (variant code **8F11**, HW 32326054/32326620/32375668/32413746) and **36010930** (**8F12**, HW 32326055/32326621/32375669/32413747); parts-webstore "Infotainment Head Unit IHU **HW 32141474**" (for …929) / "**HW 32141476**" (for …930); umbrella **36011649** $1,870.96; other PNs seen: 32209676, 31667663, 32247688 (used ~$400 on Bildelsbasen), 32141084; OP notes 36010930 lists 2019–2024 while 36010929 lists 2017–2018 S90 | thread | public | SPA (WinCE era; …930's 2021–2024 rows straddle into AAOS years — treat PN↔MY mapping as community-grade) | PROVEN (thread) / INFERRED (era straddle) | `swedespeed_677453_part_numbers_full.md` — https://www.swedespeed.com/threads/part-numbers-for-sensus-system.677453/ |
| h10 | Local TJs for hardware specs | Grep of the 19 SPA Sensus TJs in `tjs/` for CPU/RAM/hardware/part-number/revision: **no** CPU/RAM/hardware-revision specs (hits are seat-memory/programming noise + software-product PNs like 31483292/31483300/31682450 in TJ 31543.9.4) | local corpus | — | SPA | PROVEN (NEGATIVE) | local `tjs/*.pdf` (cited, not re-fetched) |
| v1 | Volvo official download portals | `volvoondemand.volvocars.com` → connection failure (000, DNS-dead); `volvocars.com/int/v/owners/manuals-and-downloads/` → 403; `volvocars.com/us/support/downloads/maps/spa/` → 403 (Akamai wall, baseline a3); the DoC page (h1) → 403 headless, reader proxy works | probes | walled | SPA | PROVEN (walls) | `volvo_official_page_probes.txt` |
| v2 | mhhauto (new leads since baseline) | One 2026 portal-listing hit ("Automotive and device-specific checksums … UART dump log") — no new SPA IHU dump/VBF/SBL thread surfaced; attachments login-gated (baseline unchanged) | search | mostly walled | — | NEGATIVE (weak search) | search evidence inline; baseline `forum_mhhauto_*` cited |
| w1 | Wayback openihu.com | No new HTML snapshots since 2025-03-01; latest capture 2025-09-21 is an image asset (`openihu.com/32141790.png`); the current redesigned site is **not yet archived** | CDX | public | SPA | PROVEN | `wayback_cdx_openihu_now.txt` — http://web.archive.org/cdx/search/cdx?url=openihu.com* |
| c1 | r/CarHacking uu00hd "Volvo SPA platform (16+) infotainment" — FULL text recovered | TechInTheCloud (2023-08): "used an HDD sata password remover and was able to pull an image of the drive … I have most of the OS image that is loaded on the on board flash chip" → an owner **HAS pulled an SPA HDD image** (never posted); **OS on on-board flash, HDD carries maps/apps**; same thread: decrypted update files, DoIP 0x27 unlock, VBF container over UDS, imgur album of IHU update files/logs; Volvo official reply (quoted 2025-04): stock Sensus CarPlay has no portrait-fullscreen support; newer CarPlay versions have software/hardware requirements Sensus does not meet; AAOS conversion "not offered and technically unfeasible" | thread + 47 comments | full (pullpush.io; reddit.com blocks datacenter IPs) | SPA (MY16+, XC40 per OP) | PROVEN | `forums/pullpush_uu00hd_submission.json`, `forums/pullpush_uu00hd_comments.json`, `forums/reddit_carhacking_uu00hd_spa_infotainment.json` — https://www.reddit.com/r/CarHacking/comments/uu00hd/ |
| c2 | spaycetech 519 "IHU" — hardware matrix + install mechanics | Original IHU P/N **32247896 AA / HW 31667665 AA** (built 18/08, **90 GB 3.5" HDD**, CD connector at rear) vs donor **32343488 AA / HW 32343493 AA** (built 21/02, **120 GB SSD**, no CD connector); "HW 3.0 Sensus 31483226 (16-03 XC90)" → "HW 3.2 Sensus 32343493 (21-03 XC40), 128 GB SSD, no CD plug (green FAKRA)"; analog mics pre-MY2019 (16-18 XC90, 17-18 S90, 18 XC60) vs digital (P/N 32265871 L / 32265869 R); IHU swap works if P/N/supersession matches; VIDA "Market change certificate" ($90) restores downloads; **disk cloneable but password-protected — paid unlock software needed first**; IMAY2023 Wireshark: IHU↔Volvo servers **TLSv1.2**, download requests carry the **VIN**, Volvo matches VIN↔IHU unique number and blocks on mismatch; **VIDA reload software = encrypted packages; VIDA scripts decrypt/unpack the individual VBFs**; Power6 (2024-07): IHU flashing coming to OrBit, collaboration offer | MyBB archive pages 1–5 | full (forums.spaycetech.com/archive) | SPA (S60/XC90/XC60/XC40) | PROVEN | `forums/spaycetech_519_ihu_archive.html` + `_p2.._p5_archive.html` — https://forums.spaycetech.com/showthread.php?tid=519 |
| c4 | v-spa.net — SPA hacking community forum SHUT DOWN | Now a single "Blocked by Sweden" manifesto page; /forum/ = 404. Manifesto facts: Volvo changed VIDA so **[Crypt] log lines are redacted** (seed/key pair AND "VBF decryption keys" no longer captured; previously 3DES-decryptable with a hardcoded secret key + IV, same scheme as P1-3 logs); **config-match enforcement against Volvo PIE servers** blocks dealer software service unless config matches exactly; WARNING: "DO NOT update apps on your Sensus based IHU, it will upload modified config and will most likely mean you get locked out of dealership software updates" | HTML | full | SPA | PROVEN | `forums/vspa_net_home.html`, `forums/vspa_forum.html` — https://v-spa.net/ |
| c5 | volvoforums.org.uk 5046252 "IAM 2.1 — DIY fix & MAP Update" (Jun 2026) | Full DIY drive procedure on a P2-era IAM 2.1: ATA password **'Siihakawhc2o6937' + 16 trailing spaces** (same family as fasser's RTI thread), Victoria HDD/SSD unlock, backups via diskimager + clonezilla, **SLOT0 partition + MAPDATA0 folder**, USB update files STDMAP00/STDMAP01/STDVCE each split into .zz0/.zz1 parts needing join; dealer quotes reload £150+, IAM replacement £1600+ | thread text (guest fetch) | full | **P2/RTI-era IAM 2.1 (not SPA)** — same ATA-unlock technique + map-file join mechanics | PROVEN | `forums/volvoforums_5046252_iam21_diy.txt` — https://www.volvoforums.org.uk/forum/technical-topics/s60-v60-11-18-xc60-09-17-general/5046252-iam-2-1-diy-fix-map-update |
| c6 | Commercial product (ihudeployment.com) re-check | Product now named on-site; supports **IHU 3.0/3.1/3.2** from day one, software-only, CarPlay must be enabled on the car, Android Auto "will follow at a later date"; per-generation frame rates (3.1/3.2: 45 fps center / 30 fps DIM; 3.0: 30/24); DIM support needs 12.3" cluster + Sensus Nav; "acts as a factory downloadable app in every aspect" (factory reset removes it, activation remains); **community Discord discord.gg/ZFRkKAFgj7 verified LIVE** (expires_at null, bot-created); no EXEs/dumps/system files exposed; still partner-installed | HTML + Discord API | full | SPA IHU 3.0/3.1/3.2 | PROVEN | `forums/ihudeployment_com_2026-12.html`, `forums/discord_invite_ZFRkKAFgj7.json` — https://ihudeployment.com/ |
| c7 | OpenIHU invite history — two invites, both dead (complements d3) | discord.gg/BFtwZuTAj (swedespeed 711762, 2026-11-06) = "Invite is expired" (API 50270); discord.gg/yMfWWQyTa (r/Volvo comment Jul 2026: "they got Doom working on it and are constantly updating the discord") = "Unknown Invite" (API 10006); swedespeed 711762 p4 snippet: OpenIHU full-screen maps installed by "copy file to a thumb drive and put in the car's USB port to install on Sensus. Just a way to avoid piracy" (poster owns 2019 V60 T5) | Discord API JSON + thread snippet | API-verified / walled | SPA | PROVEN (invites dead) / CLAIM (USB install) | `forums/discord_invite_BFtwZuTAj.json`, `forums/discord_invite_yMfWWQyTa.json`, `forums/jina_swedespeed_711762_openihu.txt` |
| c8 | Power6 (OrBit) HDD-extraction offer — citation deepening | swedespeed 663122 p4 (2023-01-29): "I got a Sensus IHU, on the bench, running, got the HDD extracted, I got most of the Sensus system software, and working on the Windows CE OS"; spaycetech 96 (2023-06-15, full post): HDD extracted + "a good portion of the system files" + "with OrBit I have the distribution/installation method already in place for any hack … I can give you what I got"; 519 (2024-07): IHU flashing coming to OrBit. Nothing new published since baseline (latest 519 posts Nov 2025); still contact/PM-gated. SSD-clone question also discussed in swedespeed 640384/663692 (wayback capture saved) | archive + snippets | gated (contact/PM) | SPA WinCE | CLAIM | `forums/spaycetech_96_archive.html`, `forums/wayback_swedespeed_640384.txt` — https://forums.spaycetech.com/showthread.php?tid=96 |
| c9 | spaycetech 460 "V90/XC90/S90 HK AUD .VBF Files" (2024) | Module-level VBF mechanics on SPA: HK AUD P/N 36003062 / HW 31456942 identical across 60/90 series; **flashing software must match the AUD's stored output configuration or it bricks** ("DO NOT DO IT! Your AUD will turn into brick"); official path = brand-new AUD + "AUD exchange" reload software via VIDA/OrBit; "451/amp level, 460/speaker count, 466/amplifier variant settings are legacy … not used on SPA or CPA (android) models" — SPA module SW is config-coupled, same pattern as the IHU VIN/P/N matching | archive pages 1–3 | full | SPA (+CPA note) | PROVEN | `forums/spaycetech_460_aud_vbf_1.html`, `_vbf-2.html`, `_vbf-3.html` — https://forums.spaycetech.com/showthread.php?tid=460 |
| c10 | spaycetech 364 "Volvo xc60 HCMR File SBL VBF" (2024) | Request for SBL + VBF for an SPA HCMR module (XC60 2019, HW 31427777AE, SW P/Ns 32293837AA/32293838AA/32133950AA); BeachBoy reply points to FriedrichPutrid's VBF collection on v-spa.net (now dead, c4) and "@x119 here has many too"; **no files attached in-thread** — confirms SPA-side SBL+VBF collections existed but nothing public downloadable | archive | full | SPA | PROVEN (NEGATIVE) | `forums/spaycetech_364_hcmr_sbl_vbf.html` — https://forums.spaycetech.com/showthread.php?tid=364 |
| c11 | SPA Sensus software 5.0.5 + bricked-IHU thread | r/Volvo 1u4541k: 2022 V90CC IHU died "flaky ever since the 5.0.5 rollout"; dealer full software recovery/reload FAILED; $3815 replacement quote, part on backorder; 5.0.5 = current SPA Sensus version (volvocars release-notes snippet "Software release date: 2026-02-16"; page Akamai-walled, 441 B); related r/Volvo 1s3tu53 (Mar 2026) complains about 5.0.5 UX on SPA Sensus | pullpush selftext + snippet | selftext full / page walled | SPA WinCE | PROVEN (thread) / CLAIM (version date) | `forums/pullpush_volvo_recent.json`, `forums/volvocars_lb_s60_release_notes.html` — https://www.reddit.com/r/Volvo/comments/1u4541k/ |
| c12 | mhhauto — hard Cloudflare wall; newer thread snippets | Cloudflare blocks curl (403), jina reader (403), browser (60 s+ "Just a moment…" persists). Search-snippet leads: "Volvo Sensus Navigation Update Problem - Please insert USB number 0" (2026-11-27, HDD-based nav), "Volvo V60 SPA MY2022 - VCM Backup Battery Reset" (2026-09-11), remote-programming service listing incl. "Sensus to I-Cup Upgrade (Latest infotainment system swap)" + TeamViewer/DICE/Passthru/DoIP, "VOLVO SENSUS IAM 2.1 EUROPE 2020 MAPS" (2018, P2 maps, no password). **No new SPA dump/EXE offers; attachments login-gated** | wall evidence + snippets | walled | mixed | NEGATIVE (weak search) | `forums/mhhauto_2221_32_curl.html`, `forums/jina_mhhauto_sensus_nav_update.txt`, `forums/mhhauto_2221_32_imaging_hdd_ssd.txt` |
| c13 | Other SPA-context threads (no files) | r/Volvo 1qurpsq: Isudar v2 aftermarket retrofit module (aftermarket box + screen path, NOT WinCE-internal; wireless CarPlay, stock reverse camera, "not a fully OEM experience"); r/Volvo 1v4maaz (Jul 2026): fullscreen complaint thread — comments point to OpenIHU ("pretty close to being just an installation addon", Doom working) + Isudar as stopgap | pullpush selftexts + comments | full | SPA WinCE | PROVEN | `forums/pullpush_volvo_recent.json`, `forums/pullpush_1v4maaz_comments.json` |

**2026-12-23 update:** `d2` superseded — x119/OpenIHU now carries `sdk/` (MIT) +
`docs/carplay-fullscreen/`; the `d11` cell "x119/OpenIHU (README)" is superseded
by the same change; `d8` unchanged. Additionally, sls13n/sensus-ihu adds public
WinCE-7-ARM **utility** EXEs (CopyFile, ProcessRunner, Reg, certce), so the
"only public WinCE-7-ARM" baseline note above now holds for the **application**
corpus only. See `docs/updates/research-community-opensource-repos.md`.

## Changed since the 2026-12-17 baseline

1. **openihu.com redesigned** — from "kit list + Join the Discord" to: full-screen
   CarPlay + phone-maps-on-DIM reported DONE, "SPA **and CMA** platform cars",
   explicit disambiguation from the commercial product (ihudeployment.com) —
   "separate commercial venture … we can't help with it" — and "Discord currently
   closed, no invite link". The kit list (generic security codes, SBL, complete
   VBF reload files IHU+OS, internal-drive image, EXEs incl. Android Auto &
   CarPlay, eng-mode docs) is restated verbatim. **[PROVEN]** (`openihu_com_now.html`)
2. **x119/OpenIHU**: new commit 2026-12-11, but the file is still the same 59-byte
   README; 1 fork (achilleswu); 0 releases; no wiki. **[PROVEN]** (`gh_*` d2 files)
3. **A Discord invite leaked into the wild** (swedespeed 711762, Nov 2026:
   `discord.gg/BFtwZuTAj`) — **expired** per the Discord API. The gate is
   nominally openable but the one public invite is dead. **[PROVEN]** (d3)
4. **Delivery side: unchanged.** Sensus Update SPA appPkg manifest byte-identical →
   still v1.3.2; map release still 1560 on the probed EU regions; NEW: 11 further
   slugs confirmed live (3 downloaded + 8 HEAD-200), japan uses a different
   package scheme (`SPA_JP`, version `26w46`). **[PROVEN]** (d5–d7)
5. **Hardware-spec layer appeared (objective 4)** — none of this existed in the
   baseline: Volvo DoC page + PDFs (h1/h2), swedespeed 677453 (h7), drive2 swap
   article (h6). AAOS-era rows (FCC, IHU 4.0/4.2 upgrades) dropped per owner
   scope decision. **[PROVEN/CLAIM as graded]**
6. **sls13n/sensus-sdk: no new commits** (remote HEAD = local clone HEAD).
   **[PROVEN NEGATIVE]** (d8)
7. **930680849/volvo-sensus-firmware**: wiki flag now ON but the wiki is empty;
   repo still README-only. **[PROVEN]** (d9)
8. **r/CarHacking SPA thread fully recovered** (pullpush.io) — confirms an owner
   HAS pulled an SPA HDD image via SATA-password removal, with **most of the OS
   image on the on-board flash chip** (HDD carries maps/apps); the image itself
   was never posted publicly. Same thread carries a Volvo-official statement:
   stock Sensus CarPlay has no portrait-fullscreen support; AAOS conversion
   "not offered and technically unfeasible". **[PROVEN]** (c1)
9. **spaycetech 519 hardware matrix recovered** (full MyBB archive) — best public
   per-revision evidence: P/N+HW pairs with build dates, 90 GB HDD → 120/128 GB
   SSD generation change, CD-connector removal, analog→digital mic split, P/N-
   supersession swap rules, market-change-certificate flow; plus obj-2/obj-3
   mechanics (VIN↔IHU server binding, VIDA decrypt/unpack of VBFs, clone
   password-protected behind paid unlock software). **[PROVEN]** (c2)
10. **v-spa.net forum shut down** — manifesto page remains: VIDA [Crypt] log
    redaction (seed/key + VBF decryption keys no longer captured), config-match
    enforcement vs Volvo PIE servers, and the app-update lockout warning. The
    FriedrichPutrid VBF collection it hosted is dead. **[PROVEN]** (c4, c10)
11. **Commercial product (ihudeployment.com) refreshed** — named product, IHU
    3.0/3.1/3.2 support with per-generation frame-rate specs, and a NEW open
    community Discord (verified LIVE via API); still ships no files. **[PROVEN]**
    (c6)
12. **Current SPA Sensus software version 5.0.5** (rel. 2026-02-16,
    CLAIM-grade date). **[PROVEN/CLAIM]** (c11)

## NEGATIVE list (searched, absent — as of 2026-12-21)

- **No public SPA WinCE full HDD image** (unchanged; only live public full image
  remains the Sensus Connect 2016 MEGA unit, baseline b4 — different platform).
- **No IHU/OS VBF reload files, no SBL, no NK.nb0/EBOOT.nb0, no security-code
  list, no stock Android-Auto/CarPlay EXEs, no engineering-mode docs** publicly
  downloadable anywhere (OpenIHU Discord closed; GitHub README-only; Power6/OrBit
  contact-only). *(2026-12-29: the lab holds a stock IHU+OS reload pair —
  owner-supplied private share, SHA-256 matching OpenIHU's recorded stock
  hashes — contents first-hand decoded (OS = WinCE `NK_Main` kernel; app =
  FAT32 `APL/` image incl. `DiPO.exe`). The public gate is unchanged; these
  are not from the kit. See `docs/updates/vbf-ihu-install.md` §1 +
  `docs/updates/research-community-opensource-repos.md`.)*
- **No newer Sensus Update SPA than v1.3.2** — appPkg manifest byte-identical
  (PROVEN, d5).
- **No stock EXE blobs on GitHub**: code search `HDbugif.exe` / `SensusCompressed.exe` /
  `MelcoMapUpdateMain_SPA` / `serviced.exe volvo` = 0 hits; `QtArbiter` only in
  sls13n docs; no gists carrying IHU binaries (method limit: no gist-search API —
  code search is the proxy).
- **No new IHU-content repos** across 13 repo-search queries (d11).
- **archive.org: 0 hits** on all 4 new queries (d12).
- **No public CPU/RAM numbers for the WinCE IHU revisions** (NR-0V/NR-1V) — the
  spaycetech 519 matrix (c2) adds P/N+HW pairs, build dates, and storage TYPE
  (90 GB HDD → 120/128 GB SSD across generations) but no CPU/RAM figures; no
  official P/N↔model-year table (community-grade lists only, h6/h7/c2).
- **Local TJs carry no hardware specs** (h10).
- **VOL On Demand / Download Center**: no public SPA system-software page reached —
  volvoondemand.volvocars.com DNS-dead, volvocars.com Akamai-403 headless (v1).
- **mhhauto**: no new SPA dump/VBF/SBL leads (v2, c12 — hard Cloudflare wall on
  curl/jina/browser; snippet-grade thread leads only; attachments login-gated).
- **No files were ever posted in the r/CarHacking SPA thread** despite the
  confirmed HDD-image pull (c1) — the image stays with its owner (TechInTheCloud).
- **v-spa.net community collections are dead** (forum shut down; the
  FriedrichPutrid VBF collection and the @x119 material referenced there are no
  longer publicly reachable) (c4, c10).
- **Reddit thread bodies walled** (d4): interstitial + dead pullpush/redlib;
  snippet-grade only.

## Practical implications

- The **system-side gates did not move**: a car session (or OpenIHU reopening /
  Power6 contact) is still the only path to the full HDD image, VBF reload files,
  SBL, codes, stock EXEs and eng-mode docs. The delivery side remains fully open
  and unchanged.
- **A human lever appeared**: TechInTheCloud (r/CarHacking uu00hd) pulled an SPA
  HDD image in 2023 and holds "most of the OS image" from the on-board flash —
  the image was never posted, but the owner is identifiable via the thread.
  Contact routes now: TechInTheCloud (image), Power6/OrBit (extracted HDD +
  system files, contact/PM), OpenIHU Discord reopen.
- **Objective 4 can be advanced without the car** from public sources: the
  revision mapping (IHU 3.x WinCE ↔ NR-0V/NR-1V Mitsubishi) + community WinCE PNs
  are now citable; what remains uniquely ours is the per-revision CPU/RAM/storage
  matrix — a dump (board revision labels, RAM chips, storage type) and the stock
  EXEs' version strings would close it.
- If the OpenIHU Discord reopens (site promises "when it reopens, we'll say so on
  this page"), re-check openihu.com first; the leaked invite pattern suggests
  invites circulate via swedespeed/reddit before the site announces them.

## Source index

All sources under `artifacts/research/ihu-dumps-executables-spa/` (160 files:
113 official-channel + 48 community/forum under `forums/`).
Key ones: `openihu_com_now.html/.txt`, `gh_*` (repo/commit/tree/code/search JSON,
28 files), `su_spa_{spain-portugal,germany,japan}.exe` +
`su_spa_slug_probe_summary.txt`, `manifest_appPkg_now.xml`,
`manifest_probe_*_{spain-portugal,germany,japan}.xml`,
`swedespeed_711762_openihu_full.md`, `swedespeed_677453_part_numbers_full.md`,
`discord_api_invite_BFtwZuTAj.json`, `discordgg_BFtwZuTAj_status.txt`,
`reddit_snippets_wall.md`, `reddit_1x79ga8_*` (wall evidence),
`drive2_600252810612705764_ihu_upgrade.md`, `volvocars_dock_page_extract.md`,
`doc_{NR-0V_002_IHU_3.2_Melco_MY2020plus,NR-0V_2021,NR-0V_2023,NR-1V_RQZY4-0064}.pdf/.png/.txt`,
`wayback_cdx_openihu_now.txt`, `volvo_official_page_probes.txt`,
`archive_search_*.json` (4 new queries), `wiki_930680849_page.html`.
Community pass (`forums/`, 48 files): `pullpush_uu00hd_{submission,comments}.json`
+ `reddit_carhacking_uu00hd_spa_infotainment.json` (r/CarHacking full text),
`spaycetech_519_*_archive.html` (5 pages), `spaycetech_96_archive.html`,
`spaycetech_460_aud_vbf*.html`, `spaycetech_364_hcmr_sbl_vbf.html`,
`vspa_net_home.html` + `vspa_forum.html`,
`volvoforums_5046252_iam21_diy.txt`, `ihudeployment_com_2026-12.html` +
`discord_invite_ZFRkKAFgj7.json`, `discord_invite_{BFtwZuTAj,yMfWWQyTa}.json`,
`pullpush_{1v4maaz_comments,volvo_recent}.json`,
`mhhauto_*`, `mega_status_1gBzQKIJ.txt`,
`wayback_swedespeed_640384.html/.txt`, `openihu_com_2026-12.html`,
`gh_{repo_x119_2026-12,search_volvo_sensus_2026-12}.json`.
AAOS/iCUP-era sources (out of scope for this doc per owner decision 2026-12-21;
retained under artifacts/ for a later pass): `swedespeed_703300_aaos_snapdragon_full.md`,
`fcc_oet_search_LtqIHU4.md`, `TJ37342.1.0_MC-11021916-0001.pdf/.txt`,
`doc_IHU-4-0_red.pdf/.png/.txt`, `tj_37480_1_0_ihu_42.pdf/.txt`,
`pullpush_{snapdragon_ihu,1pi3603_comments,volvoc40_505}.json`,
`vstore_snapdragon_volvo.html`.
