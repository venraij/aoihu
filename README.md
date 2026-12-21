# Volvo Sensus (SPA) — software install tooling, map-update tooling & payload-format research

A collection of projects documenting how the Volvo Sensus infotainment system
delivers and installs its updates — update delivery, payload containers and
cryptography, IHU install behaviour, and the app SDK — with tooling and
findings meant to be reusable by anyone continuing this work.

- `docs/` — all documentation (see `docs/README.md` index), grouped by IHU domain:
  `docs/navigation/` (map delivery + containers), `docs/apps/` (the app SDK),
  `docs/updates/` (the update toolchain, stick contract and VBF payloads);
  every claim cited. The master plan and the research writeup sit at
  `docs/PLAN.md` and `docs/RESEARCH.md`.
- `tools/` — stdlib-only Python CLIs: download/update engine, `.enc`/NDS
  payload codec, VBF inspect/generate, FAT32 map-volume reader, cipher
  probes, and in-place network observation tooling (hotspot host, DNS/HTTP
  capture + interception, SMB/DNS/UDP probes) (see `tools/README.md`);
  `tools/sensus-cs/` is a .NET rewrite of the update tool (not built by CI).
- `scripts/` — traffic-observation variants A–E wrapping the network tools
  (see `scripts/README.md`).
- `apps/FileExport_app/` — custom Qt file-browser + export-to-USB app for
  the IHU (source; building needs the Windows toolchain, see its README).
- `artifacts/` — gitignored binary keepers (downloads, decoded output,
  research sources).
- `tjs/` — public Volvo Technical Journals (TJs/TSBs) for the Sensus SPA IHU,
  cataloged in `tjs/README.md`; already-public NHTSA documents (the one binary
  exception to the "no binaries in git" rule below).

Primary goal: a tool-verified account of Sensus update delivery, payload
containers and the IHU's USB install contract — `docs/README.md` indexes the
findings, `tools/README.md` the tooling.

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
other people's efforts:

- **Volvo Car Corporation** — the Sensus SPA system and its stock
  `Sensus Update.exe` tool, the delivery endpoints
  (`sensusupdate.volvocars.com`, manifest CDN `cache.manifests.reloadedtech.com`),
  the public Technical Journals cataloged in `tjs/`, the NHTSA documents, and
  the official support/download pages (Gracenote, voice, maps).
- **HERE and Melco** — the map data and market map images documented under
  `docs/navigation/` (map licensing remains Volvo's/HERE's).
- **Gracenote** — the VBF voice-file format analysed in `docs/updates/`.
- **Open-source tooling** (each cited per-claim in `docs/`):
  `bwesterb/volvo-sensus16-maps` — independent Go downloader for the delivery
  channel (MIT), corroborated the stick layout; the VBF community that made
  the 0x10 payload codec solvable — Sirse/VolvoTools (Volvo LZSS parameters),
  smartgauges/qvbf and bigunclemax/VBFeditor (0x10 decoding), EWYan/vbf-tool
  (0x00/0x10 semantics), plus gorgiaxx/vbf_extractor, consp/vbfdecode,
  daftracing/VBFlasher, dnicotra/hb2parser and autors/vbf-rs;
  `sls13n/sensus-sdk` — WinCE 7 ARM executables + SDK sources (the example
  apps ran on the hardware); OpenIHU (openihu.com) — engineering-mode and
  enablement material; avahi — mDNS ground truth (the answer wire format in
  `docs/updates/ihu-bonjour-smb-discovery.md` is byte-verified against it);
  and the public relatives of the NDS-family container — mynetx/mib2-navi-psf,
  sapphire-bt/lcn2kai-decompress, gisarea/Bosch CRYPTNAV, and the NDS spec at
  nds.live.
- **Forum and individual contributions** — Power6/OrBit's Sensus HDD
  extraction offer (swedespeed), fasser's P2-era PF00_SUBLOCKS firmware split
  (volvo4life.es), MicroHacker's "VBF 2.4+ format" notes, I CAN Hack's
  knowledge base (ch. 16 — LZSS background, citing Storer & Szymanski 1982),
  the fl.ru VBF CONVERT header documentation, and the volvo-forums.org.uk /
  volvo-forum.nl / spaycetech.com / volvotechinfo.com threads cited
  throughout `docs/`.

Every research note cites its sources inline; the fetched material is kept
under the gitignored `artifacts/` (`artifacts/research_sources/`,
`artifacts/research/`).
