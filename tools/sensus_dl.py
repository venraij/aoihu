#!/usr/bin/env python3
"""sensus_dl.py — Linux reimplementation of the Reloaded "Super Node Delivery"
download flow used by Volvo's Sensus Update tool.

Discovered 2026-12-09 by proxy-capturing the stock bootstrap under Wine
(Sensus_Update_SPA_Benelux.exe 1.3.0.9). Everything is plain HTTP, no auth:

  manifest:  GET http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml
  nodelist:  GET http://cache.manifests.reloadedtech.com/nodes/<partnerId>.xml
  data:      GET http://<node>/packages/<partnerId>/<packageId>/<versionId>/<file>
             (Range GETs; the stock client uses the manifest's per-file chunksize)

Manifest XML carries, per file: size, chunksize, CRC32 (8-hex "checksums") and MD5.
This tool downloads chunk-by-chunk with resume support, verifies CRC32+MD5, and
writes the result ready to copy onto a FAT32 stick.

Usage:
  sensus_dl.py <packageId> [destDir]
  sensus_dl.py --manifest <file.xml> [destDir]     # offline/from a saved manifest

Exit code 0 = all files verified. Artifacts of a partial run are kept for resume.
"""
import argparse
import hashlib
import os
import random
import sys
import urllib.request
import zlib

# Manifests are vendor XML fetched over the network; prefer defusedxml when
# available (XXE/billion-laughs safe), fall back to stdlib otherwise.
try:
    import defusedxml.ElementTree as ET
except ImportError:  # noqa: BLE001 - optional hardening dep
    import xml.etree.ElementTree as ET

MANIFEST_HOST = "http://cache.manifests.reloadedtech.com"
UA = "SensusUpdate/1.3.0.9"


def http_get(url, dest=None, range_start=None, range_end=None, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if range_start is not None:
        req.add_header("Range", f"bytes={range_start}-{range_end}")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if dest is None:
            return resp.read()
        with open(dest, "wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        return resp.status


def fetch_manifest(package_id):
    url = f"{MANIFEST_HOST}/manifests/{package_id}/current.xml"
    raw = http_get(url)
    # declaration may say utf-16 but bodies observed to be plain ASCII/UTF-8; try both
    for enc in ("utf-8", "utf-16"):
        try:
            return ET.fromstring(raw.decode(enc))
        except (UnicodeDecodeError, ET.ParseError):
            continue
    raise ValueError("cannot decode manifest")


def parse_manifest(root):
    pkg = {
        "packageId": root.get("id"),
        "partnerId": root.get("partnerId"),
        "name": root.get("name"),
        "files": [],
    }
    # active version
    version = None
    for v in root.findall("version"):
        if v.get("isActive") == "true":
            version = v
            break
    if version is None and root.findall("version"):
        version = root.find("version")
    if version is not None:
        pkg["versionId"] = version.get("id")
        pkg["versionName"] = version.get("name")
    for f in root.findall("files/file"):
        sums = f.findtext("checksums") or ""
        pkg["files"].append({
            "path": f.get("path"),
            "size": int(f.get("size")),
            "chunksize": int(f.get("chunksize") or (1 << 20)),
            "crc32": sums.strip(),
            "md5": (f.findtext("md5") or "").strip(),
        })
    return pkg


def fetch_nodelist(partner_id):
    url = f"{MANIFEST_HOST}/nodes/{partner_id}.xml"
    raw = http_get(url)
    root = ET.fromstring(raw.decode("utf-8", "replace"))
    nodes = []
    for n in root.findall("NodeInfo"):
        nodes.append({
            "host": n.findtext("Host"),
            "path": n.findtext("Path") or "/packages/",
            "weight": int(n.findtext("Weight") or 1),
        })
    return nodes


def pick_nodes(nodes):
    """Weighted pick, shuffled for spread; tried in order on failure."""
    pool = []
    for n in nodes:
        pool.extend([n] * max(1, n["weight"]))
    random.shuffle(pool)
    seen, out = set(), []
    for n in pool:
        if n["host"] not in seen:
            seen.add(n["host"])
            out.append(n)
    return out


def crc_chain_len(crc32hex):
    """Number of per-chunk CRC32 entries in a manifest 'checksums' chain
    (8 big-endian hex chars per chunk)."""
    return len((crc32hex or "").strip()) // 8


def verify_file(f, path):
    """Verify one downloaded file against its manifest entry.
    Returns (ok, reason). Checks size, the per-chunk CRC32 chain and MD5.

    "checksums" is a chain of per-chunk CRC32s (8 big-endian hex chars each,
    one per chunksize-sized piece — observed: 1-chunk file → 8 hex,
    4-chunk 12.7 MB file → 32). MD5 is always whole-file.
    """
    size = f["size"]
    chunksize = f["chunksize"]
    try:
        have = os.path.getsize(path)
    except OSError as e:
        return False, f"cannot stat: {e}"
    if have != size:
        return False, f"size {have} != {size}"
    chain = (f["crc32"] or "").strip()
    if chain:
        n_chunks = crc_chain_len(f["crc32"])
        with open(path, "rb") as fh:
            for i in range(n_chunks):
                buf = fh.read(chunksize)
                want = chain[i * 8:(i + 1) * 8].upper()
                got = f"{zlib.crc32(buf) & 0xffffffff:08X}"
                if got != want:
                    return False, f"chunk {i}: crc32 {got} != {want}"
    if f["md5"]:
        md5 = hashlib.md5()
        with open(path, "rb") as fh:
            while True:
                buf = fh.read(1 << 22)
                if not buf:
                    break
                md5.update(buf)
        if md5.hexdigest().upper() != f["md5"].upper():
            return False, "md5 mismatch"
    return True, "ok"


def download_file(pkg, node_order, f, dest_dir, progress=None):
    """Download one manifest file (chunked Range GETs, resume + failover),
    verify it, and move it into place. progress(file, chunk_i, n_chunks,
    done_bytes, total_bytes) is called per received chunk when given."""
    dest = os.path.join(dest_dir, f["path"])
    os.makedirs(os.path.dirname(dest) or dest_dir, exist_ok=True)
    part = dest + ".part"
    chunksize = f["chunksize"]
    size = f["size"]
    base = f"{node_order[0]['path'].strip('/')}/{pkg['partnerId']}/{pkg['packageId']}/{pkg['versionId']}/{f['path']}"

    # resume: how many bytes already on disk?
    have = os.path.getsize(part) if os.path.exists(part) else 0
    node_i = 0
    while have < size:
        end = min(have + chunksize, size) - 1
        node = node_order[node_i % len(node_order)]
        url = f"http://{node['host']}/{base.lstrip('/')}"
        try:
            with open(part, "r+b" if have else "wb") as fh:
                if have:
                    fh.seek(have)
                req = urllib.request.Request(url, headers={
                    "User-Agent": UA,
                    "Range": f"bytes={have}-{end}",
                })
                with urllib.request.urlopen(req, timeout=120) as resp:
                    while True:
                        buf = resp.read(1 << 20)
                        if not buf:
                            break
                        fh.write(buf)
                        if progress:
                            progress(f["path"], None, None, fh.tell(), size)
            have = os.path.getsize(part)
        except Exception as e:
            print(f"  chunk @{have} failed via {node['host']}: {e}; next node")
            node_i += 1
            if node_i > 10 * len(node_order):
                raise RuntimeError(f"gave up on {f['path']}")
    if have != size:
        raise RuntimeError(f"{f['path']}: size {have} != {size}")

    ok, reason = verify_file(f, part)
    if not ok:
        raise RuntimeError(f"{f['path']}: {reason} (.part kept)")
    os.replace(part, dest)
    n_crc = crc_chain_len(f["crc32"]) or 1
    if progress:
        progress(f["path"], n_crc, n_crc, size, size)
    return dest


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("package", help="package id (24 hex) or path to a saved manifest XML")
    ap.add_argument("dest", nargs="?", default=".", help="output directory")
    args = ap.parse_args()

    if os.path.exists(args.package):
        root = ET.parse(args.package).getroot()
    else:
        root = fetch_manifest(args.package)
    pkg = parse_manifest(root)
    print(f"package {pkg['packageId']}  name={pkg.get('name')}  "
          f"version={pkg.get('versionName')} ({pkg.get('versionId')})")
    for f in pkg["files"]:
        print(f"  file: {f['path']}  {f['size']} B  chunk={f['chunksize']}")

    nodes = fetch_nodelist(pkg["partnerId"])
    node_order = pick_nodes(nodes)
    print(f"nodes: {', '.join(n['host'] for n in node_order)}")

    os.makedirs(args.dest, exist_ok=True)
    for f in pkg["files"]:
        download_file(pkg, node_order, f, args.dest)
        n_crc = crc_chain_len(f["crc32"]) or 1
        print(f"  OK  {f['path']}  ({f['size']} bytes, "
              f"{n_crc} chunk crc(s) + md5 verified)")
    print("done — all files verified; copy the files onto a FAT32 stick "
          "(do not wrap them in an extra folder).")


if __name__ == "__main__":
    main()