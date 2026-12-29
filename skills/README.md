# Skills

Installable agent skills shipped with this repository. Each skill is a
subdirectory named after the skill containing a `SKILL.md` (YAML frontmatter
with at least `name` and `description`, then the body); deeper material lives
in a `references/` subdirectory next to it.

    skills/
      install.py              # installer, see below
      <name>/SKILL.md         # skill entry point
      <name>/references/*.md  # supporting detail

## Install / check

`skills/install.py` copies skills into an agent skills directory, so the
repository is the source of truth and installed copies stay disposable:

    python3 skills/install.py list
    python3 skills/install.py install [NAME ...] --dest DIR
    python3 skills/install.py check  [NAME ...] --dest DIR

`list` prints the skill names found here. `install` copies each selected skill
(default: all) into `--dest`, replacing an existing copy of that skill in
full. `check` compares installed copies against this repository and exits 1
when anything differs, so drift is caught before it misleads anyone.

## Content rules

Skill content in this folder is written to be publishable: generic procedures
only, no machine-identifying values and no workspace-specific directives.
Workspace-specific guidance lives outside the repository, in the agent's own
profile skills.
