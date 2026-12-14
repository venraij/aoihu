#!/usr/bin/env python3
"""nds_container.py — parse the Volvo/HERE NDS delivery containers.

The map-update delivery zip stores each member `.enc`-wrapped (repeating
8-byte XOR, see map_enc.py). Decrypting reveals a container: an 8-byte file
header followed by N × 4 KiB blocks (size ≡ 8 mod 4096). The first 64 bytes
span the file header plus the head of block 1 and carry a fixed field layout;
the last 8 bytes of the file carry a plaintext trailer. Files installed on
the IHU volume are the container minus the trailer (8 bytes smaller).

    nds_container.py dump FILE    # header table + geometry + trailer check
"""
import argparse
import os
from dataclasses import dataclass

MAGIC = bytes.fromhex('fd2b1503cc064d0e')          # [0:8]
MAGIC2 = bytes.fromhex('f31a61ce70bb3243')         # [8:16]
TYPE_NDS = bytes.fromhex('fda0912469d1e161')       # [16:24] .NDS family
TYPE_DB = bytes.fromhex('8279c1552339ed53')        # [16:24] .db family
UNIVERSAL_TAIL = bytes.fromhex('4deb2c8fc5c61c4b')  # [56:64], all files
DB_FIELD48 = bytes.fromhex('f33a1d1b353f42fc')     # [48:56] in .db files
TRAILER = bytes.fromhex('1688cbb06ea51fe7')        # last 8 bytes

BLOCK_SIZE = 4096
FILE_HEADER = 8            # bytes before the block array
HEADER_SPAN = 64           # header fields span file header + block-1 head

TYPE_NAMES = {TYPE_NDS: 'NDS', TYPE_DB: 'db'}


@dataclass
class NdsHeader:
    magic_ok: bool
    magic2_ok: bool
    type_word: bytes
    file_id: bytes          # [24:32]
    field32: bytes          # [32:40] zeros in .NDS family
    group: bytes            # [40:48] content-ID / reference pair
    field48: bytes          # [48:56] zeros (.NDS) / DB_FIELD48 (.db)
    universal_ok: bool

    @property
    def type_name(self):
        return TYPE_NAMES.get(self.type_word, self.type_word.hex())


@dataclass
class NdsContainer:
    path: str
    size: int
    header: NdsHeader
    blocks: int
    geometry: str           # '8+4096N' when size ≡ 8 (mod 4096), else 'raw'
    trailer: bytes          # actual last 8 bytes of the file

    @property
    def trailer_ok(self):
        return self.trailer == TRAILER


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def parse(path):
    """Parse one decrypted delivery container. Raises ValueError if too small."""
    data = _read(path)
    size = len(data)
    if size < FILE_HEADER + BLOCK_SIZE:
        raise ValueError(f'{path}: {size} B — too small for a container')
    head = data[:HEADER_SPAN]
    header = NdsHeader(
        magic_ok=head[0:8] == MAGIC,
        magic2_ok=head[8:16] == MAGIC2,
        type_word=head[16:24],
        file_id=head[24:32],
        field32=head[32:40],
        group=head[40:48],
        field48=head[48:56],
        universal_ok=head[56:64] == UNIVERSAL_TAIL,
    )
    aligned = size % BLOCK_SIZE == FILE_HEADER
    blocks = (size - FILE_HEADER) // BLOCK_SIZE if aligned else size // BLOCK_SIZE
    geometry = '8+4096N' if aligned else 'raw'
    return NdsContainer(path=path, size=size, header=header, blocks=blocks,
                        geometry=geometry, trailer=data[-8:])


def dump(path):
    c = parse(path)
    h = c.header
    print(f'{path}')
    print(f'  size      {c.size:,} B   geometry {c.geometry}   blocks {c.blocks}   '
          f'trailer {"OK" if c.trailer_ok else "MISSING"}')
    rows = [
        ('[0:8]   magic',     MAGIC,           h.magic_ok),
        ('[8:16]  magic2',    MAGIC2,          h.magic2_ok),
        ('[16:24] type',      h.type_word,     True),
        ('[24:32] file-id',   h.file_id,       True),
        ('[32:40] field32',   h.field32,       True),
        ('[40:48] group',     h.group,         True),
        ('[48:56] field48',   h.field48,       True),
        ('[56:64] universal', UNIVERSAL_TAIL,  h.universal_ok),
    ]
    for label, word, ok in rows:
        print(f'  {label}  {word.hex(" ")}{"" if ok else "  (!)"}')
    print(f'  type      {h.type_name}')
    if not c.trailer_ok:
        print(f'  trailer   {c.trailer.hex(" ")}  (expected {TRAILER.hex(" ")})')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['dump'])
    ap.add_argument('files', nargs='+')
    a = ap.parse_args()
    for f in a.files:
        dump(f)


if __name__ == '__main__':
    main()