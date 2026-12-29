#!/usr/bin/env python3
"""Use the WinCE bench VM.

  bench.py up [--window] | down   start the VM and wait for the desktop | stop it
  bench.py run 'COMMAND'          type COMMAND into Start > Run
  bench.py app | gltest           run FileExport | the graphics checks
  bench.py shot FILE.png          screenshot
  bench.py click X Y              click
  bench.py get '\\Temp\\X.log' F    copy a file out of the VM

Without --window, watch the screen with any VNC viewer at the address "up" prints.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "wince"), os.path.join(os.path.dirname(HERE), "tools")]
import disks
import mapimg
import paths
import qemu

APP_FOLDER = "\\Mounted Volume3\\Qt\\%s\\app\\" % paths.APP_SLOT
WIDTH, HEIGHT = 768, 1024
TASKBAR_HEIGHT = 30
TASKBAR_GREY = b"\xc0\xc0\xc0"
STILL_SHOTS = 4  # identical screenshots in a row that count as "finished drawing"


class Volume(mapimg.Fat32):
    """The FAT32 reader, pointed at a partition inside the disk image."""
    def __init__(self, path, offset):
        self.offset = offset
        super().__init__(path)

    def _read(self, off, n):
        return super()._read(self.offset + off, n)


def run(vm, command):
    # Ctrl+Esc opens Start even when a full-screen app covers the taskbar.
    vm.key("ctrl", "esc")
    time.sleep(3)
    vm.key("r")
    time.sleep(2)
    vm.type(command + "\n")


def screen_pixels(vm):
    """(width, height, RGB bytes) of the screen."""
    shot = vm.path("screen.ppm")
    vm.qmp("screendump", filename=shot)
    with open(shot, "rb") as f:
        _, size, _, pixels = f.read().split(b"\n", 3)
    os.remove(shot)
    width, height = map(int, size.split())
    return width, height, pixels


def has_taskbar(width, height, pixels):
    middle = 3 * (width * (height - 12) + width // 2)
    return (width, height) == (WIDTH, HEIGHT) and pixels[middle:middle + 3] == TASKBAR_GREY


def wait_desktop(vm, minutes=10):
    """CE gives no signal when it is ready, so wait for the taskbar and then a still screen."""
    end, last, still = time.time() + 60 * minutes, None, 0
    while time.time() < end:
        time.sleep(3)
        width, height, pixels = screen_pixels(vm)
        view = pixels[:3 * width * (height - TASKBAR_HEIGHT)]  # the taskbar has a clock
        still = still + 1 if view == last and has_taskbar(width, height, pixels) else 0
        last = view
        if still == STILL_SHOTS:
            time.sleep(5)
            return
    raise SystemExit("the WinCE desktop did not appear; see bench.py shot")


def up(vm, window):
    if vm.running():
        print("already running")
        return
    p = lambda name: qemu.opt(vm.path(name))
    args = ["-name", "sensus-wince", "-machine", "vexpress-a15", "-cpu", "cortex-a15", "-m", "2048",
            "-global", "virtio-mmio.force-legacy=false",
            "-global", "cortex-a15-arm-cpu.midr=0x413fc0f2",  # the IHU's own value
            "-device", "loader,addr=0x80000000,force-raw=on,file=" + p("NK-ihu.raw"),
            "-device", "loader,addr=0x800010c0,cpu-num=0",
            "-device", "virtio-tablet-device",
            "-drive", "if=none,id=hdd,format=raw,file=" + p("hdd.img"), "-device", "virtio-blk-device,drive=hdd",
            "-drive", "if=none,id=emmc,format=qcow2,file=" + p("emmc.img"), "-device", "emmc,drive=emmc",
            "-audio", "none", "-serial", "file:" + vm.path("serial.log")]
    ram = None
    if os.path.exists(vm.path("glhost")):
        # glhost maps the guest's memory, so it has to be a shared file (in RAM, not on disk).
        fd, ram = tempfile.mkstemp(prefix="sensus-wince-", dir="/dev/shm")
        os.close(fd)
        args += ["-object", "memory-backend-file,id=ram,size=2G,share=on,mem-path=" + ram, "-machine", "memory-backend=ram"]
    try:
        info = vm.start("qemu-system-arm", args, window=window)
        if ram:
            with open(vm.path("glhost.log"), "wb") as log:
                subprocess.Popen([vm.path("glhost"), "--ram", ram, "--pid", str(info["pid"])], stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, start_new_session=True)
            for _ in range(50):
                with open(vm.path("glhost.log"), "rb") as log:
                    if b"attached" in log.read():
                        break
                time.sleep(0.1)
            else:
                vm.stop()
                raise SystemExit("glhost did not start, see " + vm.path("glhost.log"))
    finally:
        if ram:
            os.remove(ram)  # both have it open; this way it can never be left behind
    print("starting WinCE; its screen is at vnc://127.0.0.1:%d" % info["vnc"], flush=True)
    wait_desktop(vm)
    print("ready")


def get(vm, src, dst):
    name = "B%07d.TMP" % (int(time.time()) % 10**7)
    run(vm, "cmd")
    time.sleep(5)
    vm.type('copy "%s" "\\Mounted Volume6\\%s"\n' % (src, name))
    time.sleep(4)
    vm.type("exit\n")
    offset = disks.hdd_layout()["HDD6"][0] * disks.SECTOR
    for _ in range(15):  # CE writes its cache back lazily
        time.sleep(2)
        with Volume(vm.path("hdd.img"), offset) as fat:
            try:
                data = fat.read_path(fat.rootclus, name.replace(".", "").encode())
            except KeyError:
                continue
        if data.strip(b"\0"):
            with open(dst, "wb") as f:
                f.write(data)
            return
    raise SystemExit("%s did not arrive; does it exist in the VM?" % src)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="~/vms/sensus-wince")
    ap.add_argument("--window", action="store_true", help="open the VM in a window (with up)")
    ap.add_argument("action", choices=["up", "down", "run", "app", "gltest", "shot", "click", "get"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    count = {"run": 1, "shot": 1, "click": 2, "get": 2}.get(a.action, 0)
    if len(a.args) != count:
        ap.error("%s takes %d argument(s)" % (a.action, count))
    vm = qemu.Machine(a.dir)
    if a.action == "up":
        if not os.path.exists(vm.path("NK-ihu.raw")):
            raise SystemExit("no VM in %s; run install-wince-vm.py first" % vm.dir)
        up(vm, a.window)
    elif a.action == "down":
        vm.stop()
    elif a.action == "run":
        run(vm, a.args[0])
    elif a.action in ("app", "gltest"):
        run(vm, '"%s%s"' % (APP_FOLDER, "FileExport.exe" if a.action == "app" else "gltest.exe"))
    elif a.action == "shot":
        vm.screenshot(a.args[0])
    elif a.action == "click":
        vm.click(int(a.args[0]), int(a.args[1]), WIDTH, HEIGHT)
    else:
        get(vm, *a.args)


if __name__ == "__main__":
    main()
