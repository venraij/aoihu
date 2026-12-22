# AGENTS.md — instructions for agents working in this repo

This is the **public** repo of the Volvo Sensus (SPA) research workspace: the
curated, legally neutral publishing layer — update delivery, payload containers
and cryptography, IHU install behaviour, the app SDK, and reusable tooling. A
sibling **lab** repo (a separate git repo, not present in this clone) holds the
working internals; shared tooling is copied lab → public by
`scripts/sync_public.py`, while curated docs are hand-authored and never
touched by the sync. Humans start at `README.md`; agents start here.

Master plan: `docs/PLAN.md`; background: `docs/RESEARCH.md`; consolidated
architecture: `docs/ARCHITECTURE.md`. Every claim in `docs/` is cited — keep
that standard.

## Repo layout

- `docs/` — curated documentation; `docs/README.md` is the index. Root docs:
  README/PLAN/RESEARCH/ARCHITECTURE; buckets exactly `navigation/`, `apps/`,
  `updates/` (guard-enforced — a new bucket needs the test's `BUCKETS` set
  edited).
- `tools/` — stdlib-only Python CLIs and `tools/sensus-cs/` (the .NET
  update-tool port; not built by CI). See `tools/README.md`.
- `scripts/` — traffic-observation variants A–E and `sync_public.py`. See
  `scripts/README.md`.
- `tjs/` — public Volvo Technical Journals (Sensus-on-SPA scope only).
- `apps/FileExport_app/` — the custom Qt file-browser + export-to-USB app.
- `usb-package/` — USB install packages (structure tracked, `*.vbf` ignored).
- `.github/` — CI (PUBLIC_ONLY: never synced from the lab repo). `artifacts/`,
  `vendor/` — gitignored.
- `.githooks/` — pre-commit privacy guard (PUBLIC_ONLY). Enable per clone:
  `git config core.hooksPath .githooks`.

## Verify commands

- Full suite, from the repo root:
  `PYTHONPATH= python3 -m unittest discover -s tools/tests`. Empty
  `PYTHONPATH=` is mandatory (a stray `tools` package on it shadows the
  repo's). No pytest.
- Sync drift: `python3 scripts/sync_public.py --check` → expect "in sync:
  every shared file is byte-identical", RC=0. Read the FULL output.
- CI: `.github/workflows/tests.yml` runs the suite. It needs the
  `actions/checkout@v5` step (Actions workspaces start empty — without it
  discovery fails) and `runs-on: ubuntu-22.04` (setup-python has no 3.9 build
  for ubuntu-latest). Reading CI: `gh pr checks N` / `gh run view <id>
  --log-failed`.
- Sensitive-info guard: `.github/scripts/check_sensitive.py` flags anything
  leading back to one specific car (VIN, unit MAC, owner device names,
  model/trim/year spec, plates); allowed citation lines pass. The
  `.githooks/pre-commit` hook runs it in tree mode (enable per clone:
  `git config core.hooksPath .githooks`); CI re-runs it with `--history`
  on push/PR. Verify locally: `python3 .github/scripts/check_sensitive.py
  [--history]` → expect "clean", RC=0.

## Conventions

- Commits: lab and public are separate git repos — commit each separately.
- Sync direction is lab → public. Files tracked in BOTH repos and NOT in
  EXCLUDE stay byte-identical; a public-only edit to one gets reverted by the
  next `--apply` unless mirrored into the lab copy first. `AGENTS.md` is in
  EXCLUDE — each repo carries its own specialized version;
  `docs/apps/sensus-app-sdk.md` and
  `docs/updates/sensus-update-tool-analysis.md` diverge by design too (lab
  working vocabulary vs public scrub). EXCLUDE edits mirror identically to
  both copies of `scripts/sync_public.py`.
- Decoded outputs carry content-based extensions (`.sqlite`/`.ini`/`.txt`/`.bin`
  — `vbf_inspect.content_extension`); keep decoded output trees
  self-describing (a README alongside explaining each file).
- Doc guard (`tools/tests/test_doc_links.py`): every `docs`-prefixed `.md`
  token in the tree must resolve inside THIS repo — never reference lab-only
  paths with a `docs/` prefix. A new doc must be indexed exactly once as a
  table row in BOTH its bucket README and `docs/README.md` (a bullet in a
  reading-order list does not count).
- Publishing is hand-authored: write a new public doc directly into the right
  `docs/<bucket>/` directory — the sync never copies curated docs. Keep the
  framing legally neutral: no honeypot/MITM/attack/bypass vocabulary in
  shared tools or public docs (shared code syncs byte-identical, so prefer
  `*_responder`-style names); publish the mechanism + proof grade, not the
  operational machinery.
- Findings: label proven / inferred / open; cite public URLs, never local
  artifacts; link a finding from the open question it answers inside the
  curated doc that asks it.
- README 'Credits': credit only other people's work the research relied on,
  each linked to its original source; drop vendor/platform bullets.
- `patch` strips the edited file's trailing newline — re-append it before the
  sync check.

## Boundaries

Ask first:
- Publishing a new public doc, or editing the EXCLUDE set.
- Editing shared-set files (mirror into lab + `--check`).
- Any push. On a rejected push (the remote may carry commits your clone lacks):
  fetch, inspect `git log HEAD..origin/main`, rebase; if the diverged file is
  in the shared set, copy it public → lab and commit in lab BEFORE pushing
  both.

Never:
- Expect the sync to touch curated docs — it only copies shared tooling.
- Cite lab-only paths with a `docs/` prefix, or local artifact paths in
  public docs.
- Commit secrets.
- Run the suite without the empty `PYTHONPATH=`.

## Pointers

- `docs/README.md` — the full index. `docs/PLAN.md` — master plan.
  `docs/RESEARCH.md` — background. `docs/ARCHITECTURE.md` — architecture.
- `tools/README.md`, `scripts/README.md` — tooling and variant inventories.
