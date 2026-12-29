# Sensus app build (WinCE 7 ARM) — toolchain, .pro conventions, build, deploy

How to build a Sensus SPA app (FileExport and future apps) to a WinCE 7 ARM `.exe`
on the win11 build box. The build box runs the staged PowerShell scripts under
`emulation/build-box/` (older checkouts: `vm/`);
this reference is the build contract they encode.

## Toolchain (manual prerequisite — NOT bundled in the SDK)
The `vendor/sensus-sdk` bundle ships only `lib/ce7-arm/` + `include/reconstructed` +
`sdk/spa/` sources. It does NOT ship the compiler toolchain. Install:
- **Visual Studio 2008 (vC9)** — provides `nmake` + the MSVC toolset. The stock
  `vcvarsall.bat`/`vcvars32.bat` can exit 0 while leaving PATH untouched (see
  "Post-install repairs" below) — set PATH/INCLUDE/LIB with a custom env script and
  verify `where cl` before building.
- **Qt 5.1.1 for WinCE 7 ARM** (Toradex CE7 build) — provides the WinCE `qmake.exe` +
  the `Qt5*.lib/.dll` set. Confirm `qmake -query QMAKE_XSPEC` reports a **wince** spec, not
  a desktop one. `QMAKE_SPEC` may report the host `win32-msvc2008`; use
  `QMAKE_XSPEC` and the ARM link flags to confirm the CE target.
- **Windows CE 7 SDK / Platform Builder** — provides the armv4i cross compiler.
None are in a default package feed; one-time manual install. `emulation/build-box/check-toolchain.ps1`
detects all three and exits 0 only when present.

## Installing VS2008 on the win11 build box
- **Default: `emulation/install-build-vm.py ISO`** installs .NET 3.5, VS2008 Professional trial, SP1 and
  the updates unattended. The Express notes below only matter for repairing the older hand-made box,
  which became complete with VS2008 Standard SP1, not Express.
- **Enable .NET Framework 3.5 BEFORE running the VS2008 bootstrapper.** With NetFx3
  "Disabled with Payload Removed" the bootstrapper dies with 1603
  (`HRESULT -2147023293` = `0x80070643`; log tail `RunNGENAction: FindFrameworkVersion failed`).
  Fix: `dism /online /enable-feature /featurename:NetFx3 /all` (pulls from WU), then reboot;
  confirm `HKLM\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5` -> `Install=1 SP=1`.
  PROVEN: enabling it cleared the 1603 and the install proceeded further.
- **Diagnose the bootstrapper through `C:\Windows\Temp\dd_*.txt`** (`dd_depcheck_*`,
  `dd_error_*`, `dd_install_*` per product) — the bootstrapper writes its own logs there, not
  to `%TEMP%`; `setup.exe /log` and the `HKLM\SOFTWARE\...\Installer` verbose-logging registry
  both produce nothing for it.
- Facts about the Express-w-SP1 ISO (PROVEN — do not re-derive): `vs_setup.MS_` (2.5 MB) is a
  valid OLE/MSI but a **stub** — direct `msiexec /i` on it reaches `CA_LaunchCondition_4`
  ("run Setup.exe"), so msiexec CAN open it. `Ixpvc.exe` (61 MB) is the real product SFX
  ("Microsoft Visual C++ 2008 Express Edition - ENU Setup" v9.0.30729.01) and embeds
  `vs_setup.msi` + `vs_setup.cab` + `WCU\vcredist`; run with `/qb` it only writes
  `%TEMP%\VSWn\` MSI log dirs and exits without installing. Carving its cabinet (MSCF at
  offset 17231) yields a self-referential 61.6 MB cab that `expand.exe` will not unpack.
- RESOLVED: the C++ Express component installed successfully (the installer was run from
  the Express-w-SP1 ISO manually); the `2203`/`STG_E_FILENOTFOUND` switch lottery was not
  the deciding factor. Post-install the toolset needed two repairs — see
  "Post-install repairs" below.
- Guest PowerShell performance: avoid per-byte PowerShell loops on files >~10 MB — a
  byte-by-byte `foreach` over the 61 MB SFX timed out. Use
  `[System.Text.Encoding]::ASCII.GetString($bytes)` + `IndexOf` for scans, and
  `[Array]::Copy` for carving offsets.

## Post-install repairs (vC9 on a fresh Express install)
Check these before blaming the build scripts — two breaks were observed on a fresh
Express-w-SP1 install:
- **`cl.exe` exits `0xC0000135` (STATUS_DLL_NOT_FOUND) with no output at all.** The
  compiler needs `MSVCR90.dll`/`msvcp90.dll`/`mspdb80.dll`; the Express install registers
  the redist but never drops those DLLs into `System32`/`SysWOW64`. Fix: copy
  `msvcr90.dll` + `msvcp90.dll` from `VC\redist\x86\Microsoft.VC90.CRT\` and `mspdb80.dll`
  from `Common7\IDE\` into `VC\bin` — an exe's own directory is searched first.
  `dumpbin /dependents` can return EMPTY on these exes; recover the import list by parsing
  the PE import directory in PowerShell (`magic`, `numRvaDirs`, `importRva` -> walk
  `IMAGE_IMPORT_DESCRIPTOR` at `fileOff`).
- **`vcvarsall.bat` exits 0 but leaves PATH unchanged ("vcvarsall lies").** It calls
  `vsvars32.bat`; when that file is a ~31-byte stub the inner call fails silently. Never
  trust the exit code — verify with `where cl`. Workaround: a custom `vcvars-env.bat`
  setting PATH (`VC\bin`), INCLUDE (`VC\include` + SDK v6.0A include) and LIB (`VC\lib` +
  SDK v6.0A lib).
- Acceptance gate: `cl /c` -> link -> run the exe, and `nmake` must print
  `Version 9.00.30729.01` before any Qt/app build.

## Windows MSI triage (silent installs via the guest agent)
- Install with `msiexec /i X.msi /qn /l*v C:\log.txt`; on 1603/1618 grep the log for
  `Return value 3` to find the failing action, and check `Privileged=***` /
  `MsiRunningElevated=1` to rule out elevation before anything else.
- **WEC7 Platform Builder needs a product key.** The bare
  `PB\WindowsEmbeddedCompact7PlatformBuilder.msi` runs `PidImmediateIsProductValidCA`
  up front and aborts 1603 with `0x8004026c: A product key could not be found on the
  system` when no key is registered. The supported installer is the disc launcher
  `WindowsEmbeddedCompact7.exe` (interactive UI — a human drives it via the guest
  console or supplies a WEC7 product key); the armv4i cross compiler ships with it.
  Launch it detached through guest-exec and poll `tasklist` (a UI process blocks
  guest-exec until it exits).

## Qt for WEC7 comes from source (Toradex recipe)
`qt-toradex-wince7.zip` is a BUILD RECIPE (mkspec + patches + numbered .bat steps), not a
prebuilt Qt. Procedure from a VC2008 prompt: the toradex repo contents AND the
`qt-everywhere-opensource-src-5.1.0` contents both go under `C:\Qt`; create
`C:\Qt\qt-toradex-build-5.1`; run `1.setup-mkspec.bat` -> `2.apply-patches.bat ..\patches`
-> `3.configure-qt.bat` -> `4.copy-missing-sources.bat`; then `nmake module-qbase`,
`nmake module-qtjsbackend`, `nmake module-qtdeclarative` — those three are exactly what a
QML app needs. The 5.1.0 source satisfies the `QtVersionRequirement = 511` check (the
checker only warns on a non-`5.1*` spec). Other required inputs live in `C:\sensus\dl`
(Toradex CE7 SDK MSI, `vs90sp1-kb2483802-x86.exe`, `vs2008-wec7-device.msi`, Strawberry
Perl, WEC7 DVD).

## Toolchain state (win11 build box)
`emulation/build-box/check-toolchain.ps1` is the source of truth (3 pieces, exit 0 only when all present).
Last known: VS2008 OK; WEC7 SDK installed at `C:\sensus\toradexsdk\Toradex_CE700` and
Platform Builder armv4i cross compiler at `C:\WINCE700` (product-key gate cleared);
the full Qt 5.1.0 WEC7 source build is COMPLETED on the build box; after building, run
`nmake install` in the build tree to populate the `-prefix` dir before using the prefix
qmake — a completed build alone does not make the prefix qmake usable. Build loop + confirmed error→fix catalog:
`references/qt-wec7-porting.md`. Downloads + Sensus SDK bundle + Perl are in place
under `C:\sensus`.

## .pro conventions (the part that bites)
- The `.pro` lives in `project/`; sources live in a SIBLING `src/`; `DESTDIR = ../app`.
- **qmake resolves `SOURCES`/`HEADERS` paths relative to the `.pro` file's directory, not
  the CWD.** With the `.pro` in `project/` and sources in `../src/`, entries must be
  `../src/main.cpp` etc. A scaffold listing `src/main.cpp` (missing `../`) makes qmake fail
  to find the sources. **Before trusting a scaffold's paths, diff them against a working SDK
  example** — `examples/transparent_hole_app` is the reference that HAS a `src/` and uses
  `../src/main.cpp`.
- The SDK include is `include($$(SENSUS_SDK)/spa/sensus_spa.pri)` — an env-var path, so
  `SENSUS_SDK` must point at the dir containing `spa\sensus_spa.pri`.

## Build
```
set SENSUS_SDK=<dir containing spa\sensus_spa.pri>   # e.g. C:\sensus\sensus-sdk\sdk
cd project
qmake FileExport.pro
nmake
```
On success the EXE lands in `..\app\` (per `DESTDIR`). `emulation/build-box/build-fileexport.ps1` does exactly
this (sets `SENSUS_SDK`, puts the Qt `bin` on PATH, runs qmake+nmake, reports the result).

For a CE7-ARM stub, set `VCInstallDir` to the VS2008 VC directory before qmake (or run qmake
from the same `cmd /c` environment as `vcvarsall`); qmake's CE SDK handler otherwise reports
an empty SDK. For nmake, start from `C:\sensus\vcvars-env.bat`, then prepend
`C:\WINCE700\sdk\bin\i386\arm;C:\WINCE700\sdk\bin\i386` to `PATH` and append
`C:\sensus\toradexsdk\Toradex_CE700\Include\ARMv4I` / `...\Lib\ARMv4I` to `INCLUDE` / `LIB`;
the generated makefile's `PATH`/`INCLUDE`/`LIB` macros alone do not establish the child
compiler environment.

## Import libs — the stub caveat
`lib/ce7-arm/IVIExtension.lib` in the repo is a **stub** import lib. For a real build,
regenerate the import libs from the IHU's actual DLLs (`IVIExtension.dll`, `QtVictoriaIF.dll`,
`Qt5*.dll`, `coredll.dll`) rather than trusting the stub. For the WinCE bench, stub only the
missing native shell runtime surface and reuse the real Qt5/COREDLL runtime: an import `.lib`
is link-time only, so verify the stub DLL's PE exports before launch and never replace
Qt5*.dll or coredll.dll with empty stubs. The build scripts link whatever is present; they do
not regenerate the stub.

## Run on the WinCE bench
See `references/wince-bench-app-run.md` (install scripts, daily loop, package layout, guest pitfalls).

## Deploy to the IHU
Mechanism (sls13n's recovered deployer, ported in `emulation/build-box/deploy-to-ihu.ps1`):
- telnet to the IHU (port 23), `shell.exe -c gi proc` to list processes, `shell.exe -c kp <slot>`
  to stop the running app, then replace the EXE and MD5-verify source == dest.
- Packages live under the HDD3 Qt tree as `0x000000XX` slots: `\HDD3\Qt\0x000000XX\app\` +
  `\data\` + `ManifestFile.ini`. FileExport's PackageID is `0x00000080`, so its deploy target is
  `\HDD3\Qt\0x00000080\app\FileExport.exe`.
- Caveats: the IHU's inbound telnet/SMB was TCP-silent in captures (1-65535 sweep; `smbclient`
  -> NT_STATUS_IO_TIMEOUT), so `-IhuIp` is TBD and engineering mode may be required. Car WiFi is
  `192.168.55.0/28` (router `192.168.55.1`). The destination drive must already be mounted
  (the recovered deployer assumes `Z:`); pass `-SharePath` to have the script create it.

## Bundle transfer to the guest
The guest is on QEMU user-mode NAT — the host cannot reach it without a hostfwd. Deliver the
build bundle (`FileExport_app/` + `sensus-sdk/`, ~2 MB, `.git` stripped) by either:
- guest-agent file push once `virsh qemu-agent-command` is live, or
- a host HTTP server the guest pulls over `10.0.2.2`.
The guest expects them at `C:\sensus\FileExport_app` + `C:\sensus\sensus-sdk`
(`-SourceRoot C:\sensus`).
