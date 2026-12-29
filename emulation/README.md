# Emulation: a car-free Sensus bench

A Windows CE 7 VM that resembles the SPA IHU closely enough to run our apps, and a Windows VM
that compiles them.

| Script | What it does |
|---|---|
| `install-all.py` | runs the two below, in order |
| `install-build-vm.py` | the Windows 10/11 build VM: installs Windows and every compiler, builds Qt and the app package |
| `install-wince-vm.py` | the WinCE bench VM |
| `bench.py` | uses the WinCE VM: start, stop, click, screenshot, copy files |

They run on Linux, macOS and Windows with plain Python and QEMU.

## Setup guide

### 1. What you need

- **A computer with an x86-64 processor** and virtualisation switched on, for the build VM.
  The WinCE VM alone also runs on ARM computers such as Apple Silicon Macs.
- About 60 GB of free disk and 8 GB of free memory.
- **A Windows 10 or 11 x64 ISO** from Microsoft
  ([Windows 11](https://www.microsoft.com/software-download/windows11),
  [Windows 10](https://www.microsoft.com/software-download/windows10ISO)).
  Avoid the evaluation edition: without internet it shows as expired straight away.
- **A Windows Embedded Compact 7 product key.** The disc is downloaded for you, the key is not.
- This repo, Python 3.9 or newer, and QEMU 9.1 or newer:

| System | Install |
|---|---|
| Fedora | `sudo dnf install python3 qemu-system-arm qemu-system-x86 qemu-img gcc libglvnd-devel` |
| Debian/Ubuntu | `sudo apt install python3 qemu-system qemu-utils gcc libegl-dev libgles-dev` |
| macOS | `brew install python qemu` |
| Windows | `winget install Python.Python.3.12 SoftwareFreedomConservancy.QEMU`, then turn on "Windows Hypervisor Platform" under "Turn Windows features on or off" and restart |

On Windows type `py` where this guide says `python3`.

### 2. Install

```sh
python3 emulation/install-all.py path/to/Windows.iso
```

This downloads about 8 GB and then takes three to four hours, mostly unattended. You are needed twice:

1. **At the start:** accept the Toradex SDK licence.
2. **After Visual Studio is installed:** Microsoft's Compact 7 installer opens on the VM's
   screen. Accept its licence, enter your product key and follow the instructions the script
   prints.

If anything stops, run the same command again. It continues where it was.

To set up only one VM, run `install-build-vm.py path/to/Windows.iso` or `install-wince-vm.py`.
Without the build VM you get a bare CE 7 desktop, with no app on it.

### 3. Use it

```sh
python3 emulation/bench.py up --window       # start the WinCE VM
python3 emulation/bench.py app               # run FileExport
python3 emulation/bench.py gltest            # graphics checks, about a minute
python3 emulation/bench.py get '\Temp\gltest.log' gltest.log
python3 emulation/bench.py shot screen.png
python3 emulation/bench.py down
```

After changing the app or a stub:

```sh
python3 emulation/build-box/guest.py up
python3 emulation/build-box/guest.py package
python3 emulation/build-box/guest.py down
python3 emulation/install-wince-vm.py        # with the WinCE VM stopped
```

The VMs live in `~/vms/sensus-build` and `~/vms/sensus-wince`, downloads in `~/vms/downloads`.

### If something goes wrong

| Problem | Try |
|---|---|
| Windows setup asks a question | Answer it on the VM's screen. For an ISO in another language, start over with `--language`, e.g. `--language nl-NL` |
| A download fails | Run the script again; it resumes. Or save the file yourself under the name it prints |
| `/dev/kvm is not usable` | Turn on virtualisation in the BIOS and add yourself to the `kvm` group |
| "This app may not work correctly: SQL Server 2005" appears | Ignore it. It is an optional part of Visual Studio that is not used |
| A step inside Windows fails | Look at the VM's screen and at `C:\sensus\qt.log`, then run the script again |
| Start again from nothing | Stop the VM and delete its folder. The downloads are kept separately |

## What has been tested

| Part | Linux | Windows | macOS |
|---|---|---|---|
| Install, boot and use the WinCE VM | yes | yes | yes (Apple Silicon) |
| FileExport in the WinCE VM | yes, both renderers | no | no |
| Build VM: Windows 11, .NET, Visual Studio, SP1, unattended | yes | no | no |

- `install-all.py` has not been run from start to finish. The build VM was tested in two parts:
  - **A fresh VM**, up to the Compact 7 installer, which needs a product key we did not have for
    it. The updates, Python and Perl that come after it also install there.
  - **A copy of our older, hand-made VM**, which already had Visual Studio 2008 and Compact 7.
    There the script unpacked the SDK, built Qt (75 minutes) and made the app package. That
    package runs in a fresh WinCE VM.
- Not covered by either part: the Compact 7 install itself, and Qt on a VM made entirely by the
  script.
- The Visual Studio update KB2483802 failed with error 1605 on the older VM, which has the
  Standard edition. It installs on the Professional edition that the script uses.
- Windows 10 ISOs, normal (not evaluation) Windows 11 ISOs and other languages are untested.

## Graphics

Three GL profiles, picked at `bench.py`/`install-wince-vm.py` time:

- **host** (default, Linux): the WinCE VM draws on your computer's GPU through
  `stubs/glremote/` — the guest client ships OpenGL ES 2.0 calls over shared VM
  RAM to `glhost`, which runs them on Mesa.
- **rogue** (`--gpu rogue`): the PowerVR Rogue profile of the same `glhost` —
  the precision/caps table serves the chip's values to
  `glGetShaderPrecisionFormat`, shaders get the fp16 quantization preamble, and
  mediump/lowp assignments, varying writes and float returns are wrapped so the
  bench closes the precision gap the host profile has. Rendering is forced to
  llvmpipe, single-threaded, so the same shader gives the same pixels anywhere.
  `stubs/glremote/pvr_quant.c` is the exact fp16 reference, exhaustively tested
  against Python's IEEE-half conversion.
- **software** (`--software-gl` at install time, or no glhost binary): the
  in-guest renderer `stubs/softgl/`, on macOS and Windows too. It only knows
  Qt's own shaders, so custom `ShaderEffect`s may look wrong there.

The rogue profile emulates behaviour, not speed or driver bugs: blending and
interpolation internals, texture-filter rounding and performance are still the
host's. `--software-gl` forces the software profile on Linux.

## CPU parity

The bench pins the CPU facts the WinCE guest can see or measure: a Cortex-A15
MIDR (`0x413fc0f2`, the value measured on the reference unit) and four cores
(`-smp 4`; the unit's main CPU has at least three — 3-vs-4 stays open, the
guest's own APM accounting never shows per-core numbers). Instruction
semantics come from QEMU's TCG and are already correct. Not modelled: cycle
timing, cache geometry, frequency scaling, and the unit's separate sub-CPU —
the bench emulates the main-CPU (M-CPU) side only. Decision and evidence:
[adr/0006-cpu-parity.md](../adr/0006-cpu-parity.md) and
[`docs/updates/research-ihu-cpu-configuration.md`](../docs/updates/research-ihu-cpu-configuration.md).

## Where everything comes from

The repo holds our own code only, plus a patch to Qt under Qt's own licences. The scripts
download the rest and check it against known SHA-256 or MD5 sums; the two GitHub archives are
pinned by commit.

| Item | Source |
|---|---|
| CE 7 kernel image | [Milek7/wince-qemu](https://github.com/Milek7/wince-qemu), patched locally |
| Visual Studio 2008 Professional trial, SP1 | Microsoft |
| Windows Embedded Compact 7, disc 1 | [archive.org](https://archive.org/details/dvd1_20220930); needs your own key |
| Toradex CE7 SDK, VS2008 updates | Toradex |
| Qt 5.1.0 source | qt.io, with [sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7) and our patch in `build-box/qt/` |
| `sensus-sdk` | [sls13n/sensus-sdk](https://github.com/sls13n/sensus-sdk) |
| Python 2.7, Strawberry Perl, virtio drivers | their own projects |
| Volvo software | none, and none is needed |

The Visual Studio trial lasts 90 days. The scripts only use its command-line compiler.
You are responsible for having the licences these products require.

## Never put the bench package on a car

It contains stub versions of `IVIExtension.dll`, `libEGL.dll`, `libGLESv2.dll` and
`dnsapi.dll`. The real unit has its own.

## What the bench does not show

- It is generic CE 7.00, not Volvo's OS build.
- QtArbiter, the HMI shell, its show/hide signals and USB export are not emulated.
- The GPU is not a PowerVR: limits are assumed from related chips, and speed and
  driver bugs differ. The `--gpu rogue` profile closes the precision and caps
  part of that gap (see Graphics above); speed stays host hardware's.
- CPU cycle timing, cache geometry, DVFS and the separate sub-CPU are not modelled
  (see CPU parity above). QEMU provides four Cortex-A15 cores with the unit's MIDR;
  whether this WinCE kernel uses all four is not yet verified.

Details and evidence: [wince/README.md](wince/README.md). Build VM: [build-box/README.md](build-box/README.md).

## Tests

```sh
PYTHONPATH= python3 -m unittest discover -s tools/tests   # includes test_emulation.py
emulation/stubs/tests/test_gl.sh                          # both GL drivers, Linux only
```

`.github/workflows/emulation.yml` installs and boots the WinCE VM on Linux, Windows and macOS
whenever a pull request changes this folder.
