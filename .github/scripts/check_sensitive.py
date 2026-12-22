#!/usr/bin/env python3
"""CI guard: no car-identifying details in the public repo.

The public mirror must not reveal which specific car this research was done on,
so anything potentially harmful stays in the private repo only. This script greps
the working tree (default) or the full git history (--history) and fails when it
finds car-identifying details.

What is checked — only values that IDENTIFY the car or its owner:
  * VIN, number plate, the unit's MAC (all three spellings), EUI-64 form, and the
    owner's name / device names. Model and trim information (V60, Twin Engine,
    MY2020, engine codes) is NOT car-identifying and is deliberately not checked.

How it stays private:
  * STRUCTURAL rules match a *class* of value with a pattern and store nothing
    specific — a VIN is matched as `YV` + 14 chars, a MAC as six hex pairs, a
    plate as two digit groups. The repo never contains the actual value, so it
    cannot be recovered by reading or decoding this file.
  * TARGETED rules (the owner name, the hotspot name) cannot be matched
    structurally — a name is just a name. They are base64-encoded below so they
    do not sit in plain text or a plaintext search index.

Permitted references live in a separate allowlist file, `.github/sensitive-allow.txt`
(one `rule<TAB>regex` per line), so legitimate mentions that are NOT this car —
another device's MAC, a truncated hash, a test fixture — do not fail the check,
and the allowlist stays auditable on its own. Run with --allow to print it.

Exit: 0 clean, 1 findings, 2 git/usage error.
Usage (from anywhere inside the repo):
  python3 .github/scripts/check_sensitive.py             # working tree
  python3 .github/scripts/check_sensitive.py --untracked # + untracked files
  python3 .github/scripts/check_sensitive.py --history   # + full branch history
  python3 .github/scripts/check_sensitive.py --allow     # print the allowlist
"""
import argparse
import base64
import os
import re
import subprocess
import sys

# Files that legitimately contain the patterns themselves: this script (the
# encoded targeted values), the workflow that invokes it, and the allowlist.
SKIP = {
    ".github/scripts/check_sensitive.py",
    ".github/workflows/sensitive-info.yml",
    ".github/sensitive-allow.txt",
}
ALLOW_FILE = ".github/sensitive-allow.txt"


def _d(s):
    """Base64-decode an encoded pattern string (see note above CHECKS)."""
    return base64.b64decode(s).decode()


# (name, PCRE, case-insensitive?). Structural rules store no car value; targeted
# rules are base64-encoded so this file does not spell them out. Permitted
# contexts live in ALLOW_FILE, keyed by these rule names.
CHECKS = [
    # --- structural: match the class, store nothing --------------------------
    ("VIN",         r"YV[A-HJ-NPR-Z0-9]{14}", False),
    ("MAC",         r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", False),
    # 12-hex run that is not pure digits (so byte sizes like 137211904000 pass)
    # and not preceded by a hyphen (so UUID tail groups like ...-3a323f0ee8f8 pass):
    ("MAC-compact", r"(?<![0-9a-f-])(?![0-9]{12}(?![0-9a-f]))[0-9a-f]{12}(?![0-9a-f])", False),
    ("EUI-64",      r"fe80::([0-9a-f]{4}:){2}[0-9a-f]{4}", True),
    ("plate",       r"[0-9]{2}-[A-Z]{2}-[0-9]{2}|[A-Z]{2}-[0-9]{2,3}-[A-Z]{2}", False),
    # --- targeted: irreducible values, encoded (see module docstring) --------
    ("owner-name",   _d("XGJuaWNrXGI="), True),
    ("hotspot-ssid", _d("[redacted]"), False),
]


def load_allow():
    """Read ALLOW_FILE -> {rule_name: [compiled_regex, ...]}."""
    allow = {}
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                          capture_output=True, text=True).stdout.strip()
    path = os.path.join(root, ALLOW_FILE)
    if not os.path.exists(path):
        return allow
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) < 2:
                continue
            name, regex = fields[0].strip(), fields[1].strip()
            if regex:
                allow.setdefault(name, []).append(re.compile(regex))
    return allow


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and r.returncode not in (0, 1):  # grep: 0 hit, 1 no hit, 2 error
        sys.exit(f"git {' '.join(args)} failed (rc={r.returncode}): "
                 f"{r.stderr.strip()}")
    return r


def scan(pattern, ci, history, untracked):
    """Yield (path, lineno, content, rev-or-None) for every hit of `pattern`."""
    args = ["grep", "-I", "-n", "-P", "-e", pattern]
    if ci:
        args.append("-i")
    if untracked and not history:
        args.append("--untracked")
    if history:
        args += git("rev-list", "HEAD").stdout.split()
    for line in git(*args).stdout.splitlines():
        if history:
            parts = line.split(":", 3)          # rev:path:line:content
            if len(parts) < 4:
                continue
            rev, path, lineno, content = parts[0][:7], parts[1], parts[2], parts[3]
        else:
            parts = line.split(":", 2)          # path:line:content
            if len(parts) < 3:
                continue
            rev, path, lineno, content = None, parts[0], parts[1], parts[2]
        if path in SKIP:
            continue
        yield path, lineno, content, rev


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--history", action="store_true",
                    help="also scan every commit reachable from HEAD")
    ap.add_argument("--untracked", action="store_true",
                    help="also scan untracked files (tree mode only)")
    ap.add_argument("--allow", action="store_true",
                    help="print the loaded allowlist and exit")
    args = ap.parse_args()

    git("rev-parse", "--show-toplevel")
    allow = load_allow()
    if args.allow:
        for name in sorted(allow):
            for r in allow[name]:
                print(f"{name}\t{r.pattern}")
        return 0

    nfiles = len(git("ls-files").stdout.split())
    ncommits = len(git("rev-list", "HEAD").stdout.split()) if args.history else 0

    # key: (check, path, content) -> set of commits it appears in (history mode)
    findings = {}
    for name, pat, ci in CHECKS:
        allow_res = allow.get(name, [])
        for path, lineno, content, rev in scan(pat, ci, args.history, args.untracked):
            if any(r.search(content) for r in allow_res):
                continue
            findings.setdefault((name, path, content.strip()), set()).add(rev or "-")

    scope = f"{nfiles} tracked files"
    if args.untracked:
        scope += " + untracked"
    if args.history:
        scope += f", {ncommits} commits"

    if findings:
        print(f"sensitive-info: {len(findings)} finding(s) in {scope}:",
              file=sys.stderr)
        for (name, path, content), revs in sorted(findings.items()):
            where = path if revs == {"-"} else f"{path} ({len(revs)} commits)"
            print(f"  [{name}] {where}: {content[:120]}", file=sys.stderr)
        return 1
    print(f"sensitive-info: clean ({scope})")
    return 0


if __name__ == "__main__":
    sys.exit(main())