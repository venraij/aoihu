# Emulation: WinCE bench VM + Windows build VM

Start at `emulation/README.md` in the lab repo (setup guide, sources, test status) and
`emulation/wince/README.md` (what matches the IHU, with evidence). If the checked-out branch has no
`emulation/`, look for it on `origin/feat/emulation`; the older `vm/`, `vms/` and
`apps/FileExport_app/stub/` are what it replaces.

## Requirements for the install scripts
- Exactly three install scripts: `install-build-vm.py ISO`, `install-wince-vm.py`, and
  `install-all.py ISO` that runs both. Input is only the Windows ISO; everything else is downloaded.
- They run on Linux, macOS AND Windows: stdlib Python + plain QEMU over QMP. No bash, mtools,
  vncdo or patch(1) in anything a user must run, and libvirt only as an optional extra on Linux.
- The README holds a real setup guide and says plainly what has and has not been tested.
- Missing IHU parts are stubbed or emulated; memory, screen, CPU ID and CE version follow the real unit.
- No third-party binaries or unlicensed code in the repo: script the download and pin a checksum.

## Daily loop
1. `python3 emulation/build-box/guest.py up`, then `guest.py package` (compiles stubs + app).
2. `python3 emulation/install-wince-vm.py` with the bench stopped (rewrites the app volume).
3. `python3 emulation/bench.py up`, `gltest`, `app`, `get '\Temp\X.log' F`, `shot F.png`, `down`.
4. Judge by a fresh screenshot plus the log. Delete old screenshots first: a stale one looks like a pass.

## libvirt / virt-manager (`emulation/virt.py`)
- Optional: with libvirt the scripts define each VM in `qemu:///session` (name = folder name, uuid from the folder
  path) and start it with `virsh`; without it they run QEMU directly. Test both routes after touching `qemu.py`
  or `bench.py`, plus start and force-off through `virsh` behind the scripts' back.
- `qemu-with-glhost` is the domain's emulator, so the GPU helper also starts from virt-manager.
- `<seclabel type='none'/>` avoids the SELinux label problem for disks in `$HOME`. Give x86 a one-socket CPU
  topology: Windows ignores processors beyond a few sockets.
- Undefine test domains (`virsh -c qemu:///session undefine NAME`) as well as deleting their folder.

## Testing changes safely
- Use a second VM (`--dir ~/vms/<name>`), never your existing `wince` or `win11`; delete it afterwards.
- To exercise steps that need the licensed toolchain, clone the build box:
  `cp --reflink=always win11.qcow2 clone/disk.qcow2`, `qemu-img check -r all` on the CLONE (a live copy has
  refcount errors), boot it with `-nic none`, wipe what the steps should recreate, and preseed `steps.txt`.
  Testing on the hand-made box itself hides bugs, because leftover files stand in for generated ones.
- Run every generated-file path at least once from nothing for the same reason.
- The Compact 7 product key and all licence prompts (Microsoft, Toradex) are yours to enter or accept.
- Before touching `wince/fat32.py` or `disks.py`, hash the images they build and compare afterwards; builds
  are deterministic, so any difference is a behaviour change. Include folders with many long names: each
  long name takes several directory entries.
- `emulation/stubs/tests/test_gl.sh` tests both GL drivers without a VM; it also runs in a plain
  `fedora` container without a GPU.
- The app slot and package paths are defined once, in `emulation/paths.py`; batch files, docs and the
  car deploy script still spell them out, so grep for the slot when renumbering.
- The cross-platform check is the `emulation` GitHub workflow; it covers the WinCE VM and the GL drivers
  (Linux), not the Windows build VM. Its Windows job can take 10 to 20 minutes, so poll in short calls.
- The GPU route keeps the guest's 2 GiB RAM in `/dev/shm`. Containers default to 64 MB, where QEMU starts and
  then dies or hangs, so pass `--shm-size=3g`. The installer picks this route as soon as gcc and the EGL headers
  exist, so adding packages to the CI image changes which route it tests.
- Reproduce a failing Linux CI job locally: `podman run --shm-size=<CI value>` on the workflow's image with its
  exact steps, before pushing a fix. Each push costs a 20 minute Windows run.
- `emulation/` is in the SHARED set: lab and public stay byte-identical, including `tools/tests/test_emulation.py`
  and `.github/workflows/emulation.yml`. Lab-only, never copy to public or link from the shared READMEs:
  `build-box/{HAND-MADE-BOX.md,VS2008-INSTALL.md,win11-boot-troubleshooting.md,check-toolchain.ps1,build-fileexport.ps1,deploy-to-ihu.ps1,install-helper-tools.ps1}`
  and `wince/LIBVIRT-NOTES.md`.
- Keep real dates, fault codes and IDs from the unit's logs out of `disks.py`; the public guard does not catch those.

## WinCE guest pitfalls
- Send a key as press+release in ONE QMP `input-send-event`. Holding keys (`send-key` hold-time) makes a
  busy CE repeat them, and `0xx00000080` in the Run box reads as "cannot find file or a component".
  Before blaming a DLL, dismiss the error and read the Run box.
- Wait for the taskbar plus an unchanged screen, not a fixed sleep: boot time varies with host load.
- Guest writes reach the disk image late; poll the image for the file.
- `dir` hides ROM system files, so do not grep it for coredll.
- Find an app's window with `EnumWindows`; `GetWindow(GetDesktopWindow(), GW_CHILD)` only reaches the
  shell's icon list. For full screen, push the frame off-screen with `AdjustWindowRectEx`: removing the
  style leaves Qt's cached frame margins, so geometry and clicks are off.
- CE takes RAM beyond the BSP's limit through `OEMGLOBAL.pfnGetOEMRamTable`. Change board constants by
  patching nk.exe (`patch_nk.py`), so every Microsoft module stays identical.

## App package
- `qwindows.dll` goes in `app/platforms/`; Qt searches `<exe dir>/platforms`, not `plugins/`.
- Ship the QML modules and `Qt5Widgets.dll` beside the exe and run `strip_accessible.py`: this Qt has no
  accessibility, so Controls fail otherwise.
- Qt imports EGL/GLES by ORDINAL: keep the `.def` ordinals. The GL DLLs in WINCE700 drive real GPUs and
  return a null EGLConfig in QEMU.
- `glremote` + `glhost` render on the host GPU (Linux); `softgl` is the fallback elsewhere and only knows
  Qt's own shaders. An app that gets no EGL after 15 s means glhost is not running.
- Never put the stub DLLs on a car.

## Windows build VM pitfalls
- Files that qmake or cmd.exe read must be ASCII without BOM: PowerShell 5 `Set-Content -Encoding UTF8`
  writes one, and qmake then reports `Start tag expected` and no CE SDK.
- VS2008/WEC7 installers need the logged-on desktop, not the agent's service session: start them with an
  interactive scheduled task and poll for their result.
- VS2008 Professional trial + SP1 install unattended (`/q /full /norestart`, `/q /norestart`). KB2483802
  returns 1605 on Standard edition; that is an edition mismatch, not a broken installer.
- Poll the guest agent tolerantly: a busy guest misses calls for a minute. Retry the sync and status
  polls, never a `guest-exec` that may already have started.
- Silence in setup logs is not a hang. Compare the clock with the last log line and check msiexec CPU.
- After a restart, compare Windows' uptime with the time since you asked. The agent keeps answering
  during shutdown, so an answer alone can come from the old session.
- Treat a control-socket timeout as "busy", and only a refused or missing socket as "stopped". Otherwise
  the scripts forget a VM that is still running.
- Evaluation Windows without internet shows as expired at once; use a normal ISO for a VM to keep.
- Compact 7 installer: Custom install, tick only Platform Builder. The ARM compiler (`sdk/bin/i386/arm/cl.exe`)
  and `altcecrt.h` sit in the hidden `OSCommon` package (`OS\common\Common.msi` on disc 1), which the
  installer only adds together with a CPU option, and those need disc 2 or a large download. The
  `wec7-common` step installs that MSI directly with `WINCE=C:\WINCE700`.
- A step that needs the user's hands must print the exact choices and checkboxes, in the script and the README.
- Make a completion check tell "never installed", "installed but a part is missing" and "done" apart. One
  catch-all message blames the user for a missing package. When a check disagrees with
  what the person who built the VM believes, test each condition in the VM and read
  the installer's logs before reopening the installer.
- The Compact 7 setup logs in the guest's `%TEMP%` hold the product key in plain text: filter `key|PID` lines
  before printing them, and never copy those logs out.
- Closing a QEMU GTK window powers the VM off. The build VM uses `gtk,window-close=off`; start long unattended
  runs with `--no-window` and watch over VNC.
- `FileNotFoundError` or refused on `agent.sock` means QEMU has ended, not that the guest step failed. Check
  `qemu.log`, `coredumpctl` and the journal for the cause. A leftover `vm.json` means `stop` was not used.
- Resume an interrupted Qt build instead of restarting it: `configured.txt` skips unpack and configure, and nmake
  continues. First look for zero-length or all-zero files among the newest outputs; an empty
  `.qmake.cache` is normal.
- Before starting a long run, check free memory (the VM takes 6 GB) and that no other install script is running.
- "The build VM is ready" only proves the package was made. Install it in a throwaway WinCE VM, then run
  `gltest` and `app` and look at the screenshot before calling it working.

## Downloads
- Compare size and hash, not the HTTP status: Toradex answers GET with a licence page (HEAD shows the zip).
- Large Microsoft/archive.org transfers drop; resume with ranges, and restart from zero if the resumed
  file's hash is wrong.

## Performance numbers
- Check `powerprofilesctl get` before comparing timings: the laptop's power-saver profile caps the CPU and
  more than doubles frame time, which looks like a regression.
