#!/usr/bin/env python3
"""Use the Windows build VM through its guest agent (no network needed).

  guest.py up [--window] | down     start the VM with the discs it was installed from | stop it
  guest.py package                  build the stubs and FileExport and collect the app package
  guest.py ps SCRIPT.ps1 [SECONDS]  run a PowerShell script in the VM
  guest.py push LOCAL GUEST         copy a file or directory in
  guest.py fetch GUEST LOCAL        copy a file out
"""
import argparse
import io
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
EMULATION = os.path.dirname(HERE)
sys.path.insert(0, EMULATION)
import paths
import qemu


def for_windows(name, data):
    """cmd.exe and the CE linker want CRLF, whatever the checkout has."""
    if name.endswith((".bat", ".cmd", ".def", ".ps1")):
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return data


def push(vm, local, guest):
    if os.path.isfile(local):
        with open(local, "rb") as f:
            vm.write_file(guest, f.read())
        return
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(local):
            dirs[:] = [d for d in dirs if d not in ("build", "__pycache__", ".git")]
            for name in files:
                full = os.path.join(root, name)
                with open(full, "rb") as f:
                    z.writestr(os.path.relpath(full, local).replace(os.sep, "/"), for_windows(name, f.read()))
    vm.write_file(guest + ".zip", buf.getvalue())
    code, out = vm.powershell("$ErrorActionPreference='Stop'; Remove-Item '%s' -Recurse -Force -ErrorAction SilentlyContinue; "
                              "Expand-Archive -Force '%s.zip' '%s'; Remove-Item '%s.zip'" % (guest, guest, guest, guest))
    if code:
        raise SystemExit("push failed: " + out)


def push_sdk(vm, sdk_zip):
    """Unpack sensus-sdk to C:\\sensus\\sensus-sdk, unless it is already there."""
    code, out = vm.powershell(r"New-Item -ItemType Directory -Force C:\sensus\emulation | Out-Null; Test-Path C:\sensus\sensus-sdk\sdk\spa")
    if "True" in out:
        return
    with open(sdk_zip, "rb") as f:
        vm.write_file(r"C:\sensus\sdk.zip", f.read())
    code, out = vm.powershell(r"""$ErrorActionPreference='Stop'
Remove-Item C:\sensus\sdk-tmp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive C:\sensus\sdk.zip C:\sensus\sdk-tmp
Move-Item (Get-ChildItem C:\sensus\sdk-tmp)[0].FullName C:\sensus\sensus-sdk
Remove-Item C:\sensus\sdk-tmp,C:\sensus\sdk.zip -Recurse""")
    if code:
        raise SystemExit("could not unpack sensus-sdk: " + out)


def unpack(archive, dest):
    """Replace dest with the contents of a zip made by .NET Framework, which writes backslashes."""
    shutil.rmtree(dest, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            path = os.path.join(dest, *name.split("/"))
            if name.endswith("/"):
                os.makedirs(path, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(z.read(info))


def package(vm, sdk_zip):
    push_sdk(vm, sdk_zip)
    for local, name in ((os.path.join(EMULATION, "stubs"), "stubs"), (HERE, "build-box"), (paths.APP_SOURCE, "FileExport_app")):
        push(vm, local, "C:\\sensus\\emulation\\" + name)
    code, out = vm.execute(r"C:\Windows\System32\cmd.exe", "/c", r"C:\sensus\emulation\build-box\build-bench.bat", timeout=1800)
    if code:
        raise SystemExit("build failed (%d):\n%s" % (code, out.strip()[-3000:]))
    with open(os.path.join(HERE, "package-bench.ps1")) as f:
        code, out = vm.powershell(f.read())
    print(out.strip())
    if code:
        raise SystemExit("packaging failed (%d)" % code)
    unpack(vm.read_file(r"C:\sensus\emulation\bench-app.zip"), paths.APP_PACKAGE)
    subprocess.run([sys.executable, os.path.join(EMULATION, "stubs/strip_accessible.py"),
                    os.path.join(paths.APP_PACKAGE, "app", "QtQuick")], check=True)
    print("app package ready in", paths.APP_PACKAGE)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="~/vms/sensus-build")
    ap.add_argument("--downloads", default="~/vms/downloads")
    ap.add_argument("--window", action="store_true", help="open the VM in a window (with up)")
    ap.add_argument("action", choices=["up", "down", "package", "ps", "push", "fetch"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    least, most = {"ps": (1, 2), "push": (2, 2), "fetch": (2, 2)}.get(a.action, (0, 0))
    if not least <= len(a.args) <= most:
        ap.error("wrong number of arguments for " + a.action)
    vm = qemu.Machine(a.dir)
    if a.action == "up":
        print("screen: vnc://127.0.0.1:%d" % vm.restart_saved(a.window)["vnc"])
    elif a.action == "down":
        if vm.running() and vm.agent_ready():
            vm.shutdown()
        vm.stop()
    elif a.action == "package":
        package(vm, os.path.join(os.path.expanduser(a.downloads), "sensus-sdk.zip"))
    elif a.action == "ps":
        with open(a.args[0]) as f:
            code, out = vm.powershell(f.read(), int(a.args[1]) if len(a.args) > 1 else 600)
        print(out)
        return code
    elif a.action == "push":
        push(vm, *a.args)
    else:
        with open(a.args[1], "wb") as f:
            f.write(vm.read_file(a.args[0]))


if __name__ == "__main__":
    sys.exit(main())
