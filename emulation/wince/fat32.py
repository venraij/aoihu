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

import hashlib
import os
import struct

SECTOR = 512
RSC = 32                     # reserved sectors (boot, fsinfo, spare, spare)
NFATS = 2
ROOT_CLUSTER = 2
FSINFO_SECTOR = 1
BACKUP_BOOT_SECTOR = 6
SECTORS_PER_TRACK = 63
HEADS = 16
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
        self.data = None       # file contents, or a directory's entries once filled in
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


def _clusters_for(size, spc):
    return (size + spc * SECTOR - 1) // (spc * SECTOR)


class _Geometry:
    """How a partition of `sectors` sectors is divided."""
    def __init__(self, sectors, spc):
        self.sectors, self.spc = sectors, spc
        self.fat_sectors, needed = 0, 1
        while needed > self.fat_sectors:  # a larger FAT leaves fewer clusters to describe
            self.fat_sectors = needed
            self.clusters = (sectors - RSC - NFATS * self.fat_sectors) // spc
            needed = max(1, (self.clusters * 4 + SECTOR - 1) // SECTOR)

    def cluster_offset(self, cluster):
        return (RSC + NFATS * self.fat_sectors + (cluster - ROOT_CLUSTER) * self.spc) * SECTOR


def _assign_short_names(node, used):
    for name in sorted(node.children):
        child = node.children[name]
        child.name11, child.needs_lfn = make_short_name(name, used)
        _assign_short_names(child, set())


def _allocate(root, spc):
    """Give every node its clusters, root first, then depth-first. Returns the number used."""
    next_cluster = ROOT_CLUSTER
    for node in _iter_nodes(root):
        if node.is_dir:
            fixed_entries = 1 if node is root else 2  # the volume label, or "." and ".."
            node.nclusters = _clusters_for((fixed_entries + len(node.children)) * 32, spc)
        else:
            node.nclusters = _clusters_for(len(node.data), spc)
        node.cluster = next_cluster if node.nclusters else 0
        next_cluster += node.nclusters
    return next_cluster - ROOT_CLUSTER


def _child_entries(node):
    out = bytearray()
    for name in sorted(node.children):
        child = node.children[name]
        if child.needs_lfn:
            out += b"".join(make_lfn_slots(name, child.name11))
        out += pack_entry(child.name11, ATTR_DIR if child.is_dir else ATTR_FILE, child.cluster,
                          0 if child.is_dir else len(child.data))
    return out


def _fill_directories(root, label11):
    """Set the data of every directory to its entries."""
    root.data = pack_entry(label11, ATTR_LABEL, 0, 0) + _child_entries(root)
    for parent in _iter_nodes(root):
        for child in parent.children.values():
            if child.is_dir:
                child.data = (pack_entry(b".".ljust(11), ATTR_DIR, child.cluster, 0)
                              + pack_entry(b"..".ljust(11), ATTR_DIR, parent.cluster, 0) + _child_entries(child))


def _chs(lba):
    sector, head, cylinder = lba % SECTORS_PER_TRACK + 1, lba // SECTORS_PER_TRACK % HEADS, lba // (SECTORS_PER_TRACK * HEADS)
    if cylinder > 1023:
        cylinder, head, sector = 1023, 255, 63
    return bytes([head, sector | (cylinder >> 8 & 0x03) << 6, cylinder & 0xFF])


def _signed(sector):
    sector[510:] = b"\x55\xaa"
    return bytes(sector)


def _mbr_sector(start, count):
    """A partition table with one FAT32 (LBA) partition."""
    out = bytearray(SECTOR)
    struct.pack_into("<B3sB3sII", out, 446, 0, _chs(start), 0x0C, _chs(start + count - 1), start, count)
    return _signed(out)


def _boot_sector(geometry, hidden, label11):
    volume_id = hashlib.md5(label11.rstrip()).digest()[:4]
    out = bytearray(SECTOR)
    out[0:3] = b"\xeb\x3c\x90"
    out[3:11] = OEM_TAG
    # bytes per sector, sectors per cluster, reserved, FATs, root entries, 16-bit size, media, 16-bit FAT size
    struct.pack_into("<HBHBHHBH", out, 0x0B, SECTOR, geometry.spc, RSC, NFATS, 0, 0, 0xF8, 0)
    struct.pack_into("<HHII", out, 0x18, SECTORS_PER_TRACK, HEADS, hidden, geometry.sectors)
    # FAT size, flags, version, root cluster, FSInfo sector, backup boot sector
    struct.pack_into("<IHHIHH", out, 0x24, geometry.fat_sectors, 0, 0, ROOT_CLUSTER, FSINFO_SECTOR, BACKUP_BOOT_SECTOR)
    out[0x42] = 0x29  # volume ID, label and type follow
    out[0x43:0x47] = volume_id
    out[0x47:0x52] = label11
    out[0x52:0x5A] = b"FAT32   "
    return _signed(out)


def _fsinfo_sector(free_clusters):
    out = bytearray(SECTOR)
    out[0:4] = b"RRaA"
    struct.pack_into("<4sIi", out, 0x1B4, b"rrAa", free_clusters, -1)  # -1: no hint for the next free cluster
    return _signed(out)


def _fat(root, geometry):
    out = bytearray(geometry.fat_sectors * SECTOR)
    struct.pack_into("<II", out, 0, FAT32_EOC, 0x0FFFFFFF)
    for node in _iter_nodes(root):
        for cluster in range(node.cluster, node.cluster + node.nclusters):
            last = cluster == node.cluster + node.nclusters - 1
            struct.pack_into("<I", out, cluster * 4, FAT32_EOC if last else cluster + 1)
    return bytes(out)


def build_image(path, entries, size_mib=512, label="WINCEBENCH", mbr=True, hidden=2048, spc=8, at=None):
    """Write a FAT32 image to `path`.

    entries: {relative/path: bytes | None}; None => create an empty directory.
    mbr: start with a partition table and put the volume at sector `hidden`. Without it the
    image is the bare volume, and `hidden` only records where that volume will sit.
    at: write into the existing file `path` at this byte offset instead of creating it.
    """
    label11 = label.upper()[:11].ljust(11).encode("ascii")
    disk_sectors = size_mib * 2048
    geometry = _Geometry(disk_sectors - (hidden if mbr else 0), spc)

    root = _build_tree(entries)
    _assign_short_names(root, {label11})
    used_clusters = _allocate(root, spc)
    _fill_directories(root, label11)

    with open(path, "wb" if at is None else "r+b") as f:
        if at is None:
            f.truncate(disk_sectors * SECTOR)

        def write(offset, data):  # seeking over the gaps keeps the image sparse
            f.seek((at or 0) + offset)
            f.write(data)

        volume = 0
        if mbr:
            write(0, _mbr_sector(hidden, geometry.sectors))
            volume = hidden * SECTOR
        boot = _boot_sector(geometry, hidden, label11)
        write(volume, boot)
        write(volume + BACKUP_BOOT_SECTOR * SECTOR, boot)
        write(volume + FSINFO_SECTOR * SECTOR, _fsinfo_sector(geometry.clusters - used_clusters))
        write(volume + RSC * SECTOR, _fat(root, geometry) * NFATS)
        for node in _iter_nodes(root):
            if node.data:
                room = node.nclusters * spc * SECTOR
                assert len(node.data) <= room
                write(volume + geometry.cluster_offset(node.cluster), node.data.ljust(room, b"\0"))


def scan_dir(src):
    """{relative/path: bytes, or None for a directory} of everything under src, for build_image()."""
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
