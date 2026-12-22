#!/usr/bin/env python3
"""CI guard: no car-identifying details in the public repo.

Checks tracked files (working tree) and, with --history, every commit reachable
from HEAD, for patterns that lead back to one specific car: VIN, the unit's
client MAC, owner device names, the model/trim/year spec, number plates. Lines
that also match an allowed citation context (genuine references to other
sources) pass.

This file is the only place the patterns are spelled out, so it (and the
workflow that runs it) is skipped by the scan.

Exit: 0 clean, 1 findings, 2 git/usage error.
Usage (from anywhere inside the repo):
  python3 .github/scripts/check_sensitive.py             # working tree
  python3 .github/scripts/check_sensitive.py --untracked # + untracked files
  python3 .github/scripts/check_sensitive.py --history   # + full branch history
"""
import argparse
import re
import subprocess
import sys

SKIP = {
    ".github/scripts/check_sensitive.py",
    ".github/workflows/sensitive-info.yml",
}

# (name, PCRE, case-insensitive?, allow-PCRE-or-None). A hit line passes when
# it also matches `allow` — a citation of another source, not our car spec.
CHECKS = [
    ("VIN",          r"YV[A-HJ-NPR-Z0-9]{14}", False, None),
    ("unit MAC",     r"[redacted]", True, None),
    ("owner name",   r"\bnick\b", True, None),
    ("hotspot SSID", r"[redacted]", False, None),
    ("trim/engine",  r"Twin Engine|B4204T", False, r"Twin Engine = B4204T46/T45"),
    ("model-year",   r"MY2020(?![+p])|V60 T6", False, None),
    ("manual cite",  r"MY20 V60(?![ ][Oo]wner)", False, None),
    ("plate",        r"[0-9]{2}-[B-Z]{2}-[0-9]{2}|[B-Z]{2}-[0-9]{2,3}-[B-Z]{2}",
     False, None),
]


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
    args = ap.parse_args()

    git("rev-parse", "--show-toplevel")
    nfiles = len(git("ls-files").stdout.split())
    ncommits = len(git("rev-list", "HEAD").stdout.split()) if args.history else 0

    # key: (check, path, content) -> set of commits it appears in (history mode)
    findings = {}
    for name, pat, ci, allow in CHECKS:
        allow_re = re.compile(allow) if allow else None
        for path, lineno, content, rev in scan(pat, ci, args.history, args.untracked):
            if allow_re and allow_re.search(content):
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
