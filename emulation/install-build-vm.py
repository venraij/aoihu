#!/usr/bin/env python3
"""Install the Windows build VM from a Windows 10 or 11 ISO. Works on Linux, macOS and Windows.

  install-build-vm.py PATH/TO/Windows.iso

Everything else is downloaded. If it stops, run the same command again: it continues where it
was. You are needed twice: to accept the Toradex licence at the start, and to enter your
Windows Embedded Compact 7 product key in Microsoft's installer.

Needs an x86-64 computer with virtualisation, about 60 GB of free disk, Python 3.9+ and QEMU.
Ends by building the app package for the WinCE VM.
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "build-box"), os.path.join(HERE, "build-box/qt"), os.path.join(HERE, "wince")]
import fat32
import guest
import media
import overlay
import qemu

# Microsoft's published setup key for Windows Pro. It picks the edition; it does not activate it.
PRO_SETUP_KEY = "W269N-WFGWX-YVC9B-4J6C9-T83GX"
FIRST_LOGON = r"""@echo off
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /change monitor-timeout-ac 0
for %%d in (D E F G H I J K L) do if exist %%d:\virtio-win-gt-x64.msi (
  msiexec /i %%d:\virtio-win-gt-x64.msi /qn /norestart
  msiexec /i %%d:\guest-agent\qemu-ga-x86_64.msi /qn /norestart
)
"""


def say(text):
    print(time.strftime("%H:%M ") + text, flush=True)


def check_iso(path):
    """Return the ISO's volume label; it tells evaluation media from normal media."""
    with open(path, "rb") as f:
        f.seek(0x8000)
        sector = f.read(2048)
    if sector[1:6] != b"CD001":
        raise SystemExit("%s is not an ISO image" % path)
    return sector[40:72].decode("ascii", "replace").strip()


def answer_file(label, key, lang):
    if not key and not label.upper().startswith("CENA"):  # CENA... = Enterprise evaluation, which takes no key
        key = PRO_SETUP_KEY
    with open(os.path.join(HERE, "build-box/autounattend.xml"), encoding="utf-8") as f:
        text = f.read()
    xml = "<ProductKey><Key>%s</Key><WillShowUI>OnError</WillShowUI></ProductKey>" % key if key else ""
    return text.replace("@KEY@", xml).replace("@LANG@", lang).encode()


def payload(vm, downloads, answer):
    """A USB stick image: the answer file plus every small installer."""
    files = {"autounattend.xml": answer, "sensus/first-logon.cmd": FIRST_LOGON.replace("\n", "\r\n").encode()}
    for name in list(media.FILES) + ["qt-overlay.zip"]:
        if not name.endswith(".iso"):
            with open(os.path.join(downloads, name), "rb") as f:
                files["sensus/" + name] = f.read()
    fat32.build_image(vm.path("payload.img"), files, size_mib=1024, label="SENSUS", spc=8)


def boot(vm, a):
    if vm.running():
        return
    discs = [a.iso] + [os.path.join(a.downloads, n) for n in media.FILES if n.endswith(".iso")]
    args = ["-name", "sensus-build", "-machine", "q35", *qemu.x86_accel(), "-smp", str(a.cpus), "-m", str(a.memory * 1024),
            "-rtc", "base=localtime", "-boot", "order=cd,menu=off", "-vga", "std", "-audio", "none",
            "-drive", "if=none,id=disk,format=qcow2,discard=unmap,file=" + qemu.opt(vm.path("disk.qcow2")),
            "-device", "ide-hd,drive=disk,bus=ide.0,bootindex=1"]
    for i, disc in enumerate(discs):
        args += ["-drive", "if=none,id=cd%d,media=cdrom,format=raw,readonly=on,file=%s" % (i, qemu.opt(disc)),
                 "-device", "ide-cd,drive=cd%d,bus=ide.%d%s" % (i, i + 1, ",bootindex=2" if i == 0 else "")]
    args += ["-device", "qemu-xhci", "-device", "usb-tablet",
             "-drive", "if=none,id=stick,format=raw,file=" + qemu.opt(vm.path("payload.img")),
             "-device", "usb-storage,drive=stick,removable=on",
             "-device", "virtio-serial-pci", "-device", "virtserialport,chardev=agent,name=org.qemu.guest_agent.0",
             "-nic", "user,model=e1000e" if a.network else "none"]
    info = vm.start("qemu-system-x86_64", args, window=a.window, agent=True)
    say("the VM's screen is at vnc://127.0.0.1:%d" % info["vnc"])


def wait_agent(vm, minutes):
    end = time.time() + 60 * minutes
    while time.time() < end:
        if vm.agent_ready():
            return
        if not vm.running():
            raise SystemExit("the VM stopped; see " + vm.path("qemu.log"))
        time.sleep(10)
    raise SystemExit("Windows did not get ready within %d minutes; look at its screen" % minutes)


def uptime(vm):
    """Seconds since Windows booted."""
    _, out = vm.powershell("$os = Get-CimInstance Win32_OperatingSystem\n"
                              "[int]($os.LocalDateTime - $os.LastBootUpTime).TotalSeconds", timeout=120)
    return int(out)


def restart(vm, minutes=30):
    asked = time.time()
    try:
        vm.powershell("Restart-Computer -Force", timeout=60)
    except (OSError, ValueError, RuntimeError, SystemExit):
        pass  # the agent goes away with it
    while time.time() < asked + 60 * minutes:
        time.sleep(10)
        try:
            # Windows keeps answering while it shuts down, so an answer alone proves nothing.
            if vm.agent_ready() and uptime(vm) < time.time() - asked:
                time.sleep(45)  # let the desktop log on
                return
        except (OSError, ValueError, RuntimeError, SystemExit):
            pass  # it went away while we asked
    raise SystemExit("Windows did not restart within %d minutes; look at its screen" % minutes)


def step(vm, name, timeout=3600):
    script = open(os.path.join(HERE, "build-box/guest-setup.ps1"), encoding="ascii").read()
    code, out = vm.powershell("$Step='%s'\n%s" % (name, script), timeout)
    if code:
        raise SystemExit("step %s failed:\n%s" % (name, out.strip()[-1500:]))
    return out.strip()


def wait_step(vm, name, minutes, every=20):
    end, last = time.time() + 60 * minutes, None
    while time.time() < end:
        time.sleep(every)
        lines = step(vm, name + "-check").splitlines() or ["busy"]
        if lines[0] == "done":
            return
        if lines[0] in ("failed", "closed"):
            raise SystemExit("%s did not finish.\n%s" % (name, "\n".join(lines[1:])))
        if lines[-1] != last:
            last = lines[-1]
            if len(lines) > 1:
                say("  " + last)
    raise SystemExit("%s did not finish within %d minutes" % (name, minutes))


def enter_product_key(vm, window):
    if step(vm, "wec7-check") == "done":
        return
    step(vm, "wec7")
    port = vm.info()["vnc"]
    print("""
  YOUR TURN: Windows Embedded Compact 7
  Its installer is now open on the VM's screen (%s).
    1. Click Begin Install, read and accept Microsoft's licence, and enter your product key.
    2. Choose a custom install and keep only the basic operating system files. If it asks for
       disc 2, leave out the CPU packages; they are not needed.
    3. Install to C:\\WINCE700 and close the installer when it is done.
  This script continues by itself.
""" % ("the QEMU window, or " * window + "vnc://127.0.0.1:%d" % port), flush=True)
    while True:
        time.sleep(15)
        state = step(vm, "wec7-check")
        if state == "done":
            return
        if state == "closed":
            raise SystemExit("the Compact 7 installer was closed before it finished. Run this again to reopen it.")


class Steps:
    """Runs named steps once, remembering in a file which ones are done."""
    def __init__(self, path):
        self.path, self.done = path, []
        if os.path.exists(path):
            with open(path) as f:
                self.done = f.read().split()

    def once(self, name, message, action):
        if name in self.done:
            return
        say(message)
        action()
        self.done.append(name)
        with open(self.path, "w") as f:
            f.write("\n".join(self.done) + "\n")


def prepare(vm, downloads, answer):
    overlay.make(os.path.join(downloads, "qt-everywhere-opensource-src-5.1.0.zip"),
                 os.path.join(downloads, "qt-toradex-wince7.zip"), os.path.join(downloads, "qt-overlay.zip"))
    payload(vm, downloads, answer)
    subprocess.run([qemu.tool("qemu-img"), "create", "-q", "-f", "qcow2", vm.path("disk.qcow2"), "80G"], check=True)


def install_and_restart(vm, name, minutes=120):
    step(vm, name)
    wait_step(vm, name, minutes)
    restart(vm)


def enable_dotnet(vm):
    step(vm, "dotnet")
    restart(vm)


def build_qt(vm):
    step(vm, "qt")
    wait_step(vm, "qt", minutes=600, every=60)


def parse_arguments():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso", help="Windows 10 or 11 x64 ISO")
    ap.add_argument("--dir", default="~/vms/sensus-build", help="where the VM lives (default %(default)s)")
    ap.add_argument("--downloads", default="~/vms/downloads", help="where downloads are kept (default %(default)s)")
    ap.add_argument("--windows-key", help="Windows product key (default: install without one)")
    ap.add_argument("--language", default="en-US", help="language of the ISO (default %(default)s)")
    ap.add_argument("--memory", type=int, default=6, help="GB (default %(default)s)")
    ap.add_argument("--cpus", type=int, default=max(2, min(8, (os.cpu_count() or 4) // 2)))
    ap.add_argument("--no-window", dest="window", action="store_false", help="only show the screen over VNC")
    ap.add_argument("--network", action="store_true", help="give the VM internet access, for example to activate Windows")
    ap.add_argument("--accept-toradex-licence", action="store_true")
    a = ap.parse_args()
    a.iso = os.path.abspath(os.path.expanduser(a.iso))
    a.downloads = os.path.abspath(os.path.expanduser(a.downloads))
    if not os.path.isfile(a.iso):
        raise SystemExit("no such file: " + a.iso)
    return a


def main():
    a = parse_arguments()
    label = check_iso(a.iso)
    vm = qemu.Machine(a.dir)
    qemu.tool("qemu-system-x86_64")
    os.makedirs(vm.dir, exist_ok=True)
    once = Steps(vm.path("steps.txt")).once

    media.fetch_all(a.downloads, a.accept_toradex_licence)
    once("prepare", "preparing the VM", lambda: prepare(vm, a.downloads, answer_file(label, a.windows_key, a.language)))
    boot(vm, a)
    once("windows", "installing Windows (about 20 minutes)", lambda: wait_agent(vm, 180))
    wait_agent(vm, 30)
    once("files", "copying installers into the VM", lambda: step(vm, "files"))
    once("dotnet", "enabling .NET Framework 3.5", lambda: enable_dotnet(vm))
    once("vs2008", "installing Visual Studio 2008 (about 30 minutes)", lambda: install_and_restart(vm, "vs2008"))
    once("sp1", "installing Visual Studio 2008 SP1 (about 20 minutes)", lambda: install_and_restart(vm, "sp1"))
    once("wec7", "installing Windows Embedded Compact 7", lambda: enter_product_key(vm, a.window))
    once("updates", "installing updates, Python and Perl (about 15 minutes)", lambda: step(vm, "updates"))
    # Sent on every run, so that a half-installed VM also gets repaired scripts.
    guest.push(vm, os.path.join(HERE, "build-box"), r"C:\sensus\dl\build-box")
    once("sdk", "unpacking and fixing the Toradex SDK", lambda: step(vm, "sdk"))
    once("qt", "building Qt (an hour or more)", lambda: build_qt(vm))
    say("building the app package")
    guest.package(vm, os.path.join(a.downloads, "sensus-sdk.zip"))
    print("\nThe build VM is ready in %s\nNext: python3 emulation/install-wince-vm.py" % vm.dir)


if __name__ == "__main__":
    main()
