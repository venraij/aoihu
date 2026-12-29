#!/usr/bin/env python3
"""Build the bench's two storage devices from nothing.

  hdd-mbr.img  raw, MBR + extended partitions, nine FAT32 volumes. WinCE mounts them
               as \\Mounted Volume .. \\Mounted Volume9, standing in for \\HDD1 .. \\HDD9.
  emmc.img     8 GiB qcow2 with the SD, SD2 and SD3 volumes.

Folder and file names follow the ones seen in a real unit's logs, with its dates, fault
codes and IDs replaced by placeholders. The files are empty: this is a name skeleton,
not Volvo content. HDD3 also gets the app package.
"""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import fat32
import qemu

SECTOR = 512
MIB = 2048  # sectors
APP_SLOT = "Qt/0x00000080"
HDD = [("HDD1", 256), ("HDD2", 2048), ("HDD3", 512), ("HDD4", 256), ("HDD5", 512),
       ("HDD6", 512), ("HDD7", 512), ("HDD8", 256), ("HDD9", 256)]
EMMC = [("SD", 2048, 511), ("SD2", 1048576, 256), ("SD3", 1572864, 256)]  # name, LBA, MiB
EMMC_SECTORS = 8 * 1024 * MIB

_EU = "MAP_DATA/EU/EU_904/"
_TRASH = "Trash/_Trash_00010883IncOldFile/"
DIRS = {
    "HDD2": ["MAP_DATA/EU/APL", _EU + "EU_UR171_EE-LT-LV/EXTENSION", _EU + "EU_UR172_KZ/EXTENSION",
             _EU + "EU_UR200_FI/EXTENSION", _EU + "EU_UR264_TR/EXTENSION", _EU + "NUANCE/DUN",
             "IncOldFile", "IncPrepare", "IncUpdate", ".trash",
             _TRASH + "EU_UR170_AT-CH-LI/EXTENSION", _TRASH + "EU_UR170_AT-CH-LI/NDS"],
    "HDD3": ["Qt"],
    "HDD4": ["CDDB/LocalDB"],
    "HDD5": ["AddressBook/PhonemeB", "MapUpdate", "Navi/MDM/TMC_TABLE_BACKUP"]
            + ["AddressBook/Photo%s_%s" % (u, a) for u in "ABCD" for a in ("NEW", "OLD")],
    "HDD6": ["ScreenShots_log/000_20260101000000_DTC000000", "ScreenShots_log/001_20260101000000_R",
             "Diag/_Simulate_log", "BROWSER/DustBox"],
    "HDD7": ["OTA/Accessory/New"],
    "SD": ["AddressBook/Phone%s_NEW" % u for u in "ABCD"] + ["Telematics/CSB", "Qt/MINIICON", "System"],
    "SD2": ["APL/RES/Skins/Default", "APL/RES/Skins/Performance"],
    "SD3": ["ASR/model/DUN"],
}
FILES = {
    "HDD2": ["MAP_DATA/EU/APL/POIMETA2.CSV", "MAP_DATA/EU/DBINFO.ME", "MAP_DATA/EU/ALLDATA.KWI.dfl"]
            + [_EU + r + "/EXTENSION/SHAREDM.NDS" for r in
               ("EU_UR171_EE-LT-LV", "EU_UR172_KZ", "EU_UR200_FI", "EU_UR264_TR")]
            + [_EU + "NUANCE/DUN/" + n for n in ("Country.fcf", "State.fcf", "POI_Category.fcf")]
            + [_TRASH + "EU_UR170_AT-CH-LI/NDS/SPEECH.NDS"],
    "HDD5": ["AddressBook/PhonemeB/ADB_MST_CC.DB", "AddressBook/PIMDB_PHONE_B.DB", "MapUpdate/MapDataInfo.txt",
             "MapUpdate/MapInfo.txt", "MapUpdate/DBINFO.ME", "Navi/MDM/TMC_TABLE_BACKUP/BACKUP_MANAGER.DAT",
             "Navi/MDM/TMP_MDM_URBACKUP.DAT", "Navi/MDM/MDM_URBACKUP.DAT"],
    "HDD6": ["ScreenShots_log/001_20260101000000_R/IHUInfo.txt"],
    "HDD7": ["OTA/Accessory/New/00000000-0000-0000-0000-000000000000.png"],
    "SD": ["Navi/MDM/CopyCompleteMDM.txt", "Qt/MINIICON/0x00000017003.png", "System/ActivateUSBrecFunction.cfg"]
          + ["Navi/MDM/%s/EXTENSION/SHAREDM.NDS" % r for r in
             ("EU_UR146_BE-LU-NL", "EU_UR171_EE-LT-LV", "EU_UR172_KZ", "EU_UR200_FI", "EU_UR264_TR")]
          + ["AddressBook/Phone%s_NEW/PIMDB_PHONE_%s.DB" % (u, u) for u in "ABCD"]
          + ["Telematics/CSB/" + n for n in ("Workshop.xml", "BookingInfo.ini", "PrimaryDriverEmail.ini",
                                             "DriveCylePowerSystemStatus")],
    "SD2": ["APL/QtArbiter.ini"]
           + ["APL/RES/Skins/Default/img_hmc_%s.png" % n for n in ("fm", "mrf", "bt", "usb", "ipod")]
           + ["APL/RES/Skins/Performance/img_hmc_%s.png" % n for n in ("usb", "mrf")],
    "SD3": ["ASR/model/DUN/acmod4_900_dun_gen_car_f16_v1_0_0.dat"],
}


def package(app, soft):
    """{path: bytes} of an app package, with the software GL DLLs swapped in if asked."""
    files = {rel.replace(os.sep, "/"): data for rel, data in fat32._scan_dir(app).items()}
    if soft:
        swap = {k: v for k, v in files.items() if k.startswith("softgl/") and v is not None}
        if not swap:
            print("warning: this app package has no software GL DLLs")
        files.update({"app/" + k.split("/", 1)[1]: v for k, v in swap.items()})
    return {k: v for k, v in files.items() if k.split("/")[0] != "softgl"}


def entries(volume, app=None, soft=False):
    out = {d: None for d in DIRS.get(volume, [])}
    out.update({f: b"" for f in FILES.get(volume, [])})
    if volume == "HDD3" and app:
        out.update({"%s/%s" % (APP_SLOT, rel): data for rel, data in package(app, soft).items()})
    return out


def hdd_layout():
    """{name: (start LBA, MiB)}; each volume sits 1 MiB after its partition table."""
    out, table = {}, 0
    for name, mib in HDD:
        out[name] = (table + MIB, mib)
        table += MIB + mib * MIB + MIB
    return out


def _table(*parts):
    sector = bytearray(SECTOR)
    for i, (kind, start, count) in enumerate(parts):
        sector[446 + 16 * i:462 + 16 * i] = struct.pack("<B3sB3sII", 0, b"\0\0\0", kind, b"\xfe\xff\xff", start, count)
    sector[510:] = b"\x55\xaa"
    return bytes(sector)


def hdd_tables():
    """{LBA: sector} for the MBR and the chain of extended boot records."""
    layout = list(hdd_layout().values())
    tables = [start - MIB for start, _ in layout]
    ext, end = tables[1], layout[-1][0] + layout[-1][1] * MIB
    out = {0: _table((0x0C, MIB, layout[0][1] * MIB), (0x0F, ext, end - ext))}
    for i in range(1, len(layout)):
        parts = [(0x0C, MIB, layout[i][1] * MIB)]
        if i + 1 < len(layout):
            parts.append((0x0F, tables[i + 1] - ext, end - tables[i + 1]))
        out[tables[i]] = _table(*parts)
    return out


def _volume(disk, name, start, mib, app=None, soft=False):
    fat32.build_image(disk, entries(name, app, soft), size_mib=mib, label=name, mbr=False, hidden=start, spc=8,
                      at=start * SECTOR)


def write_app(disk, app, soft=False):
    """Rebuild only HDD3, the app volume."""
    start, mib = hdd_layout()["HDD3"]
    _volume(disk, "HDD3", start, mib, app, soft)


def _create(path, sectors):
    """An empty image. Windows only leaves the holes unwritten if the file is marked sparse."""
    with open(path, "wb") as f:
        if os.name == "nt":
            subprocess.run(["fsutil", "sparse", "setflag", path], stdout=subprocess.DEVNULL)
        f.truncate(sectors * SECTOR)


def build_hdd(path, app=None, soft=False):
    layout = hdd_layout()
    last, mib = layout["HDD9"]
    _create(path, last + mib * MIB + MIB)
    with open(path, "r+b") as f:
        for lba, sector in hdd_tables().items():
            f.seek(lba * SECTOR)
            f.write(sector)
    for name, (start, size) in layout.items():
        _volume(path, name, start, size, app, soft)


def build_emmc(path):
    raw = path + ".raw"
    _create(raw, EMMC_SECTORS)
    with open(raw, "r+b") as f:
        f.write(_table(*[(0x0C, start, mib * MIB) for _, start, mib in EMMC]))
    try:
        for name, start, mib in EMMC:
            _volume(raw, name, start, mib)
        subprocess.run([qemu.tool("qemu-img"), "convert", "-f", "raw", "-O", "qcow2", raw, path], check=True)
    finally:
        os.remove(raw)
