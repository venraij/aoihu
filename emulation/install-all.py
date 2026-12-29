#!/usr/bin/env python3
"""Install both VMs: first the Windows build VM, then the WinCE bench VM.

  install-all.py PATH/TO/Windows.iso

Extra options go to install-build-vm.py; see its --help. If it stops, run it again.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(sys.argv) > 1 else 2
    for script, args in (("install-build-vm.py", sys.argv[1:]), ("install-wince-vm.py", [])):
        print("== " + script, flush=True)
        code = subprocess.call([sys.executable, os.path.join(HERE, script), *args])
        if code:
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
