# IHU file export — design of the dump path (design only; no build yet)

Date: 2026-12-16 · **Status: design, gated on the car-side checkpoints (§6).**
Owner decisions (2026-12-16 grilling round): outbound push first; inbound webserver
as an enablement-gated stretch; curated dump target first (full image later); car-side
checkpoints included as explicit hand-offs; **no OpenIHU/sensus-sdk contact available
for now** → the ladder below must be fully self-contained (no external artifacts
assumed). A spare FAT32/exFAT stick exists; car time is whenever (hand-offs, not
calendar-bound).

## 1. Constraints (all measured)

Sources: `docs/updates/ihu-inplace-access.md`, `docs/updates/capture-analysis.md`.

- **Inbound TCP to the unit: silent across 1–65535** from both positions (car's own
  hotspot net 192.168.55.0/28 and our AP 10.42.0.0/24); re-proven at 65,535-port
  scale in `E-20261216-132534.pcap` (65,535 distinct dstports, laptop→unit, all
  SYN-only, zero replies). Generic UDP equally silent. Firewall vs unbound-listener
  is indistinguishable from the wire — an IHU-hosted listener MIGHT still answer if
  the drop is "no listener bound" rather than a filter (open).
- **Outbound TCP from the unit: PROVEN** — cached-IP dials `52.18.243.11:443` and
  `46.51.166.40:8883` with TLS ClientHellos caught. BUT the unit **never dialed
  10.42.0.1 (our AP) over TCP in any capture** (zero packets corpus-wide) — dialling
  our AP is inferred to work (same on-link path as its DNS traffic, which is proven)
  but is untested.
- **Private-IP filter (inferred)**: seed answers `A->10.42.0.1` made the unit loop on
  `cnep`; pinning names to the public `198.51.100.42` stopped the loop
  (`docs/updates/ihu-inplace-access.md`). If the unit discards private/link-local A
  records, a DNS name resolving to 10.42.0.1 may be dropped by the unit itself.
  Mitigation option (inferred, cheap): move our AP off RFC1918 (e.g. 203.0.113.0/24)
  so our address reads as "public" to the unit.
- **Resolver cache**: the unit caches DHCP's nameserver and keeps querying
  172.20.10.1 (old iPhone gateway) while on our AP; it also queries CSC NS by IP
  (204.74.66.1 = `udns1.cscdns.net`, 204.74.111.1 = `udns2.cscdns.uk`, both proven
  by PTR). ⇒ name-based push targets fail unless we answer DNS (our MITM already
  does) or the target is given by IP.
- **The unit runs a full recursive resolver walk** (roots + gTLDs + authoritative NS
  + CNAME chains — `docs/updates/capture-analysis.md` §3) — it will not silently
  accept a single answer; expect cross-checking and retries.
- **USB stick contract**: FAT32/exFAT/NTFS accepted; stick mounted **read-write at
  boot** (EEL proven, TJ 32044). Variant D measured negative: fem-to-fem USB cable
  yields nothing (`docs/updates/ihu-usb-contract.md`).
- **No ActiveSync/RAPI** anywhere in the artifacts (`docs/apps/sensus-app-sdk.md` §2,
  negative).
- **Telnet+SMB recipe** (sensus-sdk operators, their unit + their enablement):
  telnet :23 + `net use <ip> share /USER:admin`; `shell.exe -c` for process control;
  `Z:` maps `\HDD3\Qt\0x00000017\data\Version.log`
  (`artifacts/recovered/Invoke-CeAppDeploy.ps1`).
- **App layer facts** (`docs/apps/sensus-app-sdk.md`): QtArbiter discovers apps via
  `ManifestFile.ini`; PackageID determines `\HDD3\Qt\0x<id>\`; no evidence of
  per-app signature checks; sensus-sdk example EXEs (unsigned, PackageID 0x7B,
  `AppStatus="Debug"`) ran on real hardware per the vendored SDK docs. Sideload
  stick layout: `<stick>/SENSUS_APP/{package.json, README.txt, 00000080/}` written
  by `tools/sensus_sdk.py usb`; **what the production shell does with it is open**
  (`docs/updates/ihu-usb-contract.md` §1 row 4).

## 2. Access ladder (self-contained, ranked)

| Rung | Path | Status | What it unblocks | Cost | Decisive evidence |
|---|---|---|---|---|---|
| R1 | EEL stick boot capture (TJ 32044) | **UNBLOCKED — top vector** | The capture code's file walk; app logs/screenshots; RE lead for an extensible walk | spare stick + one boot trigger (fuse-free first, §6-D1) | contents of `ScreenShots_log/<ts>/` after D1 |
| R2 | sensus-sdk sideload acceptance (`SENSUS_APP/` + prebuilt `HelloWorld.exe`, `tools/sensus_sdk.py usb`) | UNBLOCKED, acceptance OPEN | App-layer code running on the unit ⇒ push app possible | same stick, one boot | does the production shell launch the app? |
| R3 | Engineering-mode trial | EXPLORATORY — no documented SPA activation; d5t5 P3 recipe needs VDASH (unavailable) | if a file/diag submenu exists: direct access | one car session, read-only | menu screenshots |
| R4 | telnet+SMB enablement | GATED on R3 or future OpenIHU docs | full bidirectional file channel + process control | unknown | `net use` succeeds |

Order rationale: R1 and R2 need no enablement and share one stick + one car session.
R1's output may reveal the capture walk's configuration — the cheapest lever for an
arbitrary file dump. R2 is the only path that puts OUR code on the unit without
enablement. R3/R4 are enablement hunts; R4 is the only rung that makes the inbound
webserver interesting (§4).

## 3. Push design (selected direction: outbound first)

- **Reachability**: unit → laptop over our AP. Target **by IP 10.42.0.1**
  (resolver-cache safe) rather than by name (the unit's cached NS + recursive walk
  make name-based targeting unreliable). Outbound TCP from the unit is proven to
  external IPs; to 10.42.0.1 specifically: inferred, untested — the push app's first
  connection IS that test. If the private-IP filter (§1) bites, the fallback is the
  AP-subnet move (203.0.113.0/24).
- **Transport**: raw TCP stream to a listener on the laptop (simplest outbound the
  unit has proven — no SMB/HTTP dialect risk; the unit's SMB client capability is
  untested, its "smb" probe bytes on :443/:8883 turned out to be TLS hellos).
- **Mechanism options**:
  - **(a) sensus-sdk Qt app** (`tools/sensus_sdk.py new/pack/usb`; format
    `sensus-package-v1`) that walks the curated tree and streams it to the laptop's
    listener. Needs **R2 accepted**.
  - **(b) EEL-walk extension**: if R1 shows the capture walk is config-driven, extend
    it to arbitrary file sets. Needs R1 RE + a way to replace/extend the capturing
    EXE (which may itself need R4).
- **Decision criteria**: whichever of R1/R2 lands first with the least friction wins;
  record the decision under §5. Do not build before the gate.
- **Curated dump target** (owner decision 2026-12-16):
  - `\HDD3\Qt\0x*\app\` trees — all app EXEs + qml + `ManifestFile.ini`
  - `Version.log` family (e.g. `\HDD3\Qt\0x00000017\data\Version.log`)
  - `\Temp\*.log` app logs (`docs/apps/sensus-app-sdk.md` §3)
  - config/registry exports if reachable
  - HDD2 map volume: **DEFERRED** (121 GiB-class; full image later)
- **Output shape**: directory tree + SHA256 manifest — reuse the `tools/sha256sums.py`
  conventions; verification = hashes match a re-run (stock-tool parity mindset).

## 4. Webserver stretch (inbound, gated)

- If **R4 opens inbound** (telnet answers), an HTTP listener on the unit (:8080) with
  a file browser over the curated dump tree is the same stack — likely follows.
- If inbound stays DROPped even with a listener bound (indistinguishable today —
  `docs/updates/ihu-inplace-access.md` Q1 pass 3), the webserver is dead on arrival
  and push (§3) is the only channel. Note the open possibility from §1: a bound
  listener might answer where no-listener probes saw silence — only a running
  listener can distinguish these, which itself needs R2 or R4.
- Design sketch only; **no build in this plan**. Candidate: a small Qt app (same SDK
  as R2) serving the dump tree.

### Implementation update (2026-12-29)

- HTTP status exposes port `8080`, root, listening/error, client count and last
  request through `HttpServer` properties; the UI renders those fields rather
  than implementing a second firewall API.
- USB export uses cooperative bounded 16 KiB chunks with progress and Cancel;
  a cancelled partial destination is removed, while already completed files
  stay. This is not a single uninterruptible copy.
- `CeFirewallManager.exe` owns the inbound permit rule; `clear all` is not used
  because it would remove unrelated rules. `add` uses a WFP transaction and
  `list` is not transactional; `port` is the local port for `in` and the remote
  port for `out` (README.md and src/main.c:
  <https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/README.md>,
  <https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/src/main.c>).
- The generic VM proves socket/status behavior only. Real-car acceptance still
  requires `CeFirewallManager.exe list`, `curl -sS -i http://<IHU-address>:8080/`,
  a cancelled export with partial-file removal, a successful export and a
  destination hash check; see `adr/0004-fileexport-runtime-boundaries.md`.

## 5. Decision gate

After D1 (EEL results) and the R2 sideload test: pick mechanism (a) or (b), record
the decision + rationale here. Building the chosen mechanism is the NEXT plan.

## 6. Checkpoint results (fill as the car-side tasks land)

- **D1 EEL**: <pending> — procedure in `docs/updates/ihu-inplace-access.md` Q5 (TJ 32044;
  primary source saved at `artifacts/research/TJ32044_MC-10167888.pdf`): `EEL_EXPORT` folder
  on the stick, boot with the stick in the port WITHOUT the white rectangle, two pop-ups
  ~45 s apart ("Start writing Screen shots/Log" → "written to USB mass storage"). **NO fuse
  pulls (owner decision 2026-12-17)**. Confidence split (research 2026-12-17): the FOLDER
  MECHANICS are proven — Volvo's own procedure, verbatim across NHTSA + oemdtc mirrors. The
  TRIGGER is inference: TJ documents inserting the stick **while the IHU is offline** + a
  fuse-CF53 recovery boot, so "any boot fires it" is untested on this healthy unit.
  Trigger ladder, cheapest first: (0) **UI button combo** — hold `◀◀`+`▶▶` ~5 s → "Start
  writing Screen shots / Log" → ~15 s → "written to **HDD**" (2021 XC40 owner report, marked
  unconfirmed; MY17/MY18 manuals confirm the buttons exist) — fuse-free AND stick-free, but
  writes to HDD, so retrieval still needs a file path; (1) ignition on / normal wake with the
  stick in — or repeat whatever produced the Dec-15 cold boot; (2) lock → ~30 min deep sleep →
  unlock + open door; (3) last resort: 12V negative-terminal disconnect ~30 s. Decisive
  observable: `ScreenShots_log/019_<ts>/` on the stick (or the pop-ups). Questions to answer:
  app binaries or only screenshots/logs? Does the walk cover `\Temp\*.log`? Config-driven? If
  no trigger produces it, the fuse (or 12V) is the only remaining lever — defer until the
  owner accepts. **Update 2026-12-17 (research round 2, `docs/updates/research-no-mechanical-file-export.md`):**
  full source-backed no-mechanical inventory landed. New primary-source findings: (a) the
  button-combo source is the minkara XC40 MY2019 owner blog (2021-03-27, saved under
  `artifacts/research/no-mechanical-export/community/`); (b) MY20 V60 Owner's Manual confirms
  the physical ◀◁/▶▶ buttons below the display exist on our car; (c) NEW fuse-free file-out
  path covering type 225 (V60 II): **VIDA diagnostic sequence "IHU Export Log Files"**
  (TJ 31602.9.5, 2022-09-06 — excludes AAOS/"Google built-in", vehicle table includes type 225;
  TJ 31295.1.9 — MY2018+; outputs `extracted_logs/<ts>_R/` folders on a USB stick via the
  OBD-II + VOE adapter route) — all NHTSA PDFs saved under
  `artifacts/research/no-mechanical-export/nhtsa/`.
- **D2 boot-behaviour observation**: <pending> — with variant-e running, observe what the
  unit does on a (fuse-free) boot: mDNS announcements, DNS pattern, TCP dials. The
  original "fuse re-arm" framing dissolved: the Dec-13 "unit mDNS scan" was re-attributed
  to the laptop (`docs/updates/capture-analysis.md` §2), so the unit's own boot-time
  mDNS behaviour has never been observed — any boot settles it.
- **D3 UDP probe**: <pending> — `tools/udp_probe.py` (well-formed DNS/mDNS/NTP
  queries to the unit; verdicts: reply / unreachable / timeout). Closes the
  protocol-specific-UDP gap from `docs/updates/ihu-inplace-access.md` Q1 pass 6.
- **D4 eng-mode + identification**: <pending> — Settings→About readout (part number,
  hardware generation, SW version — fills the `docs/PLAN.md` Phase 0 gap; note: the
  output lives HERE, not in a `TARGET.md` under docs/, which the docs guard forbids);
  read-only engineering-mode exploration; cross-check the DHCP hostname
  `ISTA-VCC[...]` against the car's actual VIN
  (`docs/updates/capture-analysis.md` §3).
