#!/usr/bin/env python3
"""Patch the Milek7 CE7 bench kernel to the IHU's RAM and display size.

usage: patch_nk.py IN.raw OUT.raw

Only nk.exe (the board-specific OAL) changes; kernel.dll, coredll.dll and every
other module stay byte-identical. The input must be the release image
(md5 704f2915cff93595d975adbf70b2ba33); each patched word is checked first.

Display: 1024x600 -> 768x1024 (the IHU app canvas), 32 bpp.
RAM:     the BSP maps 256 MB and reports no more. CE 7 takes further RAM through
         OEMGLOBAL.pfnGetOEMRamTable, so point that at a small table describing
         0x90000000-0xFFEFFFFF. Run the VM with exactly 2 GiB: that is all a
         32-bit physical address can reach above vexpress-a15's 0x80000000 base.
"""
import hashlib
import struct
import sys

BASE = 0x80000000
MD5 = "704f2915cff93595d975adbf70b2ba33"
RETURN_FALSE = 0x800017E0
# Unused gap between the end of the ROM (0x819156F8) and kernel RAM (0x81920000).
TABLE_FN = 0x81916000
RAM_START = 0x81920000
EXT_BASE = 0x90000000
EXT_SIZE = 0x6FF00000  # stops 1 MB short of 4 GB: the kernel's end address must not wrap

WORDS = [
    # DDHAL_COMMAND_GET_MODE_INFO
    (0x80002134, 0xE3A08996, 0xE3A08603, "frameSize   768*4*1024"),
    (0x80002138, 0xE3A09A01, 0xE3A09B03, "frameStride 768*4"),
    (0x80002148, 0xE3A02B01, 0xE3A02C03, "width       768"),
    (0x8000214C, 0xE3A01F96, 0xE3A01B01, "height      1024"),
    # DDHAL_COMMAND_SET_MODE -> PL111 timing registers
    (0x800021BC, 0xE3A020FC, 0xE3A020BC, "LCDTiming0  (768/16-1)<<2"),
    (0x800021C4, 0xE3001259, 0xE30013FF, "LCDTiming1  1024-1"),
    # IOCTL_HAL_QUERY_DISPLAYSETTINGS
    (0x8000222C, 0xE3A03B01, 0xE3A03C03, "width       768"),
    (0x80002230, 0xE3A02F96, 0xE3A02B01, "height      1024"),
    # .data copy source of OEMGLOBAL.pfnGetOEMRamTable (runs at 0x81926190)
    (0x8066DC9C + 0x190, RETURN_FALSE, TABLE_FN, "pfnGetOEMRamTable"),
]


def ram_table():
    table = TABLE_FN + 8
    return struct.pack(
        "<8I",
        0xE28F0000, 0xE12FFF1E,          # add r0, pc, #0 ; bx lr  -> returns &RamTable
        0x00070000, 1, table + 12,       # RamTable: version 7.0, one entry
        EXT_BASE >> 8, EXT_SIZE, 0,      # RAMTableEntry: base >> 8, size, attributes
    )


def patch(image):
    if hashlib.md5(image).hexdigest() != MD5:
        raise SystemExit("input is not the expected Milek7 release image")
    out = bytearray(image)
    for va, old, new, what in WORDS:
        off = va - BASE
        found = struct.unpack_from("<I", out, off)[0]
        if found != old:
            raise SystemExit("%#x (%s): found %08x, expected %08x" % (va, what, found, old))
        struct.pack_into("<I", out, off, new)
    blob = ram_table()
    if BASE + len(out) > TABLE_FN or TABLE_FN + len(blob) > RAM_START:
        raise SystemExit("no room for the RAM table")
    out.extend(bytes(TABLE_FN - BASE - len(out)))
    out.extend(blob)
    return bytes(out)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] == sys.argv[2]:
        raise SystemExit(__doc__)
    with open(sys.argv[1], "rb") as f:
        data = patch(f.read())
    with open(sys.argv[2], "wb") as f:
        f.write(data)
    print("%s md5 %s" % (sys.argv[2], hashlib.md5(data).hexdigest()))
