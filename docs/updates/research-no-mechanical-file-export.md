# Research — file/log export from the Sensus IHU WITHOUT mechanical intervention

Date: 2026-12-17 · Scope: every way to dump/export files and logs from a Volvo Sensus IHU
(SPA platform, WinCE 7 / Qt 5.1.1 Sensus infotainment — XC90 II, S90, V90, V60 II, XC60 II,
XC40, ~2016-2021) with **no fuse pulls, no 12V disconnects, no panel removal, no soldering**.
Normal-use actions (ignition on, UI buttons, USB stick insert, WiFi join, plugging in a
dealer/diagnostic tool at the OBD-II port) are in scope; wrench-level work is not.

Target car: **our car (PHEV, engine SPA engine, Volvo type 225)** —
WinCE-based Sensus Connect, NOT Android Automotive (proof in §0).

Companion docs: `docs/updates/ihu-inplace-access.md` (measured network facts),
`docs/updates/ihu-file-export-design.md` (access ladder R1-R4),
`docs/apps/sensus-app-sdk.md` (app contract + telnet/SMB recipe),
`docs/updates/capture-analysis.md` (unit fingerprints). This doc adds the **source-backed
inventory of export paths** and the new Volvo-documented paths found 2026-12-17.

**Grading:** PROVEN = documented in a primary source and corroborated (or measured by us).
INFERRED = strong support, gap stated. OPEN = claim exists but untested/undocumented for our
unit. NEGATIVE = we measured absence.

**Sources:** every source fetched 2026-12-17 is saved under
`artifacts/research/no-mechanical-export/` (subdirs `nhtsa/`, `volvo/`, `community/`).
Citations below use those relative paths plus the original URL.

---

## 0. Platform determination — our car is WinCE Sensus, not Android Automotive

| Evidence | Source | Grade |
|---|---|---|
| OrBit (third-party SPA/CMA config tool) model table lists **Sensus (WinCE): "2019-2022 S60, V60, V60CC"** and **Android (AAOS): "2023-2027 XC90, S60, V60, V60CC"** — a our car falls in the WinCE row | `community/swedespeed-snippets.md` ← https://www.spaycetech.com/orbit-faq/ | PROVEN (tool vendor's own matrix) |
| "SPA platform from 2016 to 2022 with sensus infotainment, cem pin is required, 2022 onwards with Android infotainment requires CEM and VGM pin" | `community/svdns-import-volvo.html` ← https://svdns.info/2023/08/27/so-youve-bought-an-import-volvo/ | PROVEN (quoted) |
| Volvo TJ 31602.9.5 (2022-09-06): "**This TJ does NOT apply to vehicles with Google built-in infotainment**" — i.e. the Sensus-WinCE log-export procedure excludes AAOS cars | `nhtsa/MC-10225095-9999.pdf` ← https://static.nhtsa.gov/odi/tsbs/2022/MC-10225095-9999.pdf | PROVEN (primary) |
| Volvo's official type-code table: **V60 (SPA) = type 225, model years 2019-** | `community/volvotechinfo-vida-tool-table.txt` ← https://www.volvotechinfo.com/vida | PROVEN (Volvo) |
| MY20 V60 Owner's Manual (TP30527, en-US): App view contains Apple CarPlay + Android Auto + **Download Center** (the WinCE-era in-car app store; AAOS cars ship "Google built-in" with Play Store instead); no Google services anywhere in the manual | `volvo/V60_OwnersManual_MY20_en-US.pdf` ← https://ldgsvccassets.blob.core.windows.net/pdfs/19w46/V60_OwnersManual_MY20_en-US_TP30527/V60_OwnersManual_MY20_en-US_TP30527.pdf | PROVEN (primary) |
| Volvo owners-forum software-release note (Mar 2021): Sensus updates for "XC60/XC90, S90/V90, S60/V60 from model year 2019 onwards. XC40 from model year late 2018 onwards" — WinCE Sensus still being updated into 2021 for our platform | `community/vf-304513-sensus-sw-mar2021.txt` ← https://www.volvoforums.org.uk/forum/technical-topics/s60-v60-18-xc60-17-s90-v90-16-xc90-15-general/304513-new-sensus-software-march-2021 | PROVEN (quoted) |
| Measured on the unit: WinCE 7 / Qt 5.1.1 process set (`NK.EXE`, `QtArbiter.exe`, `HMImanager.exe`, `Navi.exe`, …) | `docs/apps/sensus-app-sdk.md` §1.1 (local AMI dump) | PROVEN (measured) |

Consequence: every WinCE-Sensus path below applies to our car; AAOS-only features
(Google built-in, adb, Play Store) do not.

---

## 1. Path inventory (summary table)

| # | Path | Yields | Trigger | Mechanical needed | Applies to our car (type 225) | Grade |
|---|---|---|---|---|---|---|
| P1 | **EEL stick boot capture** (TJ 32044) | Screenshots + logs → `ScreenShots_log/019_<ts>/` on the stick | FAT32/exFAT stick + root folder `EEL_EXPORT`, stick in port **without** white rectangle, IHU boot | Documented trigger pulls fuse CF53; **fuse-free boot triggers available** (see §2) | Same SPA Sensus family; trigger on a healthy unit untested | Procedure PROVEN; trigger OPEN on our unit |
| P2 | **UI button combo** (hold rewind+fast-forward ~5 s) | Screenshots + logs → **HDD** (not USB) | Hold both `◀◁`+`▶▶` media buttons ~5 s → "Start writing Screen shots / Log" → ~15 s → "Screen shots / Log written to HDD" | **None** | Buttons exist per the manual; combo untested on our car; proven on MY2019 XC40 (same WinCE Sensus family) | XC40 PROVEN (owner report); our car INFERRED |
| P3 | **VIDA "IHU Export Log Files" diagnostic sequence** (TJ 31602 / TJ 31295.1.9) | Reset/Snapshot logs → `extracted_logs/` folder on a USB stick | VIDA subscription + VOE adapter at OBD-II port → Components → Diagnostic Sequences → IHU export log files → select Reset → USB stick in car | **None** (OBD-II plug-in only) | Type 225 listed in TJ 31602.9.5 vehicle table; MY2018+ per TJ 31295.1.9 | PROVEN (primary, latest revision 2022-09) |
| P4 | **Engineering mode** (P3: via VDASH; SPA: via VDASH + CEM PIN) | Config/settings menus (region, market, DVD, system reset); file browser NOT documented | P3: VDASH → IHU → "Start Engineering Mode"; SPA: same via VDASH (software-only activation undocumented) | None (OBD tool plug-in) | Exists on SPA per d5t5 video; activation method for our car unconfirmed | Existence PROVEN (P3) / INFERRED (SPA); software-only activation OPEN |
| P5 | **Telnet :23 + SMB share over WiFi** (sensus-sdk recipe) | Any file on `\HDD3` (mapped as `Z:`), process control via `shell.exe -c` | Laptop joins car WiFi (or our AP); `net use <ip> share /USER:admin`; telnet :23 | None | Recipe proven on a third party's unit; **our unit is TCP-silent inbound (measured)** — enablement step missing | Recipe PROVEN (by use); our unit BLOCKED (measured); enablement OPEN |
| P6 | **sensus-sdk sideload stick** (`SENSUS_APP/`) | Runs our own app on the unit ⇒ app could copy ANY files (incl. logs) to a USB stick | FAT32/exFAT stick with `SENSUS_APP/` layout written by `tools/sensus_sdk.py usb` | None | Stick contract proven; production shell's reaction to `SENSUS_APP/` untested | Contract PROVEN; acceptance OPEN |
| P7 | **Generic UI "export to USB"** | — | — | — | **Not documented** — MY20 manual has no log/profile export entry; Download Center is inbound-only; P3-era profile import/export vanished after the 2017 update | NEGATIVE (manual silence + forum) |
| P8 | **OBD-II direct file access** | Only via P3 (VIDA sequence). OrBit: DTCs/config/flash, no file dump documented | VOE adapter at OBD-II | None | Yes (VDS protocol, SPA) | PROVEN for VIDA sequence; OrBit file dump NEGATIVE/OPEN |
| P9 | **USB cable host-to-host (laptop ↔ IHU)** | — | Fem-to-fem USB cable | None | Measured: nothing enumerated (no device-mode RNDIS/ActiveSync) | NEGATIVE (measured, variant D) |
| P10 | **OpenIHU artifacts** | Full HDD image, SBL, VBF reloads, security codes, eng-mode docs | Contact via their Discord (gated) | None | Claimed for SPA IHU | CLAIM (site statement, not fetched artifacts) |
| P11 | **VIDA session log on the laptop** | Diagnostic-session log `C:\users\<user>\VIDA\Prod\LOG\Diagnostics\<VIN>.txt` (also the CEM-PIN retrieval artifact) | Any VIDA session (config test 31654141 etc.) | None | Yes | PROVEN (forum recipe, twice-corroborated) — laptop-side log, not IHU files |
| P12 | **Total Upgrade (TJ 31543) via VIDA** | Writes software (flash), does not read files out | VIDA + VOE | None | Yes | PROVEN (write path); last resort |

---

## 2. P1 — EEL stick boot capture (TJ 32044) — the documented Volvo primitive

**Source (primary):** TJ 32044.4.0 / 4.1 "IHU, no communication, blank center display",
attachment "TJ_Instruction_32044_SPA_IHU_Log — Taking Sensus IHU log files with a USB Memory
Stick". NHTSA MC-10167877 (4.0, 2017-02-01) and MC-10167888 (4.1, 2017-02-13); saved at
`nhtsa/MC-10167877-9999.pdf`, `nhtsa/MC-10167888-9999.pdf`
(https://static.nhtsa.gov/odi/tsbs/2017/MC-10167877-9999.pdf,
…/MC-10167888-9999.pdf). Earlier local copy: `artifacts/research/TJ32044_MC-10167888.pdf`.

**Verbatim procedure (from the attachment):**
1. Format a USB stick FAT32 or exFAT on a PC.
2. Create a folder **`EEL_EXPORT`** on the stick's root directory.
3. Insert the stick in the vehicle's USB port — "**the one without the white rectangle**" if
   two ports.
4. With the IHU recovered (TJ text: insert stick while IHU offline, then "Pull fuse CF53 and
   insert it again after 30 seconds"), a pop-up appears on the CCD: **"Start writing Screen
   shots/Log"**; ~45 s later a second pop-up: **"Screen shots/Log written to USB mass
   storage"**.
5. The stick now contains **`ScreenShots_log/019_<YYYYMMDDhhmmss>/…`** (folder name = capture
   timestamp). Zip and attach to a TIE vehicle report.

**Affected vehicles per the TJ:** XC90 2016-, S90/V90CC 2017- (MY2016-17 SPA). Our car
(type 225) is outside the TJ's table but inside the same Sensus-Connect WinCE family — and the
same capture feature surfaces on later units via the button combo (P2), which writes to the
HDD instead of the stick. **Grade: procedure PROVEN; applicability to our car INFERRED; the
fuse-free trigger is the open question.**

**Fuse-free trigger ladder (owner constraint: no fuse pulls — decision 2026-12-17, recorded
in `docs/updates/ihu-file-export-design.md` §6-D1):**
- (1) ignition on / normal wake with the stick already inserted — this unit has produced full
  boots without ever pulling a fuse (measured 2026-12-15, `docs/updates/ihu-inplace-access.md`
  mDNS note);
- (2) lock → ~30 min deep sleep → unlock + open door (forced reboot);
- (3) last resort: 12V negative-terminal disconnect ~30 s (still "no disassembly").
Decisive observable: `ScreenShots_log/019_<ts>/` appears on the stick, or the two pop-ups.

**What it yields / open questions:** screenshots + log bundle (contents unknown — does the
walk cover `\HDD3\Qt\0x*\app\`, `\Temp\*.log`, config/registry? Is the walk config-driven?).
That RE question decides whether the same code path can be extended to an arbitrary file dump
(see `ihu-file-export-design.md` §3 mechanism (b)).

**Mechanical:** the documented trigger uses fuse CF53 (= fuse 36002-3); the procedure itself
(stick + port) needs none. Fuse-free triggers above avoid it.

---

## 3. P2 — UI button combo: hold rewind + fast-forward → "written to HDD"

**Source (owner report):** Japanese minkara blog by "ゆきおやじ" (2021-03-27), XC40 (purchased
~2 years prior ⇒ MY2019, WinCE Sensus Connect):
https://minkara.carview.co.jp/userid/3154705/blog/44964860/ — saved as
`community/minkara-xc40-log-combo.txt` (fetched via r.jina.ai; the page is EEA/UK-geo-blocked
for direct fetch — the saved `.html` is the Yahoo notice page, the `.txt` is the article).

**Verbatim (translated):** the dealer told the owner to capture state/logs when symptoms occur
and send them to Sweden. Procedure: "when the symptom occurs, press both the **'|◁◁'** and
**'▷▷|'** buttons at the bottom of the screen for about **5 seconds** → **'Start writing Screen
shots / Log'** appears — release then. After about **15 seconds** → **'Screen shots / Log
written to HDD'** and the data is saved." The author adds: "Unconfirmed, but I think current
Sensus can save with the same procedure."

**Corroboration of the button hardware on our car:** the MY20 V60 Owner's Manual media section
says "Rewinding/fast-forwarding — tap the time axis in the center display and drag it
sideways, or **press and hold** [◀◁] **or** [▶▶] **below the center display** or on the
right-side steering wheel keypad" (`volvo/V60_manual_MY20.txt`, AUDIO/MEDIA section, p. 465-466
region). So the physical rewind/fast-forward buttons below the display exist on the our car.

**Assessment for our car:**
- Platform match: the report is a **CMA/XC40 MY2019** unit — same Sensus Connect WinCE
  software family as our car (OrBit matrix: XC40 2019-2022 = Sensus; V60 2019-2022 =
  Sensus). Same HMI generation, same "Screen shots/Log" strings as TJ 32044's pop-ups.
- Trigger: hold both physical media buttons ~5 s, no stick, no fuse, no menu navigation —
  works while the symptom is on screen. **Fuse-free AND stick-free.**
- Destination: **HDD, not USB** — retrieval still needs a file path (P3/P5/P6, or a follow-up
  EEL capture; whether an HDD-resident capture can be exported later is OPEN).
- Grade: **PROVEN on MY2019 XC40** (single owner report, first-party blog, exact strings match
  TJ 32044's capture feature); **INFERRED for our car** (buttons documented on our car;
  combo untested there; author himself marks "current Sensus" unconfirmed). No V60/XC90/S90
  owner report of the combo found in this research round (searched; only the minkara report).
- CHEAPEST FIRST TEST: zero cost, zero risk — try it the next time the unit misbehaves
  (or any time, to see whether the pop-ups appear at all).

---

## 4. P3 — VIDA "IHU Export Log Files" (TJ 31602 lineage + TJ 31295.1.9) — NEW, covers our car

**Sources (primary, full lineage saved under `nhtsa/`):**
- TJ 31602.9.2 — MC-10158662 (2019-02-26): first appearance of the VIDA sequence.
  https://static.nhtsa.gov/odi/tsbs/2019/MC-10158662-9999.pdf → `nhtsa/MC-10158662-9999.pdf`
- TJ 31602.9.3 — MC-10165239 (2019-05-24) → `nhtsa/MC-10165239-9999.pdf`
- TJ 31602.9.4 — MC-10170150 (2019-11-26) → `nhtsa/MC-10170150-9999.pdf`
- **TJ 31602.9.5 — MC-10225095 (2022-09-06, latest)** → `nhtsa/MC-10225095-9999.pdf`
- TJ 31295.1.9 — MC-10209527 (supersedes TJ 31295 of 2017-10-05) → `nhtsa/MC-10209527-9999.pdf`
- Commercial corroboration: elinehub VIDA-remote article → `community/elinehub-vida-remote.txt`.

**Verbatim procedure (TJ 31602.9.5 + TJ 31295.1.9):**
- "A Diagnostic Sequence named **IHU Export Log Files** can be found in VIDA under Diagnostic
  Sequences for the IHU in the Diagnostics section." (TJ 31295.1.9: "Components → Diagnostic
  Sequences → IHU export log files")
- "Running the diagnostic sequence will give you the option of extracting **Snapshot, Reset,
  or All** log files to a USB flash drive." (TJ 31295.1.9: "install a blank USB flash drive to
  the car's USB port (**use the port without the white box** if there are two) and select
  Continue… If there are reset logs stored on the IHU they will be transferred to the USB
  drive.")
- "If any logs were extracted, they will show up in a folder called **`extracted_logs`** on the
  USB drive… folder names should look similar to this: **`028_20190207140616_R`**" — one
  folder per reset event; "R" suffix = Reset logs.
- "Selecting 'All' will extract a large number of files from the IHU and will result in
  excessive file size…" (use only when directed).
- Post-sequence: "the CCD may be blank. At this point turn off the ignition and remove the
  USB. The CCD should come back on at the next ignition cycle." (TJ 31295.1.9: "disconnect
  VIDA, close and lock the car for 3+ minutes to allow the IHU to shut down.")
- TJ 31602.9.5 scope: "**does NOT apply to vehicles with Google built-in infotainment**"
  (⇒ WinCE Sensus only — our car); vehicle table includes **type 225 (V60, 2019-9999, struct
  201817-999952)** plus 224/227 (S60/V60CC), 234/235/236/238 (S90/V90 family), 246 (XC60),
  256 (XC90), 536 (XC40/CMA) — i.e. the whole SPA/CMA Sensus fleet.

**Access route (no mechanical work):** OBD-II port (under the dash, plug-in only) →
**VOE adapter** (Volvo OBD-to-Ethernet; SPA/CMA are "VDS protocol" vehicles — VOE "strongly
recommended", `community/vida-subscription-evidence.md` ← Volvo 323EN05) → laptop Ethernet/USB →
VIDA client + subscription → USB stick for the output.

**Availability for an NL private owner:**
- VIDA subscriptions: TIS (tis.volvocars.biz) — independent-workshop accounts, "available in
  37 markets worldwide" (`community/tis-independent.html`); packages from 1 hour to 365 days;
  communication tools sold separately (`community/vida-subscription-evidence.md`).
- NA owner route (Volvo Car Bookstore, 3-day sub ~$84-100) is "ONLY for use in North America
  for North American market cars" (`community/volvotechinfo-vida-tool-table.txt`); swedespeed
  buyers report residential-address approval friction (`community/swedespeed-snippets.md`).
- EU private owners: independent-workshop (company) account, or dealer visit, or remote
  services (elinehub). OPEN: whether a private EU owner can hold a TIS account.
- CEM-PIN side benefit: running VIDA's Configuration Test (31654141) writes a laptop log
  `C:\users\<user>\VIDA\Prod\LOG\Diagnostics\<VIN>.txt` which D5T5/OrBit PIN services consume
  (`community/swedespeed-snippets.md`) — the same VIDA session doubles as the P4/P5 enablement
  key source.

**What it yields / limits:** reset + snapshot logs (crash/reset dumps), folder-per-event on the
USB stick. It is a **log export sequence, not a file browser** — arbitrary `\HDD3` tree export
via this sequence is not documented (OPEN). Still: it is the only Volvo-documented,
fuse-free, tool-driven file-out that explicitly covers type 225 in 2022.

**Grade: PROVEN** (primary TJs, latest revision 2022-09-06, explicit type-225 coverage,
commercial corroboration). Mechanical: none.

---

## 5. P4 — Engineering mode (SPA)

**Sources:**
- d5t5 "IHU Engineering Mode — Change Region Settings P3" → `community/d5t5-engmode-p3.html`
  ← https://d5t5.com/article/volvo-engineering-mode-change-region — P3-era procedure via the
  paid **VDASH** tool: connect VDASH → open the IHU unit ("IHU button") → **"Start Engineering
  Mode"** → ~10 s a text menu appears on the CCD, navigated with climate-console buttons
  (2/6/8/4, OK/EXIT). Menus: 7 HW settings → 7.3 Market/DVD; 3.26 "install a map of a
  different data region"; 9 System reset → reboot; lock car 5 min. **No file browser or shell
  in this menu set.**
- d5t5 "Volvo Market Settings and GPS Activation" (SPA/CMA/P3) → `community/d5t5-market-settings.html`
  ← https://d5t5.com/article/how-to-change-market-settings — "In the video, I also started the
  **Engineering Mode in the IHU**" via VDASH; CEM PIN decode required for the CEM config
  changes. ⇒ Engineering mode exists and is reachable on SPA/CMA through VDASH.
- svdns.info (saved) — P3: "you have used Vdash or P3tool to **enable engineering mode on the
  IHU** then change the region to EU"; SPA 2016-2022 Sensus: "cem pin is required".
- Prior lab research: `docs/updates/research-openihu-engmode.md` — OpenIHU claims
  "Documentation — Including how to activate engineering mode" (Discord-gated); sensus-sdk
  examples ship `EngineeringEnglish.qm` (engineering-mode language resource ⇒ platform supports
  an eng-mode app-UI state). openihu.com front page re-fetched 2026-12-17 →
  `community/openihu-com-home-2026.html` (same claim set; no public docs).
- Software-only activation: **not documented**. digital-kaos thread "VOLVO s60 2016 SENSUS
  SERVICE HIDDEN MENU" (OP asks for a code like "#* POWER FAST *#") is login-walled —
  `community/digital-kaos-sensus-hidden-menu.txt` (guest view, no answer). swedespeed 2018:
  "There is no such trick on the SPA cars that I know of yet" (`community/swedespeed-snippets.md`).

**Assessment:** Engineering mode is a real, owner-reachable state on this platform family
(PROVEN on P3 via VDASH; INFERRED on SPA via d5t5 video + language resource). On SPA the
activation is **tool-mediated (VDASH over OBD)**, not a known button gesture. What it exposes:
settings/config menus — **no documented file browser or shell**, so it does not by itself
yield files; its value is (a) region/market/DVD config, (b) possibly unblocking the network
services of P5 (OPEN — probe telnet/SMB after any eng-mode step), (c) OpenIHU claims an
eng-mode doc exists (CLAIM).

**Grade:** existence PROVEN (P3) / INFERRED (SPA); software-only activation OPEN; file exposure
OPEN (do not assume a file browser).

---

## 6. P5 — Telnet :23 + SMB share over WiFi (sensus-sdk recipe)

**Sources:**
- Recovered operator script `Invoke-CeAppDeploy.ps1` (sls13n): telnet to **192.168.10.127:23**,
  `net use <ip> share /USER:admin /TYPE:ALL`, mapped **`Z:` = `\HDD3`**, e.g.
  `Z:\HDD3\Qt\0x00000017\data\Version.log`; process control `shell.exe -c gi proc` /
  `shell.exe -c kp <slot>` / `shell.exe -c start <exe>`; plain file copy + MD5 verify.
  Saved: `community/Invoke-CeAppDeploy.ps1` (copy of `artifacts/recovered/Invoke-CeAppDeploy.ps1`).
- sensus-sdk repo (sls13n/sensus-sdk): app contract + examples; no enablement doc
  (`community/sensus-sdk-github-api.json`, `community/sensus-sdk-tree.json`,
  `community/sensus-sdk-helloworld-README.md` — deployment layout `\HDD3\Qt\0x0000007B\{app,data}`).
- Measured on OUR unit (local docs `docs/updates/ihu-inplace-access.md` Q1 passes,
  `docs/updates/capture-analysis.md`):
  - Joining the car's own WiFi works (lease `192.168.55.11/28`, router `.1`) — PROVEN.
  - Inbound TCP to the unit: **silent across 1-65535** (no RST, no reply), generic UDP silent;
    from both the car's network and our own AP (unit joins our AP at `10.42.0.161`) — PROVEN negative.
  - Outbound TCP from the unit PROVEN (dials `52.18.243.11:443`, `46.51.166.40:8883`); the unit
    never dialled `10.42.0.1` (our AP) over TCP — dialling our AP inferred, untested.
  - Firewall vs unbound-listener indistinguishable from the wire — OPEN.

**Assessment:** the recipe is PROVEN by use on a third party's production SPA unit (their
enablement path undocumented — probably the IHU's own network/Hotspot, hypothesis only). On our
unit the network join is solved but the services are dark: **the missing piece is an
enablement step** (engineering-mode flip? OpenIHU doc? a config bit via VIDA/OrBit?). No
mechanical work on any variant. The car's "Vehicle Wi-Fi Hotspot" is a normal-use UI feature
(MY20 manual pp. 488-490 region; MY16 Sensus manual "Car Wi-Fi hotspot" p. 71 —
`volvo/MY16_sensus.txt`), so the join position is owner-reachable without tools.

**Grade:** recipe PROVEN (by use); our unit BLOCKED (measured); enablement OPEN.

---

## 7. P6 — sensus-sdk sideload stick (`SENSUS_APP/`) — push path that unlocks generic export

**Sources:** `docs/apps/sensus-app-sdk.md` §5.2; `tools/sensus_sdk.py usb`;
`community/sensus-sdk-helloworld-README.md` (deployed layout `\HDD3\Qt\0x0000007B\{app,data}`,
logs at `\Temp\HelloWorld.log`); stick contract: FAT32/exFAT/NTFS accepted
(`docs/updates/ihu-usb-contract.md`; TJ 32044 stick prep; bwesterb/volvo-sensus16-maps
`stick.go` writes FAT32 only).

**Status:** the stick's mount contract is PROVEN (EEL capture writes to it). What the
production shell does with a `SENSUS_APP/` folder is **OPEN** (`docs/updates/ihu-usb-contract.md`
§1 row 4). sls13n ran their example EXEs on real hardware **over their telnet/SMB path**, not
via USB acceptance — so USB sideload acceptance is untested.

**Why it matters for export:** if the shell picks up `SENSUS_APP/`, our own app runs on the
unit and can copy ANY readable files (`\HDD3\Qt\0x*\app\`, `\Temp\*.log`, config) to a USB
stick — a generic, fuse-free, tool-free file export with no enablement. This is rung R2 of
`docs/updates/ihu-file-export-design.md`; the decisive test is one stick + one boot.

**Grade:** contract PROVEN; acceptance OPEN; resulting export capability INFERRED.

---

## 8. P7 — Generic UI export / Download Center / profiles — NEGATIVE

- **MY20 V60 Owner's Manual** (`volvo/V60_OwnersManual_MY20_en-US.pdf/.txt`): no "export
  logs/screenshots to USB" entry anywhere (grep: zero hits for screen-shot/log-export terms);
  Top view → Settings → System → **System Information** exists (identification only);
  **Download Center** (pp. 559-560) = inbound only (search/install system software, map data,
  app download/update/delete; auto-update toggle under Settings → System → Download Center).
- **Profile import/export via USB**: existed on older Sensus and disappeared after the 2017
  update — volvoforums thread 257650 "New Sensus & import/export profiles from USB"
  (https://www.volvoforums.org.uk/forum/technical-topics/s60-v60-11-18-xc60-09-17-general/257650-new-sensus-import-export-profiles-from-usb, search snippet 2026-12-17: "Since the Sensus
  update a couple of weeks ago, the Export & Import options are not on the menu at all").
  Not present in the MY20 manual ⇒ N/A for our car.
- **Map update via USB** = inbound (TJ 31762 IAM2.1 P3-era lineage saved:
  `nhtsa/MC-10192877-9999.pdf`, `nhtsa/MC-10127320-9999.pdf`; SPA USB map updates per
  swedespeed sticky). Not an export.
- **Volvo Cars app driving journal CSV/Excel export** (swedespeed snippet, AAOS-era thread
  666614): cloud-side trip data export, not IHU filesystem files — adjacent only.
- **"Sending vehicle information to the workshop"** (MY20 manual p. 562): cloud service-request
  data, no user-facing file download.

**Grade: NEGATIVE** — no generic owner-facing "copy logs to USB" UI documented on WinCE Sensus.

---

## 9. P8/P9 — OBD-II direct and USB-cable host-to-host

- **OBD-II:** the only documented file-out through the diagnostic port is the P3 VIDA
  sequence (§4). **OrBit** (spaycetech.com, saved snippets `community/swedespeed-snippets.md`
  ← https://www.spaycetech.com/orbit-faq/ + https://spaycetech.ukit.me/): third-party Windows
  tool for SPA/CMA DoIP cars over a VOE adapter at the OBD port; capabilities = "Basic
  diagnostics and status information; Change configuration and settings; Restore to factory;
  service, calibrations and adaptations; program key fobs; Flash ECU software" — **no
  documented IHU file dump**; config changes need the CEM PIN (retrieval service $125 or DIY
  cracking from captured VIDA info). Supports "2019-2022 S60, V60, V60CC" Sensus — our car.
  VIDA session logs land on the laptop (`C:\users\<user>\VIDA\Prod\LOG\Diagnostics\<VIN>.txt`,
  P11) — diagnostic logs, not IHU files.
- **USB cable host-to-host (fem-to-fem):** measured NEGATIVE — variant D yielded nothing on
  the laptop (no kernel descriptors, no volumes); the unit only reads FAT32/exFAT sticks and
  handles iPod/iPhone/Android via CarPlay (`docs/updates/ihu-inplace-access.md`,
  `docs/updates/ihu-usb-contract.md`). No ActiveSync/RAPI anywhere in the artifacts
  (`docs/apps/sensus-app-sdk.md` §2). ⇒ no "IHU as USB device" mass-storage mode.

---

## 10. P10 — OpenIHU (claimed artifacts, Discord-gated)

openihu.com re-fetched 2026-12-17 (`community/openihu-com-home-2026.html`; identical claim set
to the 2026-12-14 copy in `artifacts/research_sources/openihu/openihu-com-home.html`):
starting kit = "the IHU security codes (they're generic)", "SBL, so we could load software and
make changes", "Complete VBF reload files for the IHU and OS", "A copy of the HDD image:
mapping, applications, etc", "the EXEs - includes android auto and carplay", "Documentation —
Including how to activate engineering mode". No public downloads; `/story` 404s; GitHub org
search negative (`docs/updates/research-openihu-engmode.md`).
**Grade: CLAIM** — the HDD image would be a full-image precedent (121 GiB-class BPB volume per
lab notes; `HDD2` = map volume, Qt runtime on `HDD3`), but nothing is fetchable today.

---

## 11. P11/P12 — VIDA session logs and Total Upgrade

- **Total Upgrade (TJ 31543):** VIDA write-path (flash all modules incl. IHU). Saved lineage:
  original `nhtsa/MC-10110208-9999.pdf` (2016-05-09), `.4.2` `nhtsa/SB-10088666-5448.pdf`
  (2016-10-19, SPA guides incl. P5_SPA_SW_Guide), `.9.4` `nhtsa/MC-10249344-9999.pdf`
  (2023-11-30 — "Install/Update Apps in the Download Center"; "If software download fails,
  assure that the **log-file from VIDA** is included in the report"). It writes, it does not
  read files out — last resort, and it is the remedy TJ 32044/31602 point to after log capture.
- **VIDA session log on the laptop:** `C:\users\<user>\VIDA\Prod\LOG\Diagnostics\<VIN>.txt`
  (swedespeed vdash-SPA thread, saved in `community/swedespeed-snippets.md`) — the artifact D5T5
  uses to attach the CEM PIN to a VIN. A real file export (diagnostic-side), useful for the
  P4/P5 enablement hunt. PROVEN (forum recipe, operator-corroborated).

---

## 12. Negatives and dead ends found this round

- No ActiveSync/RAPI (prior, negative).
- No generic UI log/profile export on WinCE Sensus (§8, manual silence + forum).
- No public SPA in-place **full-dump** write-up outside sensus-sdk/OpenIHU: volvoforums 319217
  "Sensus post-2014 HDD backup and replacement" (Dec 2022) asks exactly the image question —
  replies give no method (`community/volvoforums-319217.txt`, guest view; OP quotes "make an
  image that I could later restore from… Any input appreciated"). The V40-club HDD-removal
  thread is P3-era ATA-locked-drive + panel removal (out of scope mechanically) —
  `docs/updates/ihu-inplace-access.md` Q4.
- Sensus version is not checkable inside Sensus; dealer sees it via VIDA
  (`community/vf-314604-sensus-version.txt`, volvoforums 314604) — relevant to the D4
  identification checkpoint: read it with VIDA or via the Settings → System → System
  Information screen (MY20 manual) instead.
- Fetch walls hit: swedespeed (HTTP 409 / JS wall — snippets only), minkara (EEA geo-block —
  r.jina.ai), digital-kaos (login wall), workshoppdfs.blob.core.windows.net (DNS fails on this
  box — snippet saved instead of PDF), volvoforums guest view partial.

---

## 13. Recommendation for the owner (no fuse pulls, ranked)

1. **P2 button combo** — free, instant, fuse-free, stick-free. Try the next time the unit
   misbehaves (or once, deliberately, to learn whether the pop-ups appear on our software).
   Writes to HDD ⇒ pair with item 2/3 for retrieval.
2. **P1 EEL stick + fuse-free boot trigger** — the only Volvo-documented path that lands files
   **directly on a stick**. Prepare a FAT32/exFAT stick with `EEL_EXPORT/` at the root; try
   ignition-on/normal wake with the stick inserted (this unit boots fuse-free), escalate to
   lock→30 min→unlock, 12V last. Contents of `ScreenShots_log/019_<ts>/` answer the "what
   does the capture walk collect?" RE question.
3. **P3 VIDA + VOE + USB (IHU Export Log Files)** — the strongest documented file-out covering
   type 225 in 2022; needs a VIDA subscription (EU route: TIS independent account or dealer/
   remote service), a VOE adapter (OBD-II plug-in, ~$100-250 class), and a USB stick. Also
   yields the CEM-PIN log for P4/P5 enablement.
4. **P6 SENSUS_APP sideload test** — one stick + one boot; if the shell accepts it, our app
   unlocks a generic any-file export (no enablement, no fuse).
5. **P4/P5 enablement hunt** — engineering mode via VDASH (config menus; probe telnet/SMB
   afterwards); OpenIHU Discord for the eng-mode doc + HDD image (CLAIM).

Open questions this inventory hands to the car: (a) does the button combo fire on our car
software? (b) does an EEL-boot capture fire on a fuse-free boot, and what does it collect?
(c) does the production shell accept `SENSUS_APP/`? (d) can a VIDA/OrBit config bit or eng-mode
step wake telnet/SMB inbound? (e) can an HDD-resident capture (P2) be exported later?

---

## 14. Source index (all saved under `artifacts/research/no-mechanical-export/`)

Tracked copies of these TJs — plus a wider set of Volvo TJs/TSBs cataloged in `tjs/README.md` — now
live in the git-tracked `tjs/` folder (commit 1c83283), pulled from NHTSA `static.nhtsa.gov/odi/tsbs/…`.
Scope pass (2026-12-17): `tjs/` is pruned to Sensus-on-SPA only (19 files; Volvo Trucks,
Android/iCUP and P2/P3 "Sensus Connect" TJs dropped — see `tjs/README.md`).

| File | Original URL | Used for |
|---|---|---|
| `nhtsa/MC-10167877-9999.pdf` | static.nhtsa.gov/odi/tsbs/2017/MC-10167877-9999.pdf | TJ 32044.4.0 (EEL stick) |
| `nhtsa/MC-10167888-9999.pdf` | static.nhtsa.gov/odi/tsbs/2017/MC-10167888-9999.pdf | TJ 32044.4.1 (EEL stick, latest) |
| `nhtsa/MC-10158662-9999.pdf` | static.nhtsa.gov/odi/tsbs/2019/MC-10158662-9999.pdf | TJ 31602.9.2 (first VIDA log export) |
| `nhtsa/MC-10165239-9999.pdf` | static.nhtsa.gov/odi/tsbs/2019/MC-10165239-9999.pdf | TJ 31602.9.3 |
| `nhtsa/MC-10170150-9999.pdf` | static.nhtsa.gov/odi/tsbs/2019/MC-10170150-9999.pdf | TJ 31602.9.4 |
| `nhtsa/MC-10225095-9999.pdf` | static.nhtsa.gov/odi/tsbs/2022/MC-10225095-9999.pdf | TJ 31602.9.5 (latest; AAOS exclusion; type table) |
| `nhtsa/MC-10209527-9999.pdf` | static.nhtsa.gov/odi/tsbs/2017/MC-10209527-9999.pdf | TJ 31295.1.9 (MY2018+ VIDA log export) |
| `nhtsa/MC-10110208-9999.pdf` | static.nhtsa.gov/odi/tsbs/2016/MC-10110208-9999.pdf | TJ 31543 orig (Total Upgrade) |
| `nhtsa/SB-10088666-5448.pdf` | static.nhtsa.gov/odi/tsbs/2016/SB-10088666-5448.pdf | TJ 31543.4.2 (SPA SW guides) |
| `nhtsa/MC-10249344-9999.pdf` | static.nhtsa.gov/odi/tsbs/2023/MC-10249344-9999.pdf | TJ 31543.9.4 (Download Center apps; VIDA log-file note) |
| `nhtsa/MC-10167955-9999.pdf` | static.nhtsa.gov/odi/tsbs/2017/MC-10167955-9999.pdf | TJ 32714.1.2 (Sensus UI changes) |
| `nhtsa/MC-10192877-9999.pdf`, `nhtsa/MC-10127320-9999.pdf` | static.nhtsa.gov/odi/tsbs/… | TJ 31762 (USB map updates, P3-era) |
| `volvo/V60_OwnersManual_MY20_en-US.pdf` (+ `.txt`) | ldgsvccassets.blob.core.windows.net/pdfs/19w46/V60_OwnersManual_MY20_en-US_TP30527/…pdf | MY20 UI: media buttons, Download Center, Wi-Fi hotspot, System Information |
| `volvo/V60_QuickGuide_MY20_en-US.pdf` | ldgsvccassets…/V60_QuickGuide_MY20_en-US_TP30586/…pdf | MY20 quick guide |
| `volvo/SensusConnectInfotainment_MY16_en-GB.pdf` (+ `MY16_sensus.txt`) | ldgsvccassets…/SensusConnectInfotainment_MY16_en-GB_tp19203.pdf | MY16 Sensus Connect UI (Car Wi-Fi hotspot) |
| `community/minkara-xc40-log-combo.txt` | minkara.carview.co.jp/userid/3154705/blog/44964860/ | P2 button-combo owner report (XC40 MY2019) |
| `community/volvoforums-319217.txt` | volvoforums.org.uk/…/319217-sensus-post-2014-hdd-backup-and-replacement | No public in-place dump method (negative) |
| `community/vf-304513-sensus-sw-mar2021.txt` | volvoforums.org.uk/…/304513-new-sensus-software-march-2021 | WinCE Sensus update list incl. S60/V60 MY2019+ |
| `community/vf-314604-sensus-version.txt` | volvoforums.org.uk/…/314604-how-to-tell-what-sensus-version-your-on | Version only via VIDA |
| `community/svdns-import-volvo.html` | svdns.info/2023/08/27/so-youve-bought-an-import-volvo/ | SPA 2016-2022 WinCE vs 2022+ Android; CEM PIN |
| `community/d5t5-engmode-p3.html` | d5t5.com/article/volvo-engineering-mode-change-region | P3 eng-mode procedure via VDASH |
| `community/d5t5-market-settings.html` | d5t5.com/article/how-to-change-market-settings | SPA/CMA eng mode via VDASH; CEM PIN |
| `community/swedespeed-snippets.md` | swedespeed.com threads 663122, 587601, 581967, 689023 + spaycetech | OrBit/VDASH/VIDA facts (bot-walled; snippets) |
| `community/vida-subscription-evidence.md` | workshoppdfs…/VIDA_VIDA_Subscription_Instructions_en_GB.pdf + tis.volvocars.biz + volvotechinfo.com/vida | VIDA subscription mechanics; VOE; type table |
| `community/elinehub-vida-remote.txt` | elinehub.com/volvo-vida-remote-programming/ | Commercial VIDA remote; VOE 9513321; sequence usage |
| `community/tis-independent.html` | tis.volvocars.biz/independent.html | VIDA store, 37 markets |
| `community/volvotechinfo-vida-tool-table.txt` | volvotechinfo.com/vida | Official model/type table (V60 = 225) |
| `community/volvo-uk-v60-twin-engine-specs.txt` | volvocars.com/uk/support/car/v60-twin-engine/… | T6 Twin Engine = B4204T46/T45 |
| `community/openihu-com-home-2026.html` | openihu.com | OpenIHU claim set (re-fetch 2026-12-17) |
| `community/sensus-sdk-github-api.json`, `sensus-sdk-tree.json`, `sensus-sdk-helloworld-README.md` | api.github.com/repos/sls13n/sensus-sdk + raw README | SDK contract; no top-level README; eng-mode .qm |
| `community/Invoke-CeAppDeploy.ps1` | (local copy of artifacts/recovered/) | telnet+SMB deploy recipe |
| `community/digital-kaos-sensus-hidden-menu.txt` | digital-kaos.co.uk/…/725279 | Hidden-menu question, login-walled (OPEN) |

Pre-existing local sources cited (not re-fetched): `artifacts/research/TJ32044_MC-10167888.pdf`,
`artifacts/research_sources/openihu/*`, `artifacts/recovered/Invoke-CeAppDeploy.ps1`,
`vendor/sensus-sdk/`, `docs/updates/ihu-inplace-access.md`, `docs/updates/capture-analysis.md`,
`docs/updates/ihu-file-export-design.md`, `docs/apps/sensus-app-sdk.md`.
