# Volvo Technical Journals (TJs)

Public Volvo service documents for **Sensus on the SPA platform** — the IHU under
reverse-engineering in this repo (WinCE 7 / Qt 5.1.1).

**Scope (owner decision, 2026-12-17): Sensus on SPA only.** Excluded: Volvo Trucks,
the P2/P3 "Sensus Connect" platform, and the Android/iCUP platform. A scope pass
dropped 20 files — 4 Volvo Trucks campaigns, 7 Android/iCUP TJs, 1 Intellisafe TJ
(not Sensus), 8 P2/P3 "Sensus Connect" TJs — recoverable from git history.

Volvo does not publish its Technical Journals openly (they live behind the dealer
VIDA / Volvo Tech portal), but they leak into **NHTSA recall/TSB filings**: when
Volvo files with NHTSA the TJ is attached as an exhibit and published as a PDF at
`static.nhtsa.gov/odi/tsbs/<year>/MC-<number>-9999.pdf`. The `MC-`/`SB-` number is
the NHTSA campaign/TSB id. Every file here was pulled that way (fallbacks:
`static.oemdtc.com/NHTSA-PDFs/…`, `dot.report/bulletins/…`) and header-verified.

They are public documents, so this folder is tracked in git (not gitignored like
`artifacts/`).

**Platform check.** Every candidate was read before inclusion. The vehicle-type
tables settle the platform split: TJ 35058.1.4 lists SPA types **224/225 = MY2019-2022**
against P3 types **234/236/238 = MY2017-2021**; TJ 36626.1.0 likewise shows 224/225/227
(MY2019+) vs 234/235/236 (MY2017+). TJs listing only P3-era codes were dropped. A few
kept TJs list both SPA and P3 codes (multi-platform guides); they stay because they
cover SPA.

## Rights and provenance

These are **Volvo Car Corporation / Volvo Car USA LLC** documents — each PDF
carries the Volvo masthead. Volvo publishes no license for them; they reach the
public via NHTSA recall/TSB filings and mirrors.

They are redistributed here **verbatim, for reference**, not as part of the
repository's original work. The MIT license covering this repository's original
code and documentation grants no rights in the TJs; Volvo retains all rights in
them.

## A. Software download / reload

The install-path question. Volvo's documented SPA software install is OTA /
Download-Center; these TJs describe the reload mechanics. No SPA-specific in-car-app
install TJ survives the scope pass (the only one, TJ 30592 "Remote Update Service",
is P3-era type 256 — dropped); the app-install path is documented in the research
docs instead.

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 31543 | MC-10110208-9999 | Software Download Guide (early; "Confirming Latest Software") | 2016-05-09 | `TJ31543_MC-10110208-9999.pdf` |
| 31543.4.2 | SB-10088666-5448 | Software Download Guide (SPA guides incl. P5_SPA_SW_Guide) | 2016-10-19 | `TJ31543.4.2_SB-10088666-5448.pdf` |
| 31543.4.3 | MC-10167895-9999 | Software Download Guide | 2017-02-24 | `TJ31543.4.3_MC-10167895-9999.pdf` |
| 31543.9.4 | MC-10249344-9999 | P5(SPA)/P6(CMA) Software Download Guide | 2023-11-30 | `TJ31543.9.4_MC-10249344-9999.pdf` |
| 37052.1.1 | MC-11009498-0001 | SPA/CMA Sensus — unable to reload/install software after CSD replacement | 2024-08-07 | `TJ37052.1.1_MC-11009498-0001.pdf` |

## B. Log export / reset / diagnostics (IHU)

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 31602.9.2 | MC-10158662-9999 | IHU resets/reboots; VIDA "IHU Export Log Files" | 2019-02-26 | `TJ31602.9.2_MC-10158662-9999.pdf` |
| 31602.9.3 | MC-10165239-9999 | IHU resets/reboots while driving (blank screen) | 2019-05-24 | `TJ31602.9.3_MC-10165239-9999.pdf` |
| 31602.9.4 | MC-10170150-9999 | IHU resets/reboots while driving (blank screen) | 2019-11-26 | `TJ31602.9.4_MC-10170150-9999.pdf` |
| 31602.9.5 | MC-10225095-9999 | IHU resets/reboots (excludes Google built-in; documents "IHU Export Log Files") | 2022-09-06 | `TJ31602.9.5_MC-10225095-9999.pdf` |
| 32044.4.0 | MC-10167877-9999 | IHU no communication / blank display (EEL stick export) | 2017-02-01 | `TJ32044.4.0_MC-10167877-9999.pdf` |
| 32044.4.1 | MC-10167888-9999 | IHU no communication / blank display (EEL stick export, latest) | 2017-02-13 | `TJ32044.4.1_MC-10167888-9999.pdf` |
| 36507.2.0 | MC-10233247-9999 | Factory Reset IHU + VIDA IHU/TCAM Reset | 2023-02-08 | `TJ36507.2.0_MC-10233247-9999.pdf` |

## C. Sensus navigation / maps

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 35058.1.3 | MC-10170180-9999 | Sensus/Sensus Connect Navigation Base Map Versions | 2019-07-29 | `TJ35058.1.3_MC-10170180-9999.pdf` |
| 35058.1.4 | MC-10210717-9999 | Sensus/Sensus Connect Navigation Base Map Versions | 2022-02-25 | `TJ35058.1.4_MC-10210717-9999.pdf` |
| 36745.1.1 | MC-10245736-9999 | Sensus Navigation Map installation via USB (base-map-first) | 2023-10-25 | `TJ36745.1.1_MC-10245736-9999.pdf` |

Confirms the Sensus + USB-stick mechanism for map/service data — directly relevant
to the USB export path.

## D. Connectivity

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 36626.1.0 | MC-10238645-9999 | Connectivity Certificates (IHU/VCM/TCAM reload; Sensus = 3 certs) | 2023-05-17 | `TJ36626.1.0_MC-10238645-9999.pdf` |

## E. CarPlay — the project's topic

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 37070.2.0 | MC-11009815-0001 | Apple CarPlay Not OK — iPhone with USB-C, SENSUS (type 225; use a USB-C cable with a built-in 56 kΩ resistor for Sensus USB-A ports) | 2024-10-09 | `TJ37070.2.0_MC-11009815-0001.pdf` |
| P10263 | MC-11006577-0001 | Extended Warranty P10263: Apple CarPlay, MY2016-2021 XC90 — corrective action = download a **Total Software Upgrade** | 2024-07-08 | `P10263_MC-11006577-0001.pdf` |
| 30991 | MC-10205669-9999 | XC90 Courtesy Upgrade (C-10006) — CarPlay is installed with the software package; "CarPlay is not visible until the vehicle has been off for 3 minutes and restarted" | 2016-03-10 | `TJ30991_MC-10205669-9999.pdf` |

CarPlay fixes ship as **Total Software Upgrade** (VIDA/OTA), consistent with the
install-path finding; the USB-C iPhone caveat (56 kΩ resistor) is the most common
real-world CarPlay failure on Sensus USB-A ports.

## Sourcing

- Primary: `https://static.nhtsa.gov/odi/tsbs/<year>/<MC-number>.pdf`
- Fallbacks: `https://static.oemdtc.com/NHTSA-PDFs/<MC-number>.pdf`,
  `https://dot.report/bulletins/<MC-number>.pdf`
- All files header-verified (`%PDF`) and first-page TJ number cross-checked against
  the filename. 19 files, ~10 MB, SPA scope.
