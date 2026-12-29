# The WinCE bench VM: how it compares with the IHU

Setup and daily use are in [../README.md](../README.md). This page records what matches the
real unit, what does not, and the evidence. Grades: A = matches, B = stand-in.

| File | Purpose |
|---|---|
| `patch_nk.py` | kernel image: IHU screen size and RAM |
| `disks.py`, `fat32.py` | the HDD and eMMC images, reproducible and without root |

`../install-wince-vm.py` uses these to build the VM and `../bench.py` runs it.

## Hardware

- **RAM (A, ~97 %):** System Properties reports **2068228 KB**; the IHU's APM log
  reports `PhysicalMem` total 2126252 KB. The stock Milek7 BSP stops at 256 MB
  (236036 KB) whatever QEMU provides, so `patch_nk.py` adds a CE `RamTable`
  for 0x90000000-0xFFEFFFFF. Keep the VM at exactly 2 GiB. This is the ceiling:
  RAM starts at 0x80000000 on `vexpress-a15`, leaving 2 GiB of 32-bit addresses.
- **CPU (A):** `vexpress-a15` + `cortex-a15`, with the MIDR overridden to the IHU's
  own value: `-global cortex-a15-arm-cpu.midr=0x413fc0f2` (r3p2; `IHUInfo.txt`
  `CPU Ver. : 413fc0f2`). QMP `qom-get ... midr` returns 1094697202 = 0x413FC0F2 and
  the NK boots. Core count remains open.
- **Storage (A/B):** the eMMC uses QEMU's native `emmc,drive=emmc` with a sparse
  8 GiB qcow2 copy (`emmc.img`; QEMU requires a power-of-two eMMC size). QMP
  `info block` shows it attached to the eMMC device. The HDD is
  `virtio-blk-device,drive=hdd`; `info blockstats` showed 5,266,944 bytes and
  10,287 reads, so the HDD path is live. It is an ATA stand-in, not a real ATA
  HDD: capacity, ATA password/encryption, and the reference unit's exact HDD
  geometry remain open.
- **Folder and file names (A):** `disks.py` recreates names seen in the reference
  unit's logs, minus its dates and IDs, on `\HDD1`..`\HDD9` and `SD`, `SD2`, `SD3`. All files are empty except the app
  on HDD3. CE shows the HDD volumes as `\Mounted Volume`..`\Mounted Volume9`, not `\HDDn`.
  Volume sizes, HDD1/HDD8/HDD9 contents and the real eMMC layout are open.
- **Display (A):** the desktop runs at **768x1024**, the IHU's app canvas, instead of
  1024x600. Also from `patch_nk.py` (mode info, display settings and PL111 timing).
- **Grounding:** `docs/ARCHITECTURE.md` §3.1 leaves the reference unit's
  3.0/3.1/3.2 revision unidentified. These are evidence-based approximations,
  not a claim of an exact IHU 3.2 clone.

Only `nk.exe` (the board layer) is patched; `kernel.dll`, `coredll.dll` and all other modules
stay byte-identical. The original image is kept next to the patched one.

## Windows CE version: IHU vs bench (2026-12-28, verified)

| | IHU | Bench |
|---|---|---|
| OS version | `Windows CE version 7.00` (`SER_MSG.LOG`, DiPOClient) | Version 7.00 (System Properties) |
| CE build | not logged | 1687 (System Properties) |
| Kernel | `OS-VOLVO_SPA_Plus-00.00.90 SSB-Mode` | generic Milek7 NK |
| `coredll.dll` base | 0x40010000 (`Exception.log`) | 0x40010000 (ROM TOC) |
| `kernel.dll` base | 0x80044000 (derived from `Exception.log`) | 0x80004000 (ROM TOC) |

- **PROVEN:** same OS version, 7.00.
- **PROVEN:** not the same binaries. The IHU's C++ throw reports
  `coredll.dll+0x385ac`; in the bench coredll that offset is in the crypto API code.
- **OPEN:** the IHU's CE build/QFE level. The differing layout can come from updates or
  from Volvo's component selection, so it does not show which build the IHU has.
- An exact match needs the IHU's own OS image. OpenIHU documents an emulator kit that
  boots it on this same QEMU machine, but it needs firmware files from your own unit
  (`emulator.md` in the [OpenIHU](https://github.com/x119/OpenIHU) SDK docs).

## FileExport on the bench (2026-12-28, verified)

`FileExport.exe` starts, renders its QML UI and responds to clicks (opened
`Mounted Volume6`). Launch is direct, bypassing QtArbiter/HMIManager:
`"\Mounted Volume3\Qt\0x00000080\app\FileExport.exe"`.

| Part | Bench source |
|---|---|
| `IVIExtension.dll` | stub, `../stubs/ivi/` |
| `libEGL.dll`, `libGLESv2.dll` | remote GL driver, `../stubs/glremote/` (see GPU below) |
| Qt5Core/Gui/Qml/Quick/Network/V8/Widgets, `platforms/qwindows.dll`, `QtQuick*` modules | real CE7-ARM Qt 5.1 build |
| Controls QML | real, with `Accessible.*` removed by `../stubs/strip_accessible.py` (this Qt has no accessibility) |
| `COREDLL.dll` | NK |
| `QtVictoriaIF.dll` | not imported |

- `qwindows.dll` belongs in `app\platforms\`; Qt does not look in `app\plugins\platforms\`.
- **Never deploy the stub DLLs to a car.** The real unit supplies its own.
- `requestFullScreenView` in the IVIExtension stub gives the app the whole 768x1024
  screen by moving the CE title bar off-screen.
- Open: QtArbiter/HMI integration, `notify*WidgetState` signals and USB export are not emulated.

## GPU (2026-12-29, verified)

The bench does not run the PowerVR chip's driver stack. Its driver forwards OpenGL ES 2.0 calls
through shared VM memory to `glhost` on the laptop, which runs them on the host GL (Mesa), with a
real GLSL compiler. `bench.py up` starts `glhost` with the
VM and it ends with it; an app that finds no `glhost` gets no EGL.

`install-wince-vm.py` builds `glhost`, on Linux only. macOS and Windows use the software
renderer instead. `bench.py --gpu rogue` starts the same `glhost` with the **Rogue profile**
(adr/0005): a precision/caps table feeds the chip's values to `glGetShaderPrecisionFormat`,
shaders get an exact fp16 quantization preamble (`stubs/glremote/pvr_quant.c`, exhaustively
tested against Python's IEEE-half conversion), and mediump/lowp assignments, varying writes and
float returns are quantized at the storage points the rewriter understands — constructs it does
not understand pass through unquantized and are logged in `glhost.log`. Rendering is forced to
llvmpipe, single-threaded, for deterministic pixels. What stays unmodelled in every profile:
blending and interpolation internals, texture-filter rounding, driver bugs and speed.

- **IHU GPU: PowerVR Rogue, inferred.** `ddi_rgx.dll` and `DRV_RGX.LOG` in the logs are
  Rogue (RGX) names. The model, G6400, is assumed from the R-Car H2 SoC, which
  is itself community-sourced. OpenIHU's notes say SGX, which does not fit the RGX names.
  The driver's version, limits and extensions are not in the logs.
- **Limits:** the values shared by five Series 6 reports (G6200 x2, G6230, G6430, "Han")
  on opengles.gpuinfo.org: 8192 textures, 15 varyings, 224/256 uniform vectors, 16
  texture units. Only 21 of their 44 common extensions are advertised: those that
  work without extra entry points. PVRTC textures, framebuffer fetch and program
  binaries are therefore missing.
- **Limits are reported, not all enforced:** oversized textures are refused, but a
  shader using too many varyings or uniforms can still link here and fail on the car.
- **Strictness:** GLSL ES 3.00 shaders and ES 3 contexts are refused. The IHU may allow them.
- **Configs:** RGB565 and RGBA8888, both with D24S8 (assumed; RGB565 is per OpenIHU).
- **Not modelled:** PowerVR driver bugs and speed. `highp` is 32-bit here as there; in the
  **rogue profile** `mediump`/`lowp` are quantized to the chip's half-precision grid (seeded
  from the GLSL ES 1.00 spec minimums, regraded in the Rogue research note), so precision
  bugs surface; in the plain host profile they run at higher precision than on PowerVR and
  precision bugs can hide.
- **Speed:** about 75 ms per full-screen frame in the VM, 1.25 ms in the laptop loopback.
  With the laptop in its power-saver profile (CPU capped at 2 GHz) it was about 183 ms.
  Do not use the bench for performance work.
- **Tests:** `../stubs/tests/test_gl.sh` (laptop) and `gltest.exe` (VM, log
  `\Temp\gltest.log`): 26/26 checks at 16 and 32 bpp in both.
- `../stubs/softgl/` is the older software renderer. It needs no `glhost` but only knows Qt's
  built-in shaders. Both are in every app package; the installer picks one.
