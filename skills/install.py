#!/usr/bin/env python3
"""Install the agent skills shipped in this repository.

Skills are the immediate subdirectories of this script's directory that
contain a SKILL.md.

Usage:
  python3 skills/install.py list
  python3 skills/install.py install [NAME ...] --dest DIR
  python3 skills/install.py check  [NAME ...] --dest DIR

`install` copies each skill into DEST (replacing an existing copy in full);
`check` compares installed copies against the repository and prints drift
lines, exiting 1 when any drift is found.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent


def _discover():
    return sorted(p.name for p in SKILLS_DIR.iterdir()
                  if p.is_dir() and (p / "SKILL.md").is_file())


def _hashes(root):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def cmd_list():
    return _discover()


def cmd_install(names, dest):
    known = _discover()
    selected = names or known
    for name in selected:
        if name not in known:
            raise SystemExit(f"unknown skill: {name}")
        target = Path(dest) / name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(SKILLS_DIR / name, target)
    return selected


def cmd_check(names, dest):
    known = _discover()
    selected = names or known
    problems = []
    for name in selected:
        if name not in known:
            raise SystemExit(f"unknown skill: {name}")
        src, dst = SKILLS_DIR / name, Path(dest) / name
        if not dst.is_dir():
            problems.append(f"{name}: not installed")
            continue
        sh, dh = _hashes(src), _hashes(dst)
        for f in sorted(set(sh) - set(dh)):
            problems.append(f"{name}: missing in dest: {f}")
        for f in sorted(set(dh) - set(sh)):
            problems.append(f"{name}: extra in dest: {f}")
        for f in sorted(set(sh) & set(dh)):
            if sh[f] != dh[f]:
                problems.append(f"{name}: differs: {f}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["list", "install", "check"])
    parser.add_argument("skills", nargs="*", help="skill names; default: all")
    parser.add_argument("--dest", help="agent skills directory (required for install/check)")
    args = parser.parse_args(argv)
    if args.command == "list":
        for name in cmd_list():
            print(name)
        return 0
    if not args.dest:
        parser.error("--dest is required for install/check")
    if args.command == "install":
        cmd_install(args.skills, args.dest)
        print(f"installed: {', '.join(args.skills or cmd_list())}")
        return 0
    problems = cmd_check(args.skills, args.dest)
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
