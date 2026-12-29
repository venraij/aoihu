"""Docs layout guard: the domain folders are exactly the agreed buckets, every
``docs/...md`` token anywhere in the repo resolves to a real file, the docs
index lists each doc exactly once, and every bucket has a README that indexes
its own notes exactly once. Stdlib only; runs under
``python -m unittest discover -s tools/tests``.
"""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCS = os.path.join(REPO, "docs")
BUCKETS = {"navigation", "apps", "updates"}
ROOT_DOCS = {"README.md", "PLAN.md", "RESEARCH.md", "ARCHITECTURE.md"}
EXPECTED = [
    "docs/ARCHITECTURE.md",
    "docs/README.md",
    "docs/PLAN.md",
    "docs/RESEARCH.md",
    "docs/apps/sensus-app-sdk.md",
    "docs/navigation/bmp-key.md",
    "docs/navigation/dbinfo-me-keystream.md",
    "docs/navigation/map-image-fat32.md",
    "docs/navigation/nds-container.md",
    "docs/navigation/sha256sums-format.md",
    "docs/updates/capture-analysis.md",
    "docs/updates/ihu-bonjour-smb-discovery.md",
    "docs/updates/ihu-connected-services-dns.md",
    "docs/updates/ihu-file-export-design.md",
    "docs/updates/ihu-inplace-access.md",
    "docs/updates/ihu-usb-contract.md",
    "docs/updates/research-app-install-server.md",
    "docs/updates/research-bonjour-smb-ports.md",
    "docs/updates/research-community-opensource-repos.md",
    "docs/updates/research-ihu-cpu-configuration.md",
    "docs/updates/research-custom-app-vbf-file-export.md",
    "docs/updates/research-ihu-dumps-executables-spa.md",
    "docs/updates/research-ihu-files-shared-online.md",
    "docs/updates/research-ihu-log-export.md",
    "docs/updates/research-no-mechanical-file-export.md",
    "docs/updates/research-openihu-engmode.md",
    "docs/updates/research-powervr-rogue-precision.md",
    "docs/updates/research-usb-install-package.md",
    "docs/updates/sensus-update-tool-analysis.md",
    "docs/updates/vbf-0x10-codec.md",
    "docs/updates/vbf-ihu-install.md",
]
TOKEN = re.compile(r"docs/[A-Za-z0-9_./-]+\.md")
ROW = re.compile(r"^\| `([A-Za-z0-9._-]+\.md)`")
SKIP_DIRS = {".git", "__pycache__", "artifacts", "vendor", ".hermes"}


def walk():
    for root, dirs, files in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith((".md", ".py", ".json", ".sh")):
                yield os.path.join(root, name)


class DocLinks(unittest.TestCase):
    def test_expected_docs_exist(self):
        missing = [p for p in EXPECTED if not os.path.isfile(os.path.join(REPO, p))]
        self.assertEqual(missing, [])

    def test_no_files_directly_in_docs_or_unknown_bucket(self):
        bad = []
        for entry in os.listdir(DOCS):
            path = os.path.join(DOCS, entry)
            if os.path.isdir(path):
                if entry not in BUCKETS:
                    bad.append(f"dir {entry}")
            elif entry not in ROOT_DOCS:
                bad.append(f"file {entry}")
        self.assertEqual(bad, [])

    def test_every_docs_token_resolves(self):
        here = os.path.abspath(__file__)
        broken = []
        for path in walk():
            if os.path.abspath(path) == here:
                continue
            with open(path, encoding="utf-8", errors="strict") as fh:
                for lineno, line in enumerate(fh, 1):
                    for token in TOKEN.findall(line):
                        if not os.path.isfile(os.path.join(REPO, token)):
                            broken.append(f"{os.path.relpath(path, REPO)}:{lineno}: {token}")
        self.assertEqual(broken, [])

    def test_index_lists_each_doc_once(self):
        rows = []
        with open(os.path.join(DOCS, "README.md"), encoding="utf-8") as fh:
            for line in fh:
                m = ROW.match(line)
                if m:
                    rows.append(m.group(1))
        on_disk = sorted(
            [f for f in os.listdir(DOCS)
             if f.endswith(".md") and f != "README.md"
             and os.path.isfile(os.path.join(DOCS, f))]
            + [f for d in os.listdir(DOCS)
               if os.path.isdir(os.path.join(DOCS, d))
               for f in os.listdir(os.path.join(DOCS, d))
               if f.endswith(".md") and f != "README.md"]
        )
        self.assertEqual(len(rows), len(set(rows)))
        self.assertEqual(sorted(rows), on_disk)

    def test_bucket_readme_present(self):
        missing = [f"docs/{b}/README.md" for b in sorted(BUCKETS)
                   if not os.path.isfile(os.path.join(DOCS, b, "README.md"))]
        self.assertEqual(missing, [])

    def test_bucket_indexes_list_their_notes_once(self):
        for b in sorted(BUCKETS):
            bdir = os.path.join(DOCS, b)
            rows = []
            with open(os.path.join(bdir, "README.md"), encoding="utf-8") as fh:
                for line in fh:
                    m = ROW.match(line)
                    if m:
                        rows.append(m.group(1))
            notes = sorted(f for f in os.listdir(bdir)
                           if f.endswith(".md") and f != "README.md")
            self.assertEqual(len(rows), len(set(rows)), f"{b}: duplicate rows")
            self.assertEqual(sorted(rows), notes, f"{b}: rows != notes on disk")


if __name__ == "__main__":
    unittest.main()
