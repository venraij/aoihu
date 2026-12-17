# Volvo Technical Journals (TJs)

Public Volvo service documents relevant to the Sensus SPA IHU reverse-engineering
project (file/log export, custom-app install, software reload, navigation/maps).

Volvo does not publish its Technical Journals openly (they live behind the dealer
VIDA / Volvo Tech portal), but they leak into **NHTSA recall/TSB filings**: when
Volvo files with NHTSA the TJ is attached as an exhibit and published as a PDF at
`static.nhtsa.gov/odi/tsbs/<year>/MC-<number>-9999.pdf`. The `MC-`/`SB-` number is
the NHTSA campaign/TSB id. Every file here was pulled that way (fallbacks:
`static.oemdtc.com/NHTSA-PDFs/…`, `dot.report/bulletins/…`) and header-verified.

They are public documents, so this folder is tracked in git (not gitignored like
`artifacts/`).

Relevance key: **DIRECT** = Sensus SPA (the unit under RE, our car T6).
**ADJACENT** = a later/different Volvo platform (ICUP Android, trucks) but the same
IHU-software concepts.

## A. Software download / reload — DIRECT (Sensus SPA)

The install-path question. Volvo's documented SPA software install is OTA /
Download-Center; these TJs describe the reload mechanics.

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 31543 | MC-10110208-9999 | Software Download Guide (early; "Confirming Latest Software") | 2016-05-09 | `TJ31543_MC-10110208-9999.pdf` |
| 31543.4.2 | SB-10088666-5448 | Software Download Guide (SPA guides incl. P5_SPA_SW_Guide) | 2016-10-19 | `TJ31543.4.2_SB-10088666-5448.pdf` |
| 31543.4.3 | MC-10167895-9999 | Software Download Guide | 2017-02-24 | `TJ31543.4.3_MC-10167895-9999.pdf` |
| 31543.9.4 | MC-10249344-9999 | P5(SPA)/P6(CMA) Software Download Guide | 2023-11-30 | `TJ31543.9.4_MC-10249344-9999.pdf` |
| 37052.1.1 | MC-11009498-0001 | SPA/CMA Sensus — unable to reload/install software after CSD replacement | 2024-08-07 | `TJ37052.1.1_MC-11009498-0001.pdf` |

## B. In-car apps / app install — DIRECT

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 30592 | MC-10205664-9999 | Loading of in-car apps via the Remote Update Service fails / no apps visible | 2016-03-01 | `TJ30592_MC-10205664-9999.pdf` |

Confirms the Volvo-documented app-install path is **OTA / Remote Update Service**,
not USB — central to the custom-app feasibility question.

## C. Log export / reset / diagnostics (IHU) — DIRECT

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 31602.9.2 | MC-10158662-9999 | IHU resets/reboots; VIDA "IHU Export Log Files" | 2019-02-26 | `TJ31602.9.2_MC-10158662-9999.pdf` |
| 31602.9.3 | MC-10165239-9999 | IHU resets/reboots while driving (blank screen) | 2019-05-24 | `TJ31602.9.3_MC-10165239-9999.pdf` |
| 31602.9.4 | MC-10170150-9999 | IHU resets/reboots while driving (blank screen) | 2019-11-26 | `TJ31602.9.4_MC-10170150-9999.pdf` |
| 31602.9.5 | MC-10225095-9999 | IHU resets/reboots (excludes Google built-in; documents "IHU Export Log Files") | 2022-09-06 | `TJ31602.9.5_MC-10225095-9999.pdf` |
| 31295.1.9 | MC-10209527-9999 | Infotainment reboots; log extraction to USB | 2017-11-27 | `TJ31295.1.9_MC-10209527-9999.pdf` |
| 32044.4.0 | MC-10167877-9999 | IHU no communication / blank display (EEL stick export) | 2017-02-01 | `TJ32044.4.0_MC-10167877-9999.pdf` |
| 32044.4.1 | MC-10167888-9999 | IHU no communication / blank display (EEL stick export, latest) | 2017-02-13 | `TJ32044.4.1_MC-10167888-9999.pdf` |
| 35037.1.2 | MC-10181043-9999 | IHU reboot loop after software download | 2020-09-09 | `TJ35037.1.2_MC-10181043-9999.pdf` |
| 36507.2.0 | MC-10233247-9999 | Factory Reset IHU + VIDA IHU/TCAM Reset | 2023-02-08 | `TJ36507.2.0_MC-10233247-9999.pdf` |

## D. Sensus navigation / maps — DIRECT

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 31762.1.0 | MC-10192877-9999 | Sensus Nav — IAM 2.1 SW upgrade to allow map upgrade via USB | 2016-10-21 | `TJ31762.1.0_MC-10192877-9999.pdf` |
| 31762.4.0 | MC-10127320-9999 | Sensus Nav — IAM 2.1 SW upgrade to allow map upgrade via USB | 2017-06-16 | `TJ31762.4.0_MC-10127320-9999.pdf` |
| 35058.1.3 | MC-10170180-9999 | Sensus/Sensus Connect Navigation Base Map Versions | 2019-07-29 | `TJ35058.1.3_MC-10170180-9999.pdf` |
| 35058.1.4 | MC-10210717-9999 | Sensus/Sensus Connect Navigation Base Map Versions | 2022-02-25 | `TJ35058.1.4_MC-10210717-9999.pdf` |
| 36745.1.1 | MC-10245736-9999 | Sensus Navigation Map installation via USB | 2023-10-25 | `TJ36745.1.1_MC-10245736-9999.pdf` |

Confirms the Sensus + USB-stick mechanism for map/service data — directly relevant
to the USB export path.

## E. Sensus UI / connectivity / download recovery — DIRECT

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 32714.1.2 | MC-10167955-9999 | Sensus Infotainment Interface Changes (May 2017) | 2017-05-08 | `TJ32714.1.2_MC-10167955-9999.pdf` |
| 26525.3.0 | MC-10127321-9999 | Sensus downloading problems (IAM 2.1 system) | 2017-06-23 | `TJ26525.3.0_MC-10127321-9999.pdf` |
| 36626.1.0 | MC-10238645-9999 | Connectivity Certificates (IHU/VCM/TCAM reload; Sensus = 3 certs) | 2023-05-17 | `TJ36626.1.0_MC-10238645-9999.pdf` |

## F. ICUP / Android platform — ADJACENT (later platform, same IHU-software concepts)

Not for the Sensus unit, but they show Volvo's IHU reload / restoration-SP approach
and package-file verification — useful context for the install-path question.

| TJ | NHTSA ref | Title | Date | File |
|---|---|---|---|---|
| 37438.1.0 | MC-11021932-0001 | iCUP IHU — Software Download failure | 2025-07-10 | `TJ37438.1.0_MC-11021932-0001.pdf` |
| 37438.2.0 | MC-11023544-0001 | ICUP IHU — Software Download failure | 2025-09-11 | `TJ37438.2.0_MC-11023544-0001.pdf` |
| 37438.4.0 | MC-11031100-0001 | IHU — SWDL failure | 2026-03-03 | `TJ37438.4.0_MC-11031100-0001.pdf` |
| 37440.1.0 | MC-11021940-0001 | ICUP Critical Guidelines for Replacing IHU | 2025-07-22 | `TJ37440.1.0_MC-11021940-0001.pdf` |
| 37342.1.0 | MC-11021916-0001 | iCUP IHU — Prior Approval | 2025-06-26 | `TJ37342.1.0_MC-11021916-0001.pdf` |
| 37342.2.3 | MC-11036240-0001 | iCUP IHU — Prior Approval | 2026-06-17 | `TJ37342.2.3_MC-11036240-0001.pdf` |
| 35884.7.0 | MC-10230512-9999 | OTA — FAQ for technicians | 2022-12-09 | `TJ35884.7.0_MC-10230512-9999.pdf` |
| 36048.2.0 | MC-10248799-9999 | Alleged issues with Intellisafe functionality | 2023-10-26 | `TJ36048.2.0_MC-10248799-9999.pdf` |

## G. Trucks / CarPlay — ADJACENT (Service Campaigns, not TJs)

Volvo Trucks CarPlay enablement via hardware + USB-stick update. Relevant to the
CarPlay-on-USB angle, but a different vehicle line.

| NHTSA ref | Title | Date | File |
|---|---|---|---|
| MC-10174582-0001 | Volvo Trucks — CarPlay Update with Hardware | 2021-05-30 | `MC-10174582-0001.pdf` |
| MC-10177062-0001 | Volvo Trucks — CarPlay Update with Hardware | 2021-05-30 | `MC-10177062-0001.pdf` |

## Sourcing

- Primary: `https://static.nhtsa.gov/odi/tsbs/<year>/<MC-number>.pdf`
- Fallbacks: `https://static.oemdtc.com/NHTSA-PDFs/<MC-number>.pdf`,
  `https://dot.report/bulletins/<MC-number>.pdf`
- All files header-verified (`%PDF`) and first-page TJ number cross-checked against
  the filename. 33 files, ~20 MB.
