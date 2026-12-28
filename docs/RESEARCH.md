# Research: Full-screen Apple CarPlay on Volvo Sensus (SPA platform)

Date: 2026-12-08 · Status: research complete, plan pending go-ahead
Goal (from IDEA.md): reverse-engineer Sensus (SPA platform) to build a custom full-screen
Apple CarPlay update, installable by USB.

Naming note: "Sensus 2.0" was the May 2017 dealer software update (UI refresh, tile home
screen, nav ETA) for SPA cars — not a separate product. The system we target is the Sensus
IHU of SPA-platform cars (XC90 2016+, XC60 2018+, S90/V90 2017+, XC40 2018+), IHU hardware
generations 3.0 / 3.1 / 3.2.

## TL;DR

1. **This has already been achieved.** The OpenIHU community project delivered full-screen
   CarPlay (+ phone nav on the driver display) on stock Sensus. A commercial product
   (ihudeployment.com) sells it as a software-only install for IHU 3.0/3.1/3.2,
   releasing **2026-12-15**, installed by partners at launch; self-install
   is on the roadmap.
2. **The fullscreen surface is the easy part.** The shell supports fullscreen apps (stock
   navigation is fullscreen) and the API is documented by a second public project
   (sls13n/sensus-sdk): `QIVIBuiltInSystemUI::requestFullScreenView()`, HMI layout state 4 →
   `RenderStateFullscreen`.
3. **The hard part is the CarPlay receiver stack** (USB/iAP2, MFi authentication, video
   decode, audio routing, touch, DIM forwarding). Nobody has published it. OpenIHU has it
   (Discord only); the commercial product is closed-source.
4. **A usable public toolkit exists**: sls13n/sensus-sdk reconstructs the CE7/Qt app
   framework and has working examples (including a fullscreen probe) that were run on real
   hardware. No CarPlay work in it yet.
5. Realistic paths for us: **(A)** patch the stock CarPlay component to fullscreen,
   **(B)** build our own receiver app (commercial-product-style) on the reconstructed SDK, or
   **(C)** wait for/evaluate the commercial product. Details in docs/PLAN.md.

## Target system architecture (what we know)

> Superseded 2026-12-21: retained as the 2026-12-08 snapshot; the canonical
> evidence-graded consolidation is ARCHITECTURE.md at the docs root.

Primary source: sls13n/sensus-sdk — Binary Ninja RE of `WikiLocations.exe`,
`IVIExtension.dll`, `QtVictoriaIF.dll`, `QtArbiter.exe` plus inspection of the extracted
`\HDD3\Qt` package tree. Cross-checked against OpenIHU statements and r/CarHacking analysis.

- **OS**: Windows Embedded CE 7, ARMv7. PE32 CE executables (COFF machine 0x01c2), MSVC/eVC
  C++ ABI, `coredll.dll` ordinal imports. (The "QNX" claim circulating on forums is
  contradicted by this binary evidence; OpenIHU's tagline "You say QNX, we say Windows
  Embedded" points the same way.) An "Advanced Memory Information Monitor" (AMI) dump
  of a running unit (2026-12-09, `artifacts/ihu_ami_process_dump.png`) lists the full
  process table — `NK.EXE` (the WinCE kernel process), `HMImanager.exe`, `Navi.exe`,
  `MapUpdate.exe`, `OTAManager.exe`, `AndroidAuto.exe`, `QtArbiter.exe`,
  `QtPreloader.exe`, `DIMmanager.exe`, `VehicleFunction.exe`, `Telematics.exe`,
  `TEL.exe`, `Radio.exe`, `Player.exe`, `BT.exe`, `WLAN.exe`, `ADB.exe`, `Diag.exe`,
  `WatchDog.exe` et al. (~40 processes; full list in docs/apps/sensus-app-sdk.md §1.1) — component names
  Phase 2 can target directly.
- **App platform**: Qt 5.1.1 (`QtVersionRequirement = 511`), QML-based apps.
- **Shell**: `QtArbiter.exe` discovers/launches apps from `ManifestFile.ini`
  (`[AppMng] CreateProcess(%s %s)`).
- **App packaging**: numbered package dirs `\HDD3\Qt\0x000000XX`, each with:
  - `app\`: `<Name>.exe`, `ManifestFile.ini`, `icon.png`, `tile.png`, `qml\main.qml`,
    `SpaComponents\` (copied framework module), `languages\*.qm` (29 locales)
  - `data\`: writable state (`LocalSettings.ini`, caches)
- **Stock app inventory** (Download Center apps): Glympse `0x02`, Weather `0x05`,
  TuneIn `0x06`, LocalSearch `0x11`, WikiLocations `0x14`, VolvoID `0x17`, Yelp `0x26`,
  Spotify `0x30`, VoiceNote `0x42`.
- **Shell integration API** (`IVIExtension.dll` → `QIVIBuiltInSystemUI`, wrapping
  `QVICIFBuiltInSystemUI`): startup info, widget/layout attributes,
  `requestFullScreenView()`, `requestPageGroupView(bool)`, tile gesture notifications,
  widget-state handshake (`notifyWillSetWidgetState` → `reportWillSetWidgetStateCompleted`,
  `notifyDidSetWidgetState` → `reportDidSetWidgetStateCompleted`), mute status, interrupts.
- **Geometry**: app canvas `SpaApplicationArea` is a fixed 768×1024 root;
  `SpaFullscreenView` is a 758×828 container at y=84; HMI layout state 4 maps to
  `RenderStateFullscreen(3)`, state 5 to `RenderStatePageGroupView(2)`.
- **Stock CarPlay**: a separate component (OpenIHU lists "Android Auto and CarPlay" among
  the IHU executables); renders in a small window on the portrait screen. Widely attributed
  to CarPlay/AA being landscape-only when the integration was designed (anecdotal "Volvo
  engineer" comment on r/Volvo, Jul 2026 — unverified, but consistent with everything else).
- **IHU hardware gens**: 3.0 and 3.1 use analog mics (3 coax); 3.2 is faster with digital
  mics (2-wire, plug B8/B9). Units are Mitsubishi-made and swappable 3.0→3.2 with a VIDA
  market-certificate reload afterwards (spaycetech thread, part numbers documented there).
- **Update paths that exist today**: maps via FAT32/NTFS/exFAT USB stick (auto-detected by
  the nav system); system software via VIDA/DiCE using VBF reload files; SBL (secondary
  program loader) exists for low-level loading. Engineering mode is documented for older P3
  Sensus Connect (d5t5.com); SPA equivalent is in OpenIHU's docs. **New (2026-12-09):** the
  volvocars.com download center also ships two non-map SPA products through the same
  Sensus Update USB channel as single-file VBFs — speech data (`31494215AA.vbf`) and
  Gracenote (`31667039AA.vbf`); the VBF v2.5 header is decoded plaintext (docs/updates/sensus-update-tool-analysis.md
  §5.5) → USB VBF install is a Volvo-blessed system-update path, not just VIDA. The
  Gracenote VBF was then fully RE'd (§5.5.4): blob-chain container walked to exact EOF,
  `file_checksum` = CRC-32 over the blob region (verified), `loc` = target-image offset;
  the `0x10` payload codec is proprietary Volvo ("Convert HB2 to VBF") with the decoder
  IHU-side — no public unpacker exists *(corrected 2026-12-13: standard
  Okumura LZSS EI=10/EJ=4, cracked locally — see §5.5.5)*. The map `.enc` payload itself was
  cracked the next day (§5.6): per-family repeating 8-byte XOR; the NDS-family
  key `921bb96a64e019af` is proven across all 21 map members (zero runs +
  shared header + common trailer).

## What already exists

| Project | Type | Status | Relevance |
|---|---|---|---|
| **OpenIHU** (openihu.com) | Community RE project | Full-screen CarPlay + DIM maps: **done** | Has the artifacts (see below); methods not public; Discord is the hub |
| ihudeployment.com | Commercial product | Releases **2026-12-15**; IHU 3.0/3.1/3.2 | Exactly our goal, software-only; partner-install at launch, self-install "planned"; AA/HUD planned; EULA not yet published |
| **sls13n/sensus-sdk** | Public RE/SDK | Working CE7/Qt app framework + fullscreen example, run on real hardware | Our best public building block; **no** CarPlay work; **no LICENSE file** |
| **ISUDAR V1/V2** | Hardware module (~€320–340) | Shipping, works | Fallback if software route stalls; external box, not software |
| d5t5.com / VDASH | Tools/docs | Older (P3-era) | Engineering mode, market settings, nav activation; some concepts carry over |
| Porsche QNX precedent | Forum RE | Done | Precedent: patched CarPlay resolution classes to fullscreen on QNX units |

### OpenIHU — what they have (per openihu.com)

- IHU security codes (generic across units)
- **SBL** — can load software/make changes on the IHU
- **Complete VBF reload files** for IHU and OS
- **Image of the internal drive** — mapping, applications, etc.
- **The executables, including Android Auto and CarPlay**
- Documentation, including how to activate engineering mode

Achieved: CarPlay filling the whole portrait display; phone navigation on the DIM
(needs 12.3" cluster + Sensus Navigation). They publicly state they are separate from
IHU Deployment and do not support it. GitHub `x119/OpenIHU` is a README-only
stub — the real material lives in their Discord. [Updated 2026-12-23: the repo
now carries `sdk/` (MIT) and `docs/carplay-fullscreen/` — see
`docs/updates/research-community-opensource-repos.md`] [Updated 2026-12-28:
the Discord has reopened — permanent invite on openihu.com; kit contents
unverified]

### Commercial product — key facts (ihudeployment.com, updated 2026-12-07)

- Software-only CarPlay receiver app running on the car's own IHU; no external box.
- IHU 3.0/3.1/3.2 supported at launch. **Requires CarPlay to be enabled on the car** —
  "not a bypass".
- Fullscreen center display; nav in DIM at Sensus-Nav resolution/aspect; auto-switching DIM.
- 45 fps center / 30 fps DIM on 3.1/3.2; 30/24 on 3.0.
- Lossless **wired** audio (44.1/48 kHz PCM), Now Playing + album art (center + DIM),
  Siri via car mic, steering-wheel/media-button controls, full climate controls stay
  available, two-finger touch + three-finger Now Playing gesture.
- OTA updates "depending on location/service"; sold+installed by independent partners at
  launch (e.g. VSHIN, Zhuhai); **self-install planned for later**; wireless CarPlay
  adapters "under consideration"; Android Auto and HUD on the roadmap.

### sls13n/sensus-sdk — what it gives us (cloned at `vendor/sensus-sdk`, gitignored)

- Reconstructed headers (`include/reconstructed/qivisystemui.h`), a `ce7-arm` import lib
  stub for `IVIExtension.dll`, and a shared runtime (`sdk/spa/`) implementing a
  metaobject-parity `SpaApplicationViewer` (33 properties / 104 methods / 32 signals),
  HMI bridge, and QML context objects.
- Examples: `minimal_app`, `helloworld_app` (prebuilt `HelloWorld.exe` included),
  `fullscreen_app` (probes `Viewer.openFullscreenView()` / page-group flow),
  `transparent_hole_app` (overlay surface, prebuilt exe included).
- Device logs in the docs show these ran on real hardware (`Z:\Temp\*.log`; IHU filesystem
  mounted as `Z:\HDD3`, deployed with an untracked `Invoke-CeAppDeploy.ps1`).
- Build recipe in repo: VS2008 (`vcvarsall x86`) + a Toradex Qt 5.1 CE7-ARM qmake, nmake.
- Known issues: BUG-001 (minimized→maximized restore delay; partially fixed, reopened),
  screenshot backend incomplete.
- **No LICENSE file** → legally, treat as reference/learning material; ask the author
  (GitHub @sls13n) before reusing code. The *facts* about the platform are not copyrightable,
  the implementation files are.
- Their last commit removed SpaComponents trees + deploy tooling from tracking
  ("external SPA assets … not provided or maintained by this project") — so no Volvo
  binaries in the repo; only their two self-built example EXEs.
- The OpenIHU SDK (x119/OpenIHU `sdk/`, MIT) builds on sensus-sdk without
  including it ("get it from its repository") and recommends it for the Qt view
  executable; sensus-sdk itself is unchanged (HEAD `ec6be7f`, 2026-12-28).

## Gap analysis for our goal

| Need | Status | Where it lives |
|---|---|---|
| Fullscreen app surface / shell contract | ✅ Solved (public) | sensus-sdk + stock navigation proof |
| CarPlay receiver stack (iAP2, MFi auth, decode, audio, touch) | ❌ Not public | OpenIHU Discord / the commercial product (closed) |
| IHU artifacts: SBL, VBF reloads, HDD image, stock CarPlay EXE | ❌ Not public | OpenIHU Discord |
| Device dev access (FS mount, logs, engineering mode) | ⚠️ Partially public | sls13n had it (method undocumented); OpenIHU docs; d5t5 (P3-era) |
| USB-installable update path | ❌ Needs RE | Stock updater handles maps; system level = VBF/VIDA; SBL flash |
| Build toolchain (CE7 ARM + Qt 5.1.1) | ⚠️ Known recipe | VS2008 + Toradex CE7 Qt build; verify availability/licensing |

## Legal & risk notes

- Reverse engineering a device you own for interoperability is permitted in NL/EU
  (Software Directive 2009/24/EC art. 5/6); **distributing** Volvo firmware/artifacts or
  modified binaries is a different matter — keep artifacts private, assume nothing ships.
- sensus-sdk has no license: reference-only until the author says otherwise.
- Bricking risk is real but recoverable: VBF/SBL reload exists (Worst case a dealer VIDA reload, which may flag modified configs).
- Warranty/insurance: modifying infotainment software; keep a stock image and be ready to
  restore before any dealer visit.
- Safety: reverse-camera path and climate controls must keep working; test parked only.
- The commercial product's EULA is unpublished; partner-only distribution at launch means redistribution
  terms are unknown — don't plan to share their product.

## Sources

- https://openihu.com/ · https://github.com/x119/OpenIHU · Discord invite on the site
- https://ihudeployment.com/ (commercial product; features/FAQ, updated 2026-12-07)
- https://github.com/sls13n/sensus-sdk (cloned: `vendor/sensus-sdk`)
- https://www.reddit.com/r/CarHacking/comments/uu00hd/ (SPA IHU hacking thread)
- https://www.reddit.com/r/Volvo/comments/1v4maaz/ (why no fullscreen CP/AA; engineer anecdote)
- https://www.reddit.com/r/Volvo/comments/1i1q017/ (fullscreen AA wish thread; ".exe resolution is configurable" claim)
- https://d5t5.com/wiki/ (engineering mode, market settings, VDASH)
- https://forums.spaycetech.com/ (IHU 3.0→3.2 swap, part numbers, VIDA market certificate)
- https://www.swedespeed.com/threads/openihu-full-screen-maps-for-sensus.711762/
- https://www.volvocars.com/us/support/ (map USB update procedure)
- ISUDAR module: isudar.com, Amazon B0FH25T4QN; volvo-forum.nl t=93916; torquelogic.de
