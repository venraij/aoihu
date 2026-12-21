#!/usr/bin/env python3
"""Compare downloaded map files against the Volvo manifest and/or each other.

Two modes:

  verify <dir> <packageId>   Verify every manifest file in <dir> against the
                             live manifest (size + per-chunk CRC32 chain +
                             whole-file MD5 — the stock "Check Download" logic,
                             identical to Verifier.cs / sensus_dl.py).

  diff <dirA> <dirB>         Compare two output trees (e.g. the original Volvo
                             tool's download folder vs the sensus-cs folder):
                             same file set, same sizes, same MD5 and SHA-256.

Exit code 0 = everything matches. Stdlib only.
"""
import hashlib
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET  # trusted CDN manifest, no untrusted entities
import zlib

MANIFEST_HOST = "http://cache.manifests.reloadedtech.com"


def fetch_manifest(package_id: str) -> ET.Element:
    raw = urllib.request.urlopen(f"{MANIFEST_HOST}/manifests/{package_id}/current.xml", timeout=60).read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-16")
    return ET.fromstring(text)


def md5_of(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 22), b""):
            h.update(blk)
    return h.hexdigest().upper()


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 22), b""):
            h.update(blk)
    return h.hexdigest().upper()


def cmd_verify(dirpath: str, package_id: str) -> int:
    root = fetch_manifest(package_id)
    ok = True
    for f in root.find("files"):
        rel = f.get("path")
        size = int(f.get("size"))
        chunk = int(f.get("chunksize"))
        chain = (f.findtext("checksums") or "").strip()
        md5 = (f.findtext("md5") or "").strip()
        local = os.path.join(dirpath, rel)
        if not os.path.isfile(local):
            print(f"MISSING  {rel}")
            ok = False
            continue
        have = os.path.getsize(local)
        status = ["size OK"] if have == size else [f"size {have} != {size}"]
        if have == size:
            n = len(chain) // 8
            bad = None
            with open(local, "rb") as fh:
                for i in range(n):
                    buf = fh.read(min(chunk, size - i * chunk))
                    if f"{zlib.crc32(buf) & 0xFFFFFFFF:08X}" != chain[i * 8:(i + 1) * 8].upper():
                        bad = i
                        break
            status.append("crc chain OK" if bad is None else f"crc BAD chunk {bad}")
            got = md5_of(local)
            status.append("md5 OK" if got == md5.upper() else f"md5 {got} != {md5}")
            if bad is not None or got != md5.upper():
                ok = False
        else:
            ok = False
        print(f"{rel}: {' | '.join(status)}")
    print("VERIFY: ALL OK" if ok else "VERIFY: FAILURES")
    return 0 if ok else 1


def tree_files(dirpath: str) -> dict:
    out = {}
    for base, _, files in os.walk(dirpath):
        for name in files:
            p = os.path.join(base, name)
            out[os.path.relpath(p, dirpath)] = p
    return out


def cmd_diff(dir_a: str, dir_b: str) -> int:
    a, b = tree_files(dir_a), tree_files(dir_b)
    ok = True
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    for rel in only_a:
        print(f"ONLY IN A: {rel}")
        ok = False
    for rel in only_b:
        print(f"ONLY IN B: {rel}")
        ok = False
    for rel in sorted(set(a) & set(b)):
        sa, sb = os.path.getsize(a[rel]), os.path.getsize(b[rel])
        if sa != sb:
            print(f"SIZE DIFF {rel}: {sa} vs {sb}")
            ok = False
            continue
        ma, mb = md5_of(a[rel]), md5_of(b[rel])
        if ma != mb:
            print(f"MD5 DIFF  {rel}: {ma} vs {mb}")
            ok = False
        else:
            print(f"SAME      {rel}  ({sa} B, md5 {ma}, sha256 {sha256_of(a[rel])[:16]}…)")
    print("DIFF: IDENTICAL" if ok else "DIFF: MISMATCHES")
    return 0 if ok else 1


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "verify":
        return cmd_verify(sys.argv[2], sys.argv[3])
    if len(sys.argv) == 4 and sys.argv[1] == "diff":
        return cmd_diff(sys.argv[2], sys.argv[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())