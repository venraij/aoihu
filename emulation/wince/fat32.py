#!/usr/bin/env python3
"""Deterministic FAT32 whole-disk writer for the wince bench.

Why not mkfs.fat: disk builds must be byte-identical across runs and need no root.
dosfstools derives part of its output from time; this writer uses fixed timestamps
and serials and no randomness.

Layout produced (verified against mformat reference images and the Linux
fat driver / mtools sources on 2026-12-24 -- see the research note):

    sector 0            MBR (optional) + one partition entry, type 0x0C
    partition sector 0  FAT32 boot sector
    partition sector 1  FSInfo
    partition sector 6  backup boot sector
    partition sector 32 FAT1, then FAT2 (rsv = 32 sectors)
    data region         cluster 2 = root directory; further clusters follow

Directory-entry layouts (byte offsets inside a 32-byte entry):

    LFN slot (mtools vfat.c `struct vfat_subentry` == Linux
    `struct msdos_dir_slot`):
        [0]      ordinal (1..n); the TOPMOST slot carries 0x40; ordinal 1
                 holds the FIRST 13 characters and sits directly above the
                 short entry.
        [1-10]   5 characters (UTF-16LE)
        [11]     0x0F (attribute)
        [12]     0 (reserved)
        [13]     checksum of the 11-byte space-padded 8.3 name (8-bit
                 right-rotate-add; Linux fat_checksum() == mtools
                 sum_shortname(); verified 0x42 for "A_VERY~1TXT")
        [14-25]  6 characters (UTF-16LE)
        [26-27]  0 (start cluster)
        [28-31]  2 characters (UTF-16LE)
        Padding past the end of the name: one 0x0000 then 0xFFFF pairs
        (mtools unicode_write / Linux vfat pad -- both do this).

    Short (8.3) entry (Linux `struct msdos_dir_entry`, verified against an
    mformat reference image):
        [0-10]   name.ext, space padded, uppercased
        [11]     attribute (0x10 dir / 0x20 file / 0x08 label)
        [12]     lcase (0)
        [13]     creation time tenth (0)
        [14-15]  creation time      (fixed)
        [16-17]  creation date      (fixed)
        [18-19]  last access date   (fixed)
        [20-21]  starthi (high 16 bits of cluster)
        [22-23]  last write time    (fixed)
        [24-25]  last write date    (fixed)
        [26-27]  start cluster low
        [28-31]  size (LE32)

    FAT32 boot sector (Linux `struct fat_boot_sector` fat32 union, confirmed
    byte-for-byte against an mformat image):
        0x00-02 jump, 0x03-0A OEM, 0x0B bps, 0x0D spc, 0x0E rsv, 0x10 nfats,
        0x11 rootent=0, 0x13 tot16=0, 0x15 media, 0x16 fat16len=0,
        0x18 spt, 0x1A heads, 0x1C hidden(4), 0x20 tot32(4),
        0x24 fatsize32(4), 0x28 extflags, 0x2A fsver, 0x2C rootclus,
        0x30 info, 0x32 backup, 0x34-3F reserved, 0x40 drive, 0x41 state,
        0x42 signature 0x29, 0x43 volid(4), 0x47 vollabel(11),
        0x52 fstype "FAT32   ", 0x1FE 0x55AA.

Determinism: fixed timestamps, volid derived from the label via md5, sorted
iteration everywhere, no randomness -> two builds of the same input are
byte-identical.
"""

import argparse
import hashlib
import os
import struct
import sys

SECTOR = 512
RSC = 32                     # reserved sectors (boot, fsinfo, spare, spare)
NFATS = 2
ROOT_CLUSTER = 2
FAT32_EOC = 0x0FFFFFF8
ATTR_DIR = 0x10
ATTR_FILE = 0x20
ATTR_LABEL = 0x08

# Fixed timestamps: 1980-01-01 00:00:00 (FAT epoch, neutral, deterministic).
FIXED_TIME = 0x0000
FIXED_DATE = 0x0021

OEM_TAG = b"AOIHULAB"        # 8-byte OEM identifier

# Characters permitted in an 8.3 short name (besides the separator dot).
SHORT_OK = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "!@$#%&'(){}^~-_`"
)
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    "COM%d" % i for i in range(1, 10)
} | {"LPT%d" % i for i in range(1, 10)}


# --------------------------------------------------------------------------
# checksum (Linux fat_checksum() == mtools sum_shortname())
# --------------------------------------------------------------------------
def short_checksum(name11: bytes) -> int:
    """8-bit right-rotate-add checksum over the 11-byte space-padded 8.3 name."""
    s = name11[0]
    for c in name11[1:]:
        s = ((s << 7) + (s >> 1) + c) & 0xFF
    return s


# --------------------------------------------------------------------------
# short (8.3) name generation -- deterministic
# --------------------------------------------------------------------------
def _sanitize(text: str) -> str:
    text = text.strip().strip(".")
    return "".join(c if c in SHORT_OK and c != "." else "_" for c in text.upper())


def make_short_name(name: str, used: set):
    """Return (name11 bytes, needs_lfn bool) for `name`; unique within `used`.

    Mirrors the DOS/mtools convention: if the base exceeds 8 chars use
    base[:6] + "~N" (N = 1, 2, ...); names that fit are used verbatim
    (uppercased, space padded).
    """
    if "." in name:
        base, ext = name.rsplit(".", 1)
    else:
        base, ext = name, ""
    base = _sanitize(base)
    ext = _sanitize(ext)[:3]
    if not base:
        base = "_"
    if base.upper() in RESERVED:
        base = "_" + base

    plain = len(base) <= 8
    n = 1
    while True:
        if plain:
            cand = base
        else:
            # base[:w] + "~N" must fit in 8 chars
            w = 8 - 1 - len(str(n))
            cand = base[:max(1, w)] + "~%d" % n
        name11 = (cand.ljust(8) + ext.ljust(3)).encode("ascii").upper()
        if name11 not in used:
            used.add(name11)
            short = cand + ("." + ext if ext else "")
            return name11, short != name  # lower case, "~1" and replaced characters all need the long name
        if plain:
            plain = False  # taken: fall back to numbered names
        else:
            n += 1


# --------------------------------------------------------------------------
# LFN slots
# --------------------------------------------------------------------------
def _uni_chars(chars: str) -> bytes:
    """Pack characters as UTF-16LE bytes."""
    return b"".join(struct.pack("<H", ord(c)) for c in chars)


def make_lfn_slots(name: str, name11: bytes):
    """Return the list of LFN slots in top-first order for `name`.

    Character packing rule (mtools unicode_write / Linux, verified against
    reference images): the global character sequence is ``name + "\\x00"``
    padded with 0xFF up to a multiple of 13; each 13-char chunk is split
    5 / 6 / 2 into text1 / text2 / text3. The NUL terminator is written
    exactly once, right after the last name character.
    """
    chk = short_checksum(name11)
    n = max(1, (len(name) + 12) // 13)
    seq = name + "\x00"
    seq += "\uffff" * (13 * n - len(seq))
    slots = []
    for ordinal in range(n, 0, -1):
        chunk = seq[(ordinal - 1) * 13: ordinal * 13]
        e = bytearray(32)
        e[0] = ordinal | (0x40 if ordinal == n else 0)
        e[1:11] = _uni_chars(chunk[0:5])
        e[11] = 0x0F
        e[12] = 0
        e[13] = chk
        e[14:26] = _uni_chars(chunk[5:11])
        e[26:28] = b"\x00\x00"
        e[28:32] = _uni_chars(chunk[11:13])
        slots.append(bytes(e))
    return slots


# --------------------------------------------------------------------------
# entry packing
# --------------------------------------------------------------------------
def pack_entry(name11: bytes, attr: int, cluster: int, size: int) -> bytes:
    e = bytearray(32)
    e[0:11] = name11
    e[11] = attr
    e[12] = 0            # lcase
    e[13] = 0            # ctime_cs
    struct.pack_into("<HH", e, 14, FIXED_TIME, FIXED_DATE)   # ctime, cdate
    struct.pack_into("<H", e, 18, FIXED_DATE)                # adate
    struct.pack_into("<H", e, 20, (cluster >> 16) & 0xFFFF)  # starthi (FAT32)
    struct.pack_into("<H", e, 22, FIXED_TIME)                # last write time
    struct.pack_into("<H", e, 24, FIXED_DATE)                # last write date
    struct.pack_into("<H", e, 26, cluster & 0xFFFF)          # start (low)
    struct.pack_into("<I", e, 28, size)
    return bytes(e)


# --------------------------------------------------------------------------
# the builder
# --------------------------------------------------------------------------
class _Node:
    def __init__(self, is_dir):
        self.is_dir = is_dir
        self.children = {}     # name -> _Node
        self.data = None       # bytes for files
        self.name11 = None     # assigned 8.3 name (bytes)
        self.needs_lfn = False
        self.cluster = 0
        self.nclusters = 0


def _build_tree(entries):
    root = _Node(True)
    for path in sorted(entries):
        parts = [p for p in path.split("/") if p not in ("", ".")]
        node = root
        for part in parts[:-1]:
            child = node.children.get(part)
            if child is None:
                child = _Node(True)
                node.children[part] = child
            node = child
        leaf = parts[-1]
        if entries[path] is None:
            node.children[leaf] = _Node(True)
        else:
            n = _Node(False)
            n.data = entries[path]
            node.children[leaf] = n
    return root


def _iter_nodes(node):
    """Depth-first pre-order over sorted children; deterministic."""
    yield node
    for name in sorted(node.children):
        yield from _iter_nodes(node.children[name])


def _nclusters_for(size_or_entries, spc):
    unit = spc * SECTOR
    return max(1, (size_or_entries * 32 + unit - 1) // unit)


class _Writer:
    """Slice assignment onto a file region, so images stay sparse."""
    def __init__(self, f, base):
        self.f, self.base = f, base

    def __setitem__(self, where, data):
        assert where.stop - where.start == len(data)
        self.f.seek(self.base + where.start)
        self.f.write(data)


def build_image(path, entries, size_mib=512, label="WINCEBENCH", mbr=True,
                hidden=2048, spc=8, part_type=0x0C, heads=16, secs=63, at=None):
    """Write a FAT32 whole-disk image to `path`.

    entries: {relative/path: bytes | None}; None => create an empty directory.
    at: write into the existing file `path` at this byte offset instead of
    creating it.
    Returns a geometry dict (for logging/tests).
    """
    label = label.upper()[:11]
    root = _build_tree(entries)

    # ---- geometry ---------------------------------------------------------
    disk_sectors = size_mib * 2048                    # 2048 sectors per MiB
    tot = disk_sectors - (hidden if mbr else 0)       # partition sectors
    fatsize = 1
    while True:
        clusters = (tot - RSC - NFATS * fatsize) // spc
        need = max(1, (clusters * 4 + SECTOR - 1) // SECTOR)
        if need <= fatsize:
            break
        fatsize = need
    clusters = (tot - RSC - NFATS * fatsize) // spc
    total_clusters = clusters
    data_start = RSC + NFATS * fatsize                # first data sector

    # ---- root directory: cluster 2, label reserved first ------------------
    label11 = (label.ljust(8) + "   ").encode("ascii").upper()
    root_used = {label11}
    root_n = _nclusters_for(len(root.children) + 1, spc)   # +1 label entry

    # ---- assign short names (depth-first, sorted => deterministic) -------
    used_by_dir = {id(root): root_used}

    def assign(node):
        for name in sorted(node.children):
            child = node.children[name]
            child.name11, child.needs_lfn = make_short_name(name, used_by_dir[id(node)])
            used_by_dir[id(child)] = set()
            assign(child)

    assign(root)

    # ---- allocate clusters: root first (cluster 2), then DFS sorted ------
    next_cluster = [ROOT_CLUSTER + root_n]
    root.cluster = ROOT_CLUSTER
    root.nclusters = root_n

    def allocate(node):
        for name in sorted(node.children):
            child = node.children[name]
            if child.is_dir:
                child.nclusters = _nclusters_for(len(child.children) + 2, spc)
            else:
                size = len(child.data or b"")
                child.nclusters = max(1, (size + spc * SECTOR - 1) // (spc * SECTOR)) if size else 0
            child.cluster = next_cluster[0] if child.nclusters else 0
            next_cluster[0] += child.nclusters
            allocate(child)

    allocate(root)

    used_clusters = root_n + sum(n.cluster and n.nclusters or 0
                                 for n in _iter_nodes(root) if n is not root)

    # ---- directory contents ----------------------------------------------
    def dir_entries(node, is_root, parent=None):
        out = bytearray()
        if is_root:
            out += pack_entry(label11, ATTR_LABEL, 0, 0)
        else:
            # FAT dot entries use the literal 8.3 names, not the node's name.
            out += pack_entry(b"." + b" " * 10, ATTR_DIR, node.cluster, 0)  # "."
            if parent is root:
                out += pack_entry(b".." + b" " * 9, ATTR_DIR, ROOT_CLUSTER, 0)  # ".."
            else:
                out += pack_entry(b".." + b" " * 9, ATTR_DIR, parent.cluster, 0)
        for name in sorted(node.children):
            child = node.children[name]
            if child.needs_lfn:
                for slot in make_lfn_slots(name, child.name11):
                    out += slot
            attr = ATTR_DIR if child.is_dir else ATTR_FILE
            size = 0 if child.is_dir else len(child.data or b"")
            out += pack_entry(child.name11, attr, child.cluster, size)
        return bytes(out)

    root_data = dir_entries(root, True)
    sub_data = {}

    def fill_dirs(node):
        for name in sorted(node.children):
            child = node.children[name]
            if child.is_dir:
                sub_data[id(child)] = dir_entries(child, False, node)
                fill_dirs(child)

    fill_dirs(root)

    # ---- build the image --------------------------------------------------
    out = open(path, "wb" if at is None else "r+b")
    if at is None:
        out.truncate(disk_sectors * SECTOR)
    img = _Writer(out, at or 0)
    part_off = hidden * SECTOR if mbr else 0

    if mbr:
        mbr = bytearray(SECTOR)
        pe = 446

        def lba2chs(lba):
            s = (lba % secs) + 1
            h = (lba // secs) % heads
            c = lba // (secs * heads)
            if c > 1023:
                c, h, s = 1023, 255, 63
            return bytes([h, s | (((c >> 8) & 0x03) << 6), c & 0xFF])

        mbr[pe + 1:pe + 4] = lba2chs(hidden)
        mbr[pe + 4] = part_type
        mbr[pe + 5:pe + 8] = lba2chs(hidden + tot - 1)
        struct.pack_into("<I", mbr, pe + 8, hidden)
        struct.pack_into("<I", mbr, pe + 12, tot)
        mbr[510] = 0x55
        mbr[511] = 0xAA
        img[0:SECTOR] = mbr

    volid = struct.unpack("<I", hashlib.md5(label.encode()).digest()[:4])[0]

    boot = bytearray(SECTOR)
    boot[0:3] = b"\xeb\x3c\x90"
    boot[3:11] = OEM_TAG
    struct.pack_into("<H", boot, 0x0B, SECTOR)
    boot[0x0D] = spc
    struct.pack_into("<H", boot, 0x0E, RSC)
    boot[0x10] = NFATS
    struct.pack_into("<H", boot, 0x11, 0)
    struct.pack_into("<H", boot, 0x13, 0)
    boot[0x15] = 0xF8
    struct.pack_into("<H", boot, 0x16, 0)
    struct.pack_into("<H", boot, 0x18, secs)
    struct.pack_into("<H", boot, 0x1A, heads)
    struct.pack_into("<I", boot, 0x1C, hidden)
    struct.pack_into("<I", boot, 0x20, tot)
    struct.pack_into("<I", boot, 0x24, fatsize)
    struct.pack_into("<H", boot, 0x28, 0)
    struct.pack_into("<H", boot, 0x2A, 0)
    struct.pack_into("<I", boot, 0x2C, ROOT_CLUSTER)
    struct.pack_into("<H", boot, 0x30, 1)
    struct.pack_into("<H", boot, 0x32, 6)
    boot[0x34:0x40] = b"\x00" * 12
    boot[0x40] = 0x00
    boot[0x41] = 0x00
    boot[0x42] = 0x29
    struct.pack_into("<I", boot, 0x43, volid)
    boot[0x47:0x52] = label.encode("ascii").ljust(11).upper()
    boot[0x52:0x5A] = b"FAT32   "
    boot[510] = 0x55
    boot[511] = 0xAA
    img[part_off:part_off + SECTOR] = boot
    img[part_off + 6 * SECTOR:part_off + 7 * SECTOR] = boot    # backup boot

    fsinfo = bytearray(SECTOR)
    struct.pack_into("<I", fsinfo, 0x00, 0x41615252)
    struct.pack_into("<I", fsinfo, 0x1B4, 0x61417272)
    struct.pack_into("<i", fsinfo, 0x1B8, total_clusters - used_clusters)
    struct.pack_into("<i", fsinfo, 0x1BC, -1)
    fsinfo[510] = 0x55
    fsinfo[511] = 0xAA
    img[part_off + SECTOR:part_off + 2 * SECTOR] = fsinfo

    fat = bytearray(fatsize * SECTOR)
    struct.pack_into("<I", fat, 0, FAT32_EOC)
    struct.pack_into("<I", fat, 4, 0x0FFFFFFF)

    def chain(cluster, n):
        for i in range(n):
            struct.pack_into("<I", fat, (cluster + i) * 4,
                            FAT32_EOC if i == n - 1 else cluster + i + 1)

    chain(ROOT_CLUSTER, root_n)
    for node in _iter_nodes(root):
        if node is not root and node.nclusters:
            chain(node.cluster, node.nclusters)

    fat1_off = part_off + RSC * SECTOR
    img[fat1_off:fat1_off + fatsize * SECTOR] = fat
    img[fat1_off + fatsize * SECTOR:fat1_off + 2 * fatsize * SECTOR] = fat

    def cluster_off(cluster):
        return part_off + (data_start + (cluster - ROOT_CLUSTER) * spc) * SECTOR

    def write_cluster_data(node, data):
        n = node.nclusters
        off = cluster_off(node.cluster)
        img[off:off + n * spc * SECTOR] = data.ljust(n * spc * SECTOR, b"\x00")

    write_cluster_data(root, root_data)
    for node in _iter_nodes(root):
        if node is root:
            continue
        if node.is_dir:
            write_cluster_data(node, sub_data[id(node)])
        elif node.data:
            write_cluster_data(node, node.data)

    out.close()

    return {
        "size_mib": size_mib,
        "disk_sectors": disk_sectors,
        "part_sectors": tot,
        "fatsize": fatsize,
        "spc": spc,
        "total_clusters": total_clusters,
        "used_clusters": used_clusters,
        "free_clusters": total_clusters - used_clusters,
        "volid": "0x%08X" % volid,
        "label": label,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _scan_dir(src):
    entries = {}
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames.sort()
        for d in sorted(dirnames):
            rel = os.path.relpath(os.path.join(dirpath, d), src).replace(os.sep, "/")
            entries[rel] = None
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, src).replace(os.sep, "/")
            with open(full, "rb") as f:
                entries[rel] = f.read()
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deterministic FAT32 disk writer")
    ap.add_argument("out", help="output image path")
    ap.add_argument("src", help="source directory to mirror into the image")
    ap.add_argument("--label", default="WINCEBENCH")
    ap.add_argument("--size-mib", type=int, default=512)
    ap.add_argument("--no-mbr", action="store_true")
    ap.add_argument("--part-type", default="0x0C")
    ap.add_argument("--hidden", type=int, default=2048)
    ap.add_argument("--spc", type=int, default=8)
    args = ap.parse_args(argv)

    entries = _scan_dir(args.src)
    info = build_image(
        args.out, entries,
        size_mib=args.size_mib, label=args.label,
        mbr=not args.no_mbr, hidden=args.hidden, spc=args.spc,
        part_type=int(args.part_type, 0),
    )
    for k, v in info.items():
        print("%s: %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
