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
