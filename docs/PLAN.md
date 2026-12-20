# Plan: Custom full-screen Apple CarPlay on Sensus (SPA), USB-installable

Companion to docs/RESEARCH.md. Decision gate after Phase 2 chooses the implementation path.

## Definition of done

On our car (model/IHU gen TBD in Phase 0):

- [ ] Plug iPhone into USB → CarPlay renders on the **full portrait center display**.
- [ ] Stock behavior preserved: climate controls, reverse camera, steering-wheel controls,
      stock audio path, mic/Siri.
- [ ] (If config allows) phone nav shown on the 12.3" driver display.
- [ ] Install and update **from a USB stick**; clean rollback to stock.
- [ ] No permanent hardware modification.
- [ ] Survives: sleep/wake cycles, phone unplug/replug, camera interrupts, 1h+ soak.

## Implementation paths (choose in Phase 2)

| | A. Patch stock CarPlay | B. Own receiver app | C. Use the commercial product |
|---|---|---|---|
| Idea | Make the stock CarPlay component request/occupy the fullscreen surface | Build a CarPlay receiver app from scratch on the reconstructed SDK (what the commercial product did) | Install the commercial product when self-install lands |
| Effort | Low–medium (if stock CP is a standard SPA app with configurable geometry) | Very high (iAP2 + MFi auth + H.264 decode + audio + touch + DIM on CE7/Qt 5.1.1) | Low |
| Control | Limited to what the stock component exposes | Full | None; EULA/distribution unknown |
| Risk | Medium (unsigned binary patch; verify signatures/checksums in update path) | High (long tail of CE7 quirks) | Low tech, unknown licensing |
| Precedent | Porsche QNX units: patched CarPlay resolution classes | A commercial product exists → provably feasible on 3.0–3.2 | — |

Fallback if A and B stall: ISUDAR hardware module (~€320), works today.

## Phases

### Phase 0 — Identify the target (no disassembly)
- [x] Car: **Volvo Volvo SPA car** (SPA platform).
- [ ] IHU part number + hardware generation (3.0 / 3.1 / 3.2) and software version
      (Sensus → Settings → About; or VDASH/VIDA readout). our car → likely IHU 3.2 (digital mics); verify.
- [x] CarPlay is **enabled** on the car (stock CarPlay stack present).
- [ ] Does the car have the 12.3" cluster + Sensus Navigation (DIM goal)?
- Constraint from owner: **do not rely on the commercial product** — DIY path (A or B).
- Output: `TARGET.md` in this repo.

### Phase 1 — Access & artifacts
- [ ] Join OpenIHU Discord (invite via openihu.com); introduce, ask for artifact access:
      SBL, VBF reload files, HDD image, stock CarPlay/AA executables, engineering-mode docs,
      IHU security codes.
- [ ] Ask sls13n (sensus-sdk author, GitHub) how the IHU filesystem was mounted as `Z:`
      (SBL debug? JTAG? netboot?) and whether the deploy tooling can be shared.
- [ ] In parallel: plan our own IHU dump (engineering mode / SBL) as backup source.
- [ ] Store anything we obtain under `artifacts/` (gitignored; do not redistribute).
- Output: `ACCESS.md` (what we have, from whom, under what terms).

### Phase 2 — Reverse-engineer the stock CarPlay component
- [ ] Locate CarPlay on the IHU filesystem: is it a `\HDD3\Qt\0x…` package like the other
      apps, or a separate system executable? Which process owns the CarPlay window?
- [ ] Determine how its geometry/window is decided: manifest field, hardcoded layout,
      or HMI layout-state negotiation with the shell.
- [ ] Map the CarPlay data path end-to-end:
      USB → iAP2 session → MFi authentication (which coprocessor/DLL?) → video decode →
      display surface; audio path; touch/event path; DIM forwarding.
- [ ] Tools: Binary Ninja or Ghidra for PE32 ARM (`file`/`dumpbin` first), QtArbiter logs,
      `Z:\Temp\*.log` style tracing if we get dev access.
- **Decision gate**: pick path A, B, or C based on what the stock component exposes.

### Phase 3 — Toolchain bring-up
- [ ] Set up a Windows build box/VM: VS2008 (vC9) + Qt 5.1.1 CE7-ARM (sensus-sdk used a
      Toradex CE7 build — verify source & licensing; alternatives: build Qt 5.1.1 for CE7
      ourselves, painful).
- [ ] Generate import libs from our IHU's actual DLLs (`IVIExtension.dll`,
      `QtVictoriaIF.dll`, `Qt5*.dll`, `coredll.dll`) — do not trust the repo's stub lib.
- [ ] Build sensus-sdk's `helloworld_app`/`fullscreen_app`, deploy to our IHU, verify:
      launch, manifest discovery, logs, widget-state handshake, fullscreen request.
- [ ] Watch for BUG-001-class issues (restore delays) on our IHU gen.
- Output: a working "hello fullscreen" on our car.

**Deploy mechanism — recovered 2026-12-09** (from sensus-sdk git history; sls13n's
`tools/Invoke-CeAppDeploy.ps1`, deleted in commit `ec6be7f`, copy kept in
`artifacts/recovered/` — reference only, that repo has no LICENSE):
- The IHU runs a **telnet daemon (port 23)**; sls13n's default target was `192.168.10.127`
  (their setup — ours TBD, likely via engineering mode; OpenIHU has the docs).
  *(Our unit, measured 2026-12-13: the car's WiFi joins as `192.168.55.0/28`, DHCP router
  `192.168.55.1`, ICMP-alive but TCP-silent on 1100 probed ports — no :23/:139/:21.
  See docs/updates/ihu-inplace-access.md Q1 pass + `tools/sensus_sdk.py netcheck`.)*
- Process control via CE shell: `shell.exe -c gi proc` lists processes
  (`P<slot>: <name> <handle> …`), `shell.exe -c kp <slot>` kills one.
- App deploy = kill the target app, replace the EXE inside
  `\HDD3\Qt\0x000000XX\app\` **through a PC-side network mount of the IHU filesystem
  (`Z:`)** (share protocol not documented in the script — ask sls13n/OpenIHU),
  then MD5-compare source vs deployed.
- Implication: once we have telnet + the filesystem share on our unit, sideloading a
  custom app (e.g. a fullscreen CarPlay receiver or a patched component) is a file copy —
  no VBF/SBL needed for the app layer.

### Phase 4 — Prototype the chosen path
- Path A: patch the stock CarPlay binary/manifest (or its config) to fullscreen; test
  launch, minimize/restore, camera interrupt, sleep/wake, unplug.
- Path B: start from `fullscreen_app`, then incrementally add: iAP2 transport → MFi auth →
  video decode → display → audio → touch → DIM. Each step its own branch + test.
- Path C: evaluate the commercial product install (partner or, later, self-install); report back on
  behavior vs. our goals; keep as reference implementation either way.

### Phase 5 — USB-installable packaging
- Confirmed stock flow (owner + docs/updates/sensus-update-tool-analysis.md): PC tool (Volvo-signed "Sensus Update" 1.3.0.9,
  built by Reloaded Technologies) downloads chunked, SHA-1-verified packages via
  `cache.manifests.reloadedtech.com/manifests/…`; user copies files to a **FAT32 USB stick**;
  the IHU **auto-detects and installs** from the stick. RE target: replicate that detection+install.
- [ ] RE the stock update path: map-USB flow (what does the updater look for?), VBF format,
      signature/checksum verification, where packages are validated.
      - [x] VBF format — header decoded (v2.5, plaintext; "Convert HB2 to VBF For SPA");
            two system-class VBF products found in the public channel: SPEECH DATA SPA
            `31494215AA.vbf` + Gracenote `31667039AA.vbf` (docs/updates/sensus-update-tool-analysis.md §5.5).
      - [x] VBF container + integrity — blob chain `[loc][size][data][crc16]` walked to
            exact EOF; `file_checksum` = CRC-32 (IEEE) over the whole blob region
            (verified on the full Gracenote download, md5 ✓); `loc` = target-image
            offsets; no signatures on the SPA path. (§5.5.4)
      - [x] HB2 payload codec (`data_format_identifier 0x10`) — **SOLVED 2026-12-13**
            (docs/updates/sensus-update-tool-analysis.md §5.5.5): standard Okumura LZSS EI=10/EJ=4
            (ring init `' '`, pos-0 terminator); `tools/vbf_inspect.py` (+ C helper
            `vbf_lzss.c`) decoded all 11 blobs of both stock VBFs with per-blob
            CRC16 = CCITT-FALSE over DECOMPRESSED data, all OK. The earlier
            "proprietary, deflate ruled out" reading was a first-pass decoder bug
            (terminator semantics), not the codec. Payloads identified: Gracenote =
            5 chained SQLite CDDB DBs; speech = MSDOS5.0 FAT volume + SDS zip.
            Gracenote VBF downloaded + md5-verified.
      - [x] NDS `.enc` container crypto — **cracked** (docs/updates/sensus-update-tool-analysis.md §5.6,
            2026-12-10): per-family repeating 8-byte XOR; NDS-family key
            `921bb96a64e019af` proven (zero runs + shared 64 B header +
            common trailer + 7 big members verified up to 539 MB FTS);
            21 NDS-family + 6 zcf members cracked, fcf/sha256sums probable;
            `DBINFO.ME` (longer ks, 57 B recovered) + `PICTURE.BMP` open.
            Tool: `tools/map_enc.py`.
      - [ ] Package our mod as one of:
      (a) an update the stock updater accepts (cleanest UX),
      (b) an SBL-flashed image (powerful, riskier),
      (c) a package sideload + small installer app running on the IHU.
- [ ] Include verified rollback to stock (keep original files/image hashes).
- [ ] End-to-end test from a FAT32 USB stick, incl. interrupted-update recovery.

### Phase 6 — Validation matrix
- [ ] Audio: stock speakers (and B&W if fitted), phone call up/down, media ducking.
- [ ] Siri via car mic; steering-wheel + center-console media buttons.
- [ ] Climate popups over CarPlay; reverse camera latency and auto-return.
- [ ] DIM nav (if applicable); auto-switch on plug/unplug.
- [ ] Sleep/wake ×10, unplug/replug ×10, 1h+ continuous soak.
- [ ] Behavior across an official Volvo OTA/dealer update (does it clobber us? can we re-apply?).
- [ ] Full restore-to-stock rehearsal on a spare afternoon.

## Open questions

1. What exactly is our IHU gen and software version? (Phase 0)
2. Is stock CarPlay a standard SPA Qt app (→ path A plausible) or a separate stack? (Phase 2)
3. Can a third-party process reach the MFi authentication chip on our IHU gen?
   (The commercial product's existence says yes on 3.0–3.2; mechanism unknown.)
4. Will the shell load a package with an unused PackageID without Volvo signing?
   (sensus-sdk examples suggest yes in dev conditions; production shell may verify.)
5. Does the stock updater/signature scheme allow a self-made VBF-style package? (Phase 5)
6. Licensing: sls13n's code (no LICENSE) and any OpenIHU artifacts — get explicit terms
   before building on them.
7. NDS `.enc` container decryption — **cracked 2026-12-10** (docs/updates/sensus-update-tool-analysis.md
   §5.6): per-family repeating 8-byte XOR; NDS key `921bb96a64e019af` proven
   across all 21 members (zero runs + header + trailer; big members verified);
   container = 8 B header + 4 KiB blocks, magic `fd2b1503cc064d0e…`, trailer
   `1688cbb06ea51fe7`. Open: BMP key, DBINFO.ME longer ks, NDS structure
   parse, IHU-side install logic.

## Immediate next steps

**Sensus SDK track (started 2026-12-09)** — `docs/apps/sensus-app-sdk.md` + `tools/sensus_sdk.py`:
app contract RE-verified against the prebuilt CE7 ARM examples (REA/Hopper),
package format `sensus-package-v1`, and a working CLI (`new`/`pack`/`probe`/
`ps`/`deploy`/`logs`/`usb`/`info`) with telnet process control + share/FTP
transfer backends, MD5-verified deploys. Install paths: WiFi (telnet+mount,
proven primitive set from sls13n's recovered deploy script) and USB
(`SENSUS_APP/` stick layout; installer-app route to self-service). Next: car telnet access → live
`probe`/`deploy` with the prebuilt TransparentHole EXE → Windows toolchain VM.
*(2026-12-13: telnet access probed read-only on our car — `192.168.55.1` reachable, no TCP
listener on 1100 ports, so this "next" is blocked on a car-side enablement step; the
unblocked next move is the EEL-stick extraction path, docs/updates/ihu-inplace-access.md.)*

Status 2026-12-09: PC-side work is done and proven (docs/updates/sensus-update-tool-analysis.md §5.2/§7:
SND delivery scheme cracked, `tools/sensus_dl.py` downloads + verifies
byte-identical to the stock tool; map payload decoded — all `.enc`, HERE-
encrypted; enumeration closed, no package-ID catalog). OpenIHU declares
full-screen CarPlay **done** (openihu.com) but keeps all artifacts Discord-only;
The commercial product releases **2026-12-15** (partner install at launch, self-install planned).
sensus-sdk ships prebuilt CE7 ARM test EXEs (`HelloWorld.exe`,
`TransparentHole.exe`); `fullscreen_app` still needs the Phase 3 toolchain build.

**Update-channel track (2026-12-09, third pass)** — docs/updates/sensus-update-tool-analysis.md §5.5: the
download center's non-map products cracked (Voice Control → SPEECH DATA SPA,
Gracenote; both single-file VBFs, new product partners, same CDN); VBF v2.5
header decoded; the map zip+DBINFO attachments verified byte-identical to the
CDN; `.enc` container geometry mapped (handoff notes for the NDS task); AMI
process dump of a live IHU recorded (docs/apps/sensus-app-sdk.md §1.1). **Gracenote VBF RE done**
(§5.5.4): full 2.6 GB download md5-verified, blob chain + `file_checksum`
CRC-32 solved, `loc` = target offsets; the `0x10` payload codec is proprietary
(0x7e record framing + encoder counter identified; decoder IHU-side — needs
OpenIHU HDD image or car dump). *[Later corrected — see fifth pass below.]*
Next: NDS decryption as its own task; codec
RE when IHU artifacts land.

**VBF payload codec track (2026-12-13, fifth pass)** — docs/updates/sensus-update-tool-analysis.md
§5.5.5: the `0x10` codec is **SOLVED** — standard Okumura LZSS EI=10/EJ=4
(ring init `' '`, pos-0 terminator); `tools/vbf_inspect.py` (+ C helper
`vbf_lzss.c`) decoded **all 11 blobs of both stock VBFs, every per-blob CRC16
OK** (CCITT-FALSE over DECOMPRESSED data — the §5.5.4 hypothesis confirmed).
The "proprietary codec / deflate ruled out" reading was a first-pass decoder
bug (terminator semantics), not the codec. Payloads identified: Gracenote = 5
chained SQLite CDDB DBs (1.12M tracks, 114,537 covers); speech = 1.98 GB
MSDOS5.0 FAT volume (ASR/SDS/TTS) + SDS language zip + version INI.
Generation side complete and tested: `tools/vbf_make.py` (Okumura encoder +
container packer; `my_custom.vbf` verifies) and `tools/map_enc.py pack-zip`
(46/46 repacked Benelux members byte-identical to stock). IHU-side acceptance
of homebrew packages remains gated on Phase 2/G (blocked list below).

**Map-payload track (2026-12-10, fourth pass)** — docs/updates/sensus-update-tool-analysis.md §5.6: the
`.enc` map crypto is **cracked** — per-family repeating 8-byte XOR, NDS-family
key `921bb96a64e019af` proven on all 21 NDS-family members (zero runs, shared
header, common trailer; `tools/map_enc.py`). Different file types do use
different encryption, but NDS/.db/.zcf (+probable fcf/sha256sums) collapse to
one shared key; `DBINFO.ME` (longer ks, 57 B known-plaintext recovery) and
`PICTURE.BMP` are the open exceptions. External corroboration:
`bwesterb/volvo-sensus16-maps` (MIT) independently reimplements the download
channel. Next: full 1.2 GB decrypt + NDS structure parse; BMP/DBINFO.ME keys;
Europe image-parts plaintext check (may yield the installed map FS directly).

**Blocked on (needs the owner):**

1. **Join OpenIHU Discord** (invite at openihu.com) and ask for artifact access:
   HDD image / stock CarPlay+AA EXEs / SBL / VBF reloads / engineering-mode docs.
   This unblocks Phase 2 (RE the stock CarPlay component → decide path A/B) and
   Phase 5 (IHU-side USB detection + signing rules). The community is
   gatekeeping distribution — access is by introduction, not links.
2. **Phase 0 car identification** (~30 min in the car): IHU part number + gen
   (3.0/3.1/3.2), software version, 12.3" cluster + Sensus Nav presence →
   `TARGET.md`. Also: does engineering mode exist on our SPA unit (OpenIHU docs
   will say)?
3. **Contact sls13n** (GitHub): how the IHU filesystem was mounted as `Z:`
   (their deploy tooling is untracked) + licensing terms for the SDK.
4. **Windows VM decision** for the CE7 toolchain (Phase 3 prerequisite) —
   VS2008 + Qt 5.1.1 CE7-ARM (Toradex build; verify licensing).
5. Optional: ask OpenIHU how their installer tool works (first testers got
   full-screen CP via "an install tool" per volvo-forum.nl, Oct 2026) — their
   install path may be the cleanest USB-install precedent for us.

Then: Phase 2 RE (with artifacts) → decision gate (path A/B/C) → Phase 3 build
→ Phase 4 prototype → Phase 5 USB packaging (downloader side already ready).