# Volvo Sensus (SPA) — software install tooling, map-update tooling & payload-format research

A collection of projects documenting how the Volvo Sensus infotainment system
delivers and installs its updates — update delivery, payload containers and
cryptography, IHU install behaviour, and the app SDK — with tooling and
findings meant to be reusable by anyone continuing this work.

- `docs/` — all documentation (see `docs/README.md` index), grouped by IHU domain:
  `docs/navigation/` (map delivery + containers), `docs/apps/` (the app SDK),
  `docs/updates/` (the update toolchain, stick contract and VBF payloads);
  every claim cited. The master plan, the research writeup and the architecture
  consolidation sit at `docs/PLAN.md`, `docs/RESEARCH.md` and
  `docs/ARCHITECTURE.md`.
- `tools/` — stdlib-only Python CLIs: download/update engine, `.enc`/NDS
  payload codec, VBF inspect/generate, FAT32 map-volume reader, cipher
  probes, and in-place network observation tooling (hotspot host, DNS/HTTP
  capture + interception, SMB/DNS/UDP probes) (see `tools/README.md`);
  `tools/sensus-cs/` is a .NET rewrite of the update tool (not built by CI).
- `scripts/` — traffic-observation variants A–E wrapping the network tools
  (see `scripts/README.md`).
- `apps/FileExport_app/` — custom Qt file-browser + export-to-USB app for
  the IHU (source; building needs the Windows toolchain, see its README).
- `emulation/` — a car-free test bench: a Windows CE 7 VM resembling the IHU,
  stand-ins for the missing parts, and install scripts for Linux, macOS and
  Windows (setup guide: `emulation/README.md`).
- `artifacts/` — gitignored binary keepers (downloads, decoded output,
  research sources).
- `tjs/` — public Volvo Technical Journals (TJs/TSBs) for the Sensus SPA IHU,
  cataloged in `tjs/README.md`; already-public NHTSA documents (the one binary
  exception to the "no binaries in git" rule below).

Primary goal: a tool-verified account of Sensus update delivery, payload
containers and the IHU's USB install contract — `docs/README.md` indexes the
findings, `tools/README.md` the tooling.

## Public and private

This repo is the public half of the project. Anything potentially harmful is
only available in the private version of the repo: some of the exploits there
are potentially harmful and legally wouldn't be allowed to be shared. This
repo carries only the legally neutral material — and car-identifying details
are withheld here too: no VIN, no plate, no MAC address, no model/trim/year
details, no owner device names — nothing that leads back to one specific car.

## AI assistance

Part of the work in this repo is done with the help of AI agents — carefully
orchestrated and reviewed: each task is scoped, agent output is reviewed before
it lands, and findings are checked against primary sources. Every claim in
`docs/` cites its source.

## OpenIHU

This repo was inspired by the work being done in the [OpenIHU](https://openihu.com)
project, and any research and progress here will be shared with the people in that
project. If you want to contribute, I recommend joining it.

The OpenIHU Discord server: [OpenIHU Discord](https://discord.com/invite/8p8sux64De)
The OpenIHU Website: [openihu.com](https://openihu.com)

## Contributing

Work goes through fork → branch → pull request; the maintainer reviews and
merges every PR.

- **Setup** — Python 3.9+, standard library only; no third-party packages in
  `tools/`. Tests: `python -m unittest discover -s tools/tests` (fast, offline).
- **Rules**
  - tools stay stdlib-only and CLI-shaped — except `tools/sensus-cs/` (.NET);
  - no binaries in git — research keepers live in the gitignored `artifacts/`
    (exceptions: the already-public NHTSA PDFs in `tjs/`, the tile art in
    `apps/FileExport_app/`);
  - docs: every claim cites its source and is marked *proven / inferred / open*;
  - commit messages: `area: summary` (e.g. `docs:`, `tools:`, `tests:`).
- **Car-dependent changes** — for changes touching IHU behaviour on hardware:
  field-testing is optional for contributors, but any *claimed* test result
  must come with evidence in the PR (logs, captures); the maintainer
  field-tests before merging.

## Credits

The code and writeups here are original work, but the research stands on
other people's efforts (each cited per-claim in `docs/`):

**Open-source tooling**

- [bwesterb/volvo-sensus16-maps](https://github.com/bwesterb/volvo-sensus16-maps) — independent Go downloader for the Sensus delivery channel (MIT); corroborated the stick layout
- [Sirse/VolvoTools](https://github.com/Sirse/VolvoTools) — Volvo tooling; its commit records the Volvo LZSS parameters
- [smartgauges/qvbf](https://github.com/smartgauges/qvbf) — VBF tool; LZSS constants identical to our 0x10 findings
- [bigunclemax/VBFeditor](https://github.com/bigunclemax/VBFeditor) — VBF editor; 0x10 decoding cross-referenced
- [EWYan/vbf-tool](https://github.com/EWYan/vbf-tool) — documents the 0x00/0x10 format-identifier semantics
- [gorgiaxx/vbf_extractor](https://github.com/gorgiaxx/vbf_extractor) — VBF extractor
- [consp/vbfdecode](https://github.com/consp/vbfdecode) — VBF decoder
- [daftracing/VBFlasher](https://github.com/daftracing/VBFlasher) — VBF flasher
- [dnicotra/hb2parser](https://github.com/dnicotra/hb2parser) — HB2 parser
- [autors/vbf-rs](https://github.com/autors/vbf-rs) — VBF tooling (Rust)
- [sls13n/sensus-sdk](https://github.com/sls13n/sensus-sdk) — WinCE 7 ARM executables + SDK sources; example apps ran on the hardware
- [OpenIHU](https://openihu.com) — engineering-mode and enablement material
- [x119/OpenIHU](https://github.com/x119/OpenIHU) — OpenIHU community repo: SDK (MIT) and full-screen CarPlay guides/patch scripts
- [sls13n/sensus-ihu](https://github.com/sls13n/sensus-ihu) — Windows CE utility collection for the IHU (registry, certificates, screenshots, touch, firewall)
- [sls13n/vcm-simulator](https://github.com/sls13n/vcm-simulator) — VCM WiFi-protocol simulator (state machine + protocol analysis)
- [sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7) — Qt 5.1.0 build scripts and patches for Toradex WinCE 7
- [Milek7/wince-qemu](https://github.com/Milek7/wince-qemu) — Windows CE 7 kernel image and board support for QEMU; the base of the bench VM in `emulation/`
- [aaayd/SPA-Theme-Tool](https://github.com/aaayd/SPA-Theme-Tool) — SPA head-unit VBF theme recolouring tool (PolyForm Noncommercial 1.0.0)
- [madboydwg/vbf-usb-pack](https://github.com/madboydwg/vbf-usb-pack) — USB-installable app packages (DATA/CDDB VBF) for the Sensus IHU (MIT); stick app-install route + version rule
- [avahi](https://www.avahi.org/) — mDNS ground truth; the answer wire format in `ihu-bonjour-smb-discovery.md` is byte-verified against it
- [mynetx/mib2-navi-psf](https://github.com/mynetx/mib2-navi-psf) — HERE NDS 2.5.4 `.psf` container RE (VW MIB2)
- [sapphire-bt/lcn2kai-decompress](https://github.com/sapphire-bt/lcn2kai-decompress) — Nissan Connect 3 block-container RE
- [gisarea forum](https://www.gisarea.com/forums/topic/7157) — CRYPTNAV thread, *what is HERE map encryption system?* (2017)
- [richard.burtons.org](https://richard.burtons.org/2021-04-26/allowing-map-modifications-on-nissan-connect/) — lcn-patcher, *Allowing map modifications on Nissan Connect*
- [nds.live](https://www.nds.live/specs) — NDS spec

**Forum and individual contributions**

- [Power6](https://www.swedespeed.com/threads/launching-into-orbit-spa-config-changes.663122) — Sensus HDD extraction offer (swedespeed thread 663122)
- [fasser](https://www.volvo4life.es/threads/hackeando-sensus.84710/) — P2-era PF00_SUBLOCKS firmware split (volvo4life.es thread 84710)
- [tasicky](https://microhacker.denkdose.de/viewtopic.php?t=169) — "VBF 2.4+ format" thread (MicroHacker forum)
- [I CAN Hack](https://icanhack.nl/knowledge-base/) — knowledge base ch. 16: LZSS background (citing Storer & Szymanski 1982)
- [fl.ru](https://www.fl.ru/projects/5351070/sobrat-vbf-fayl.html) — VBF CONVERT 5.2.0 header documentation
- [volvo-forums.org.uk](https://www.volvoforums.org.uk/) · [volvo-forum.nl](https://www.volvo-forum.nl/) · [spaycetech.com](https://www.spaycetech.com/orbit-faq/) · [volvotechinfo.com](https://www.volvotechinfo.com/vida) — threads cited throughout `docs/`

Every research note cites its sources inline; the fetched material is kept
under the gitignored `artifacts/` (`artifacts/research_sources/`,
`artifacts/research/`).

## Disclaimer

Unofficial project — not affiliated with, endorsed by, or sponsored by
Volvo, Apple, Google, Gracenote, or HERE. All other product and company
names (e.g. Microsoft Windows CE, Qt) are trademarks of their respective
owners and are used here for reference only.

This work is provided for **educational purposes**: to learn and document how
the Sensus IHU works and how it can be modified. The tools and scripts read
and write to your vehicle's infotainment unit — run them **at your own
risk**, as you are responsible for what you do to your car. Everything is
provided "as is", without warranty of any kind.
