#!/usr/bin/env python3
"""Install the WinCE bench VM. Works on Linux, macOS and Windows.

  install-wince-vm.py                  build everything that is missing
  install-wince-vm.py --app DIR        use another app package
  install-wince-vm.py --force          rebuild the disks (erases what is on them)

Needs Python 3.9+ and QEMU. Downloads the public CE 7 kernel image. The app volume is
rewritten on every run if there is an app package (made by install-build-vm.py).
"""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "wince")]
import disks
import patch_nk
import paths
import qemu

NK_URL = "https://github.com/Milek7/wince-qemu/releases/download/2022-04-17/NK.bin.entry-0x800010c0.zip"


def fetch_kernel(path):
    print("downloading the CE 7 kernel image", flush=True)
    with urllib.request.urlopen(NK_URL, timeout=60) as r:
        archive = zipfile.ZipFile(io.BytesIO(r.read()))
    data = archive.read(max(archive.infolist(), key=lambda i: i.file_size))
    if hashlib.md5(data).hexdigest() != patch_nk.MD5:
        raise SystemExit("the downloaded kernel image is not the expected one")
    with open(path, "wb") as f:
        f.write(data)


def build_glhost(path):
    """The GPU helper needs Linux, a C compiler and the EGL headers; without them, use software GL."""
    if not sys.platform.startswith("linux") or not shutil.which("gcc"):
        return False
    r = subprocess.run(["gcc", "-O2", "-o", path,
                        os.path.join(HERE, "stubs/glremote/glhost.c"),
                        os.path.join(HERE, "stubs/glremote/pvr_caps.c"),
                        os.path.join(HERE, "stubs/glremote/pvr_quant.c"),
                        "-lEGL", "-lGLESv2", "-lm"], capture_output=True, text=True)
    if r.returncode:
        print("could not build glhost (install libglvnd-devel, or libegl-dev and libgles-dev):\n" + r.stderr[-400:])
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="~/vms/sensus-wince", help="where the VM lives (default %(default)s)")
    ap.add_argument("--app", help="app package: a directory holding app/ and data/")
    ap.add_argument("--software-gl", action="store_true", help="do not use the laptop's GPU, even on Linux")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    vm = qemu.Machine(a.dir)
    qemu.require((9, 1), "its emulated eMMC device")
    if vm.running():
        raise SystemExit("the VM is running; stop it first: python3 emulation/bench.py down")
    if a.app and not os.path.isdir(os.path.join(a.app, "app")):
        raise SystemExit("%s has no app directory" % a.app)
    app = a.app or (paths.APP_PACKAGE if os.path.isdir(os.path.join(paths.APP_PACKAGE, "app")) else None)
    os.makedirs(vm.dir, exist_ok=True)

    stock, hdd, emmc, glhost = (vm.path(n) for n in ("NK-stock.raw", "hdd.img", "emmc.img", "glhost"))
    if not os.path.exists(stock):
        fetch_kernel(stock)
    with open(stock, "rb") as f:
        image = patch_nk.patch(f.read())
    with open(vm.path("NK-ihu.raw"), "wb") as f:
        f.write(image)
    print("kernel image patched")
    if a.force or not os.path.exists(emmc):
        disks.build_emmc(emmc)
        print("eMMC image built")

    if os.path.exists(glhost):
        os.remove(glhost)
    gpu = not a.software_gl and build_glhost(glhost)
    print("graphics:", "this computer's GPU" if gpu else "software renderer")
    if a.force or not os.path.exists(hdd):
        disks.build_hdd(hdd, app, soft=not gpu)
        print("HDD image built")
    elif app:
        disks.write_app(hdd, app, soft=not gpu)
        print("app volume refreshed")
    print("app package:", app or "none yet; run install-build-vm.py to make one, then run this again")
    print("\nThe WinCE VM is ready in %s\nStart it with: python3 emulation/bench.py up" % vm.dir)


if __name__ == "__main__":
    main()
