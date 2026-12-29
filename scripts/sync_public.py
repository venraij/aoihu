#!/usr/bin/env python3
"""One-way sync: aoihu-lab -> aoihu (public).

Shared tooling (everything tracked in both repos) is copied lab -> public;
the curated docs are never touched. Run with --check to see drift, --apply
to sync (runs the public test suite, then commits; --push to publish).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent          # .../aoihu/lab
PUBLIC = LAB.parent / "public"

# Hand-maintained in the public repo: lab versions hold findings that must not
# be published. Extending the public doc set is a manual decision, not a sync.
# Files that must never be copied between the repos, even where the path exists
# in both: curated docs, each repo's own AGENTS.md, and the two docs-layout
# tests (each encodes its own repo's layout — lab keeps docs/PLAN.md,
# docs/RESEARCH.md and docs/ARCHITECTURE.md at docs/ root).
EXCLUDE = {
    "README.md",
    "AGENTS.md",
    "docs/README.md",
    "tools/README.md",
    "docs/apps/README.md",
    "docs/navigation/README.md",
    "docs/updates/README.md",
    "docs/apps/sensus-app-sdk.md",
    "docs/updates/sensus-update-tool-analysis.md",
    "docs/updates/research-ihu-log-export.md",
    "tools/tests/test_doc_links.py",
}
# Files under these paths may exist only in the public repo; absence in lab is not drift.
# Those that lab does track, such as .github/workflows/emulation.yml, are shared as usual.
PUBLIC_ONLY_PREFIXES = (".github/", ".githooks/", "LICENSE", ".gitattributes")
PUBLIC_ONLY = {"docs/updates/" "ihu-bonjour-smb-discovery.md"}


def tracked(repo):
    out = subprocess.run(["git", "-C", str(repo), "ls-files"],
                         capture_output=True, text=True, check=True)
    return set(out.stdout.split())


def shared_set():
    return sorted((tracked(LAB) & tracked(PUBLIC)) - EXCLUDE)


def drifted(paths):
    out = []
    for rel in paths:
        src, dst = LAB / rel, PUBLIC / rel
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            out.append(rel)
    return out


def stale_in_public():
    """Shared-looking files present in public but deleted in lab."""
    lb, pb = tracked(LAB), tracked(PUBLIC)
    return sorted(p for p in pb - lb
                  if p not in EXCLUDE and p not in PUBLIC_ONLY
                  and not p.startswith(PUBLIC_ONLY_PREFIXES))


def run_tests():
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tools/tests"],
                          cwd=PUBLIC, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="report drift, change nothing")
    ap.add_argument("--apply", action="store_true", help="copy, test, commit")
    ap.add_argument("--push", action="store_true", help="push the public repo too")
    args = ap.parse_args()
    if not (args.check or args.apply):
        ap.error("nothing asked for: use --check or --apply")

    paths = shared_set()
    print(f"shared paths: {len(paths)} (excluded curated docs: {len(EXCLUDE)})")

    stale = stale_in_public()
    if stale:
        print("DELETED IN LAB, STILL IN PUBLIC (remove by hand, this script will not):")
        for p in stale:
            print(f"  {p}")

    out = drifted(paths)
    if not out:
        print("in sync: every shared file is byte-identical")
        return 0
    print(f"drift: {len(out)}")
    for p in out:
        print(f"  {p}")
    if args.check:
        return 1

    for rel in out:
        dst = PUBLIC / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(LAB / rel), str(dst))

    r = run_tests()
    if r.returncode != 0:
        for line in (r.stderr or r.stdout).splitlines()[-25:]:
            print(line)
        print("TESTS FAILED -- public tree left dirty but uncommitted; fix lab first.")
        return 1
    print("tests:", r.stderr.strip().splitlines()[-1])

    sha = subprocess.run(["git", "-C", str(LAB), "rev-parse", "--short", "HEAD"],
                         capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "-C", str(PUBLIC), "add", "-A"], check=True)
    msg = f"chore: sync shared tooling from aoihu-lab {sha}"
    subprocess.run(["git", "-C", str(PUBLIC), "commit", "-m", msg], check=True)
    if args.push:
        subprocess.run(["git", "-C", str(PUBLIC), "push", "origin", "main"], check=True)
    else:
        print("committed in public (not pushed); rerun with --push to publish")
    return 0


if __name__ == "__main__":
    sys.exit(main())
