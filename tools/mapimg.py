#!/usr/bin/env python3
"""mapimg.py — read the FAT32 map-image parts of the Melco EU_904 layout.

The Europe-wide Sensus map image (MapImageSPA.001..060, Compress=0) is a raw
split of the IHU's installed map volume (FAT32, volume label HDD2). This tool
reads that filesystem without mounting: BPB parse, FAT chain walk, SFN
directory walk, file extraction. Stdlib only.

    mapimg.py info    IMAGE          # BPB + FSInfo summary
    mapimg.py ls      IMAGE [CLUS]   # one directory level (cluster number)
    mapimg.py cat     IMAGE NAME     # one file from the root dir by 8.3 name
    mapimg.py extract IMAGE NAME -o OUT
"""
import argparse, struct, sys

END_OF_CHAIN = 0x0FFFFFF8
DIR_ATTR = 0x10
LFN_ATTR = 0x0F
DELETED_MARKER = 0xE5


class Fat32:
    def __init__(self, path):
        self.f = open(path, 'rb')
        b = self._read(0, 512)
        self.bps   = struct.unpack_from('<H', b, 11)[0]
        self.spc   = b[13]
        self.rsvd  = struct.unpack_from('<H', b, 14)[0]
        self.nfats = b[16]
        self.fatsz = struct.unpack_from('<I', b, 36)[0]
        self.rootclus = struct.unpack_from('<I', b, 44)[0]
        self.totsec   = struct.unpack_from('<I', b, 32)[0]
        self.data_start = (self.rsvd + self.nfats * self.fatsz) * self.bps
        self._fat = None

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _read(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    @property
    def fat(self):
        if self._fat is None:
            off = self.rsvd * self.bps
            self._fat = self._read(off, self.fatsz * self.bps)
        return self._fat

    def next_clus(self, c):
        return struct.unpack_from('<I', self.fat, c * 4)[0] & 0x0FFFFFFF

    def clus_off(self, c):
        return self.data_start + (c - 2) * self.bps * self.spc

    def read_clusters(self, start, size):
        out, c = bytearray(), start
        while len(out) < size:
            out += self._read(self.clus_off(c),
                              min(self.bps * self.spc, size - len(out)))
            nxt = self.next_clus(c)
            if nxt >= END_OF_CHAIN:
                break
            c = nxt
        return bytes(out[:size])

    def listdir(self, start):
        """Yield (name11, attr, cluster, size) for SFN entries of one dir."""
        data = self.read_clusters(start, 64 * self.bps * self.spc)
        for i in range(0, len(data), 32):
            e = data[i:i+32]
            if len(e) < 32 or e[0] == 0x00:
                return
            if e[0] == DELETED_MARKER or e[11] & 0x0F == LFN_ATTR:
                continue
            hi = struct.unpack_from('<H', e, 20)[0]
            lo = struct.unpack_from('<H', e, 26)[0]
            yield (e[0:8] + e[8:11], e[11],
                   hi << 16 | lo, struct.unpack_from('<I', e, 28)[0])

    def read_path(self, start, name11):
        for n, attr, c, s in self.listdir(start):
            if n == name11:
                return b'' if attr & DIR_ATTR else self.read_clusters(c, s)
        raise KeyError(name11)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for c in ('info', 'ls', 'cat', 'extract'):
        p = sub.add_parser(c)
        p.add_argument('image')
        if c == 'ls':
            p.add_argument('clus', nargs='?', type=int)
        if c in ('cat', 'extract'):
            p.add_argument('name')
        if c == 'extract':
            p.add_argument('-o')
    a = ap.parse_args()
    v = Fat32(a.image)
    if a.cmd == 'info':
        print(f'bps={v.bps} spc={v.spc} rsvd={v.rsvd} nfats={v.nfats} '
              f'fatsz={v.fatsz} rootclus={v.rootclus}')
        print(f'totsec={v.totsec} ({v.totsec * v.bps / 2**30:.1f} GiB) '
              f'data_start={v.data_start:#x}')
    elif a.cmd == 'ls':
        for n, attr, c, s in v.listdir(a.clus or v.rootclus):
            kind = 'DIR ' if attr & DIR_ATTR else 'FILE'
            print(f'{kind} clus={c:<8} size={s:<12} {n.decode("latin1")}')
    elif a.cmd == 'cat':
        sys.stdout.buffer.write(v.read_path(v.rootclus, a.name.encode().ljust(11)[:11]))
    elif a.cmd == 'extract':
        data = v.read_path(v.rootclus, a.name.encode().ljust(11)[:11])
        dst = a.o or a.name.decode().strip().lower()
        open(dst, 'wb').write(data)
        print(f'{a.name.decode()} -> {dst} ({len(data)} B)')


if __name__ == '__main__':
    main()