#!/usr/bin/env python3
"""sha256sums.py — Sensus map-volume SHA256SUMS manifests.

Two shapes exist (docs/navigation/sha256sums-format.md):

* Europe installed volume root ``SHA256SUMS.TXT`` — 577 ASCII records,
  ';'-separated, 10 fields::

      tree;market;package;region;category;name;date;time;size;sha256

  ``tree`` = MAP_DATA for all 577.  ``package``: EU_904 (560 map-data
  records, 16 regional updates EU_UR###_##-## with 22–49 members each),
  WOM_900 (7 voice-package files), APP_999 (3 voice extensions: JVIEWM/
  SPEECHM/PRODUCT), APL (1), '' (6 root files incl. DBINFO.ME).
  ``region``: EU_UR###_##-## / NUANCE (voice) / NDS / EXTENSION / ''.
  The 18 ``ROOT.NDS`` records (81,920 B each) are per-region/per-package
  SQLite container roots.  Hashes cover the *installed* content, not the
  container bytes (docs/navigation/sha256sums-format.md).

* Stick ``sha256sums.txt.enc`` (Benelux zip member) — 8-byte XOR (NDS key
  921bb96a64e019af), 4,104 B body + 8 B trailer.  The body is 512 × 8 B
  slots + 8 B tail; the slot format is not yet decoded (see the research doc).

Stdlib only:
    sha256sums.py parse FILE            # records + summary table
    sha256sums.py verify FILE DIR       # check files in DIR against records
    sha256sums.py slots FILE            # 8-byte slot view (.enc bodies)
"""
import argparse
import hashlib
import os
from collections import Counter
from collections import namedtuple

Record = namedtuple('Record', 'tree market package region category name '
                              'date time size sha256')

FIELDS = Record._fields


def parse(path):
    """Parse a ';'-separated SHA256SUMS manifest -> list[Record]."""
    with open(path, 'rb') as fh:
        data = fh.read()
    recs = []
    for line in data.split(b'\n'):
        line = line.rstrip(b'\r')
        if not line:
            continue
        parts = line.split(b';')
        if len(parts) != len(FIELDS):
            raise ValueError(f'expected {len(FIELDS)} fields, got {len(parts)}: '
                             f'{line[:60]!r}')
        tree, market, package, region, category, name, date, time_, size, sha = parts
        recs.append(Record(
            tree=tree.decode(), market=market.decode(), package=package.decode(),
            region=region.decode(), category=category.decode(),
            name=name.decode(), date=date.decode(), time=time_.decode(),
            size=int(size), sha256=sha.decode()))
    return recs


def verify(path, directory):
    """Check files in `directory` against the records in `path`.

    Returns (matched, size_mismatch, hash_mismatch, missing)."""
    recs = parse(path)
    present = {}
    for fn in os.listdir(directory):
        present[fn.upper()] = os.path.join(directory, fn)
    matched = sz_mm = hash_mm = missing = 0
    for r in recs:
        p = present.get(r.name.upper())
        if p is None:
            missing += 1
            continue
        size = os.path.getsize(p)
        if size != r.size:
            sz_mm += 1
            continue
        h = hashlib.sha256()
        with open(p, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 22), b''):
                h.update(chunk)
        if h.hexdigest() == r.sha256:
            matched += 1
        else:
            hash_mm += 1
    return matched, sz_mm, hash_mm, missing


def slots(data):
    """Split into 8-byte slots (last may be partial)."""
    return [data[i:i + 8] for i in range(0, len(data), 8)]


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('parse'); p.add_argument('file')
    p = sub.add_parser('verify'); p.add_argument('file'); p.add_argument('dir')
    p = sub.add_parser('slots'); p.add_argument('file'); p.add_argument('--limit', type=int, default=512)
    args = ap.parse_args()

    if args.cmd == 'parse':
        recs = parse(args.file)
        trees = Counter(r.tree for r in recs)
        regions = Counter(r.region for r in recs if r.region)
        pkgs = Counter(r.package for r in recs)
        total = sum(r.size for r in recs)
        print(f'{args.file}: {len(recs)} records, {total:,} B total')
        print(f'\ntrees ({len(trees)}):')
        for t, c in trees.most_common():
            tsz = sum(r.size for r in recs if r.tree == t)
            print(f'  {t:<12} {c:>4} records  {tsz:>15,} B')
        print(f'\nregions ({len(regions)}):')
        for g, c in regions.most_common(8):
            print(f'  {g:<28} {c:>4}')
        print(f'\npackages ({len(pkgs)}):')
        for k, c in pkgs.most_common(8):
            print(f'  {k:<12} {c:>4}')
        return

    if args.cmd == 'verify':
        matched, sz_mm, hash_mm, missing = verify(args.file, args.dir)
        print(f'{args.file} vs {args.dir}:')
        print(f'  matched         {matched}')
        print(f'  size mismatch   {sz_mm}')
        print(f'  hash mismatch   {hash_mm}')
        print(f'  missing         {missing}')
        return

    if args.cmd == 'slots':
        with open(args.file, 'rb') as fh:
            data = fh.read()
        s = slots(data)
        print(f'{args.file}: {len(data)} B -> {len(s)} slots')
        for i, sl in enumerate(s[:args.limit]):
            print(f'  [{i:>3}] 0x{i * 8:05x}  {sl.hex()}')
        if len(s) > args.limit:
            print(f'  ... {len(s) - args.limit} more')
        return


if __name__ == '__main__':
    main()