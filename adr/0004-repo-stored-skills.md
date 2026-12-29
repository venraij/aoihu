# Store project skills in the repositories with an installer

Agent skills for this workspace lived only in the Hermes profile directory,
untracked by any repository. That made the accumulated operational knowledge
invisible to fresh clones, unreviewable, and unrecoverable outside this
machine, while the repositories already carry the tooling and documentation
the skills describe.

Decision: project skills live in `skills/` in BOTH repositories as identical,
public-clean copies — `skills/<name>/SKILL.md` plus `references/`, a folder
README, and a skills.sh-style installer (`skills/install.py
list|install|check --dest DIR`). `sensus-development` (app build, packaging,
deploy, VBF modifications, emulation bench) is the first skill stored this
way; the network/capture skill stays profile-only and carries the
workspace-specific directives that must not be published.

## What we adopt

- Layout: one directory per skill under `skills/`, each with a `SKILL.md` and
  optional `references/`; the folder carries a README documenting the
  installer.
- Installer: stdlib-only, offline, no dependencies. `install` replaces an
  installed copy in full, `check` reports drift and exits 1 on it, `list`
  prints the available skills. The destination is always explicit (`--dest`)
  — the repo does not guess where an agent keeps its skills.
- Content standard: identical bytes in both repositories (new files tracked in
  both join the shared sync set automatically, since that set is the
  intersection of tracked files); authored public-clean from the start —
  reference-vehicle phrasing, no workspace-specific directives, no
  capture-experiment vocabulary.
- Tests: the installer is covered by an offline test in `tools/tests/`.

## Considered options

- Keep skills profile-only: rejected — unreviewable, unversioned, invisible
  to fresh clones, and unrecoverable if the profile directory is lost.
- Symlink the profile entries into the repositories: rejected — a symlink
  makes the profile the source of truth again and couples two layouts that
  update on different schedules; a copy plus `check` keeps drift visible.
- Divergent copies (a sanitized public variant): rejected — doubles the
  maintenance and needs a permanent EXCLUDE entry; authoring clean once is
  cheaper than scrubbing forever.
- Wait for the emulation work to merge first: rejected — the skill documents
  the emulation layout, so the skills branch is stacked on that branch and
  merges with it.

## Open items

- The skills.sh `npx skills add` installer may accept this repository layout
  directly; unverified. Our own installer is the authoritative path.
- Whether a future skill needs workspace-specific content that cannot be made
  public-clean — if so, it stays profile-only like the network skill.

## Consequences

Skill edits are normal repository changes: branch, commit, review, mirror to
the public repo in the same change set, and re-run the sync check. Installing
is one command; after edits, the installer's `check` reports stale copies.
The profile skills directory holds installed copies that the repositories can
recreate at any time.
