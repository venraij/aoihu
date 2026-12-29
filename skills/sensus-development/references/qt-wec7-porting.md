# Qt 5.1.0 for WEC7 — build loop + porting fix catalog

Driving the full Qt 5.1.0 cross-build for Windows CE 7 (Toradex CE700, ARMv4i, MSVC 2008)
on the win11 build box. Qt 5.1.0 was never officially built for WEC7, so the build advances
module by module and surfaces a small batch of porting errors per cycle. The loop below is
the workflow; the catalog is the map of fixes already proven — check it before re-deriving.

STATUS: the full build COMPLETED — NMAKE_EXIT=0, 0 errors, 69 DLLs across every configured
module (qtbase, declarative/quick1, qtscript+JSC, qtmultimedia, sensors, serialport, tools,
svg + plugins); Qt5Core.dll PE machine 0x01C2 (ARMv4) verified. The loop below still governs
re-runs and any extension of the module set.

For a rebuild from nothing use `emulation/build-box/qt/build-qt.bat` (run by
`install-build-vm.py`): it applies the recipe plus the repo's source patch and SDK header fixes, and builds
and installs only qtbase, qtjsbackend, qtdeclarative and qtquickcontrols. Use the loop below when that
build breaks or the module set grows. Fold new source fixes into `qt-5.1.0-wec7.patch` and new header
fixes into `fix-ce-sdk.py`; a fix left only in the guest is lost.

`Failed to find Windows CE SDK matching ...` from qmake means `VC\vcpackages\WCE.VCPlatform.config` is
missing, has a byte order mark, or `VCInstallDir` is unset.

## Layout (guest)
- Source `C:\Qt\qt-everywhere-opensource-src-5.1.0`; build tree `C:\Qt\qt-toradex-build-5.1`
- Mkspec `wince70-toradex-armv4i-msvc2008` — exists in BOTH the build tree and the source
  tree; edit BOTH copies
- WEC7 SDK `C:\sensus\toradexsdk\Toradex_CE700` (headers `Include\ARMv4I`, libs
  `Lib\ARMv4I`); Platform Builder toolchain `C:\WINCE700` (cross cl at
  `sdk\bin\i386\arm\cl.EXE`)
- Launcher `C:\sensus\run-nmake.bat`: vcvarsall x86 → PATH += `C:\Python27` → cd build
  tree → `nmake` → `echo NMAKE_EXIT=%ERRORLEVEL%`; logs `C:\sensus\nmake.log` (stdout)
  and `C:\sensus\make.log` (stderr)
- Python 2.7 at `C:\Python27` (+ `C:\Windows\python.cmd`) — required by the V8/js2c steps

## Build loop
1. Copy the current log aside (`nmake.log.prevN`), relaunch detached:
   `Start-Process -FilePath C:\sensus\run-nmake.bat -RedirectStandardOutput C:\sensus\nmake.log -RedirectStandardError C:\sensus\make.log -WindowStyle Hidden`
   — detached so the build survives execute_code kernel death/reaping.
2. Poll `guest-exec-status` in cells under ~140 s; confirm progress via `tasklist`
   (nmake/cl/link liveness) and log growth.
3. `NMAKE_EXIT=0` = done. Any other exit: find the FIRST error — grep nmake.log for
   `error C` / `fatal error`; if nmake.log is clean but the exit code is nonzero, the
   failure lines are in make.log (nmake's U1077 output goes to stderr).
4. Patch the cause, relaunch. "Build advanced to the next module/file" is the proof the
   fix worked — each restart is one step forward, never a regression.
5. When a target DLL appears, verify it: PE machine `0x01C2` (ARM) in the PE header.

Loop pitfalls:
- Generated Makefiles do NOT pick up mkspec edits (qmake reruns only `if not exist
  Makefile`): for link-flag fixes patch the mkspec qmake.conf (future runs) AND the
  generated `Makefile.Release`/`Makefile.Debug` (the current build).
- After any SDK header edit, delete stale `.pch` files — PCHs bake in old headers.
- The guest clock runs skewed vs the host (~1 h behind measured) — never correlate
  timestamps across host/guest.
- A log read can transiently return EMPTY while the build is live (file buffering/lock):
  one empty ReadAllLines right after `type` showed thousands of lines proves nothing.
  Re-read with `Get-Content -Tail` and confirm via `tasklist` (nmake/cl liveness) before
  concluding; NMAKE_EXIT absent + log growing = still running. And `Start-Process
  -RedirectStandardOutput` TRUNCATES the log on every relaunch — a suddenly empty log means
  a new run just started, not a finished one.
- A module whose `.prl` shows `staticlib` in QMAKE_PRL_CONFIG builds STATIC (qtactiveqt
  does on WEC7) — no DLLs expected; don't chase a missing Qt5AxContainer.dll.

## Locating a symbol's provider library
- Binary `findstr /m <symbol> <lib>` over `Lib\ARMv4I\*.lib` works — but ALWAYS run a
  control symbol first (e.g. `SysAllocString` in oleaut32.lib): through `cmd /c`,
  `findstr /c:"a b"` loses its quotes, and a broken command then looks identical to a
  genuinely missing symbol. Use single-word patterns or PowerShell Select-String.
- Confirmed providers: OLE `IID_*` GUIDs → `uuid.lib`; `std::_Lockit` ctor/dtor →
  `xlock.lib` (`yvals.h` declares them non-inline when `_MT` is defined); the `wave*`
  audio API → `coredll.lib` (the WEC7 SDK has NO `winmm.lib`).

## Confirmed porting fixes (symptom → cause → fix)

- **C3861 `cosf/sinf/fabsf/…`** — SDK `math.h` declares doubles only → add float
  wrappers delegating to the double versions; drop floorf/ceilf/fabsf/sqrtf/fmodf if
  they collide (C2169).
- **STL iteration deduction failures** — SDK `utility` lacks a generic `_Iter_cat`
  overload → add it.
- **C1083 `<iostream>` (qtdeclarative tools)** — SDK ships no iostream → stub
  `Include\ARMv4I\iostream`.
- **U1077 `'python'` / js2c C1083** — V8 build steps need Python 2 → Python 2.7 with
  absolute `C:/Python27/python.exe` in `v8.pri` AND the generated Makefile; pre-generate
  the js2c outputs when the script step itself fails.
- **C2065 in `qaxwidget.cpp` (`filter_ref`)** — Qt 5 source still references
  `Q_WS_WINCE`, which Qt 5 never defines (only `Q_OS_WINCE`, qsystemdetection.h) →
  switch the guard to `Q_OS_WINCE`. General rule: any `Q_WS_*` reference in Qt 5 source
  is a latent bug on every platform.
- **C2065 `ICreateDevEnum` (qtmultimedia)** — WEC7 headers omit the DirectShow enum
  interface → declare the interface + `IID_ICreateDevEnum` (from `devenum.idl`, uuid
  29840822-5B84-11D0-BD3B-00A0C911CE86) in a `_WIN32_WCE` block.
- **LNK1181 `winmm.lib`** — SDK has no winmm.lib → drop `-lwinmm`/`winmm.lib` from the
  Makefiles and `audio.pri`; coredll.lib exports all 39 wave* symbols.
- **C3861 `GetDIBits`** — SDK `wingdi.h` gates it under `#ifdef UNDER_NT` (never defined
  on WEC7) → `_WIN32_WCE` branch using `CreateDIBSection`+`BitBlt` (coredll exports).
  Compile-correct; runtime behavior on target unverified.
- **LNK2019 `IID_IPropertyBag`/`IID_IOleObject`/…** — `uuid.lib` not on the link line →
  add `uuid.lib` to mkspec `QMAKE_LIBS` + the generated Makefiles.
- **LNK2019 `std::_Lockit`** — under `_MT`, `yvals.h` declares ctor/dtor non-inline and
  `xlock.lib` is not linked → add `xlock.lib` to mkspec `QMAKE_LIBS` + generated Makefiles.
- **LNK2019 `LoadTypeLibEx`** — declared in `oleauto.h` but implemented nowhere in the
  SDK → replace the call with `LoadTypeLib` (REGKIND_NONE is equivalent).
- **C2678 `QDebug`** — Qt 5.1 headers are not self-sufficient → add the explicit
  `#include <qdebug.h>`.
- **`Project ERROR` (accessibility)** — hard feature gate → `error()`→`message()` in
  `qtquickcontrols.pro`.
- **CLucene C2143/C4430 in SDK `types.h`** — `types.h` is not self-contained (uses
  CHAR/HANDLE/LPCRECT/DWORD from windef.h/winnt.h) → include `<windows.h>` before
  `<types.h>` (StdHeader.h, under the CE guard).
- **CLucene C1083 `hash_map`** — WEC7 STL has no `<hash_map>` → define
  `LUCENE_DISABLE_HASHING` (CLConfig.h); VoidMap/VoidList fall back to `std::map`.
- **CLucene C3861 `min`/`max`** — CompilerMsvc.h defines the macros only in the VC6
  (`_MSC_VER < 1300`) branch; ≥1300 relies on Windows macros that NOMINMAX suppresses →
  function templates `min`/`max` at the top of StdHeader.h — NOT macros: a macro breaks
  `std::min` in Qt headers and `numeric_limits<T>::min()`.
- **JSC Platform.h C1189 "Not supported ARM architecture"** — MSVC-ARM defines no
  `__ARM_ARCH_*` macros (GCC/RVCT only), so `WTF_ARM_ARCH_VERSION` falls to 0 → add the
  mkspec's `_ARMV7_`/`armv7` defines to the v7 branch. CPU(ARM) itself is detected via
  `__arm__` (the mkspec defines it).
- **NMAKE_EXIT=9009 `'vsvars32.bat' is not recognized`** — guest-exec `env: []` yields
  an empty environment → `%VS90COMNTOOLS%` empty → the 31-byte vcvars32.bat shim fails →
  omit `env` so the child inherits the machine environment (see SKILL.md guest-agent
  rules).
- **C2039 `'min'/'max' : is not a member of 'std'` (JSC `wtf/Vector.h` `using std::min`)** —
  the reduced WEC7 STL provides NO `std::min`/`std::max` anywhere (utility/xutility/algorithm
  carry zero `min` declarations) → add same-type function templates to the SDK `utility`
  inside its `_UTILITY_` guard; every `using std::min` consumer then resolves. Distinct from
  the CLucene StdHeader.h min/max fix above (that one is CLucene's own header losing the
  Windows macros under NOMINMAX; this is the SDK STL missing std::min/std::max entirely).

### Reduced-STL gaps: C2039 "'X' : is not a member of 'std'"

The Toradex WEC7 SDK ships a REDUCED STL/CRT: a standard name is often missing from
namespace std even though its GLOBAL declaration exists. Diagnose in this order:

1. Locate where the symbol IS declared — `stdlib.h` (math + CRT), `cmnintrin.h` (math
   intrinsics), `crtdefs.h` (size_t), `stddef.h` (ptrdiff_t). A missing std:: name is
   nearly always a missing EXPOSURE, not a missing function.
2. Expose it with USING-DECLARATIONS in the matching SDK C++ wrapper header — never a
   typedef and never a re-implementation:
   - `std::ptrdiff_t`/`std::size_t` → `using ::ptrdiff_t;` / `using ::size_t;` inside
     `_STD_BEGIN` in `xstddef`. A `typedef ::size_t size_t;` creates a SECOND entity, so
     bare `size_t` under `using namespace std` dies C2872 ambiguous-symbol against the
     compiler-predefined global; a using-declaration makes std::X the same entity.
   - `std::floor`/`ceil`/`fabs`/`sqrt`/… → the CRT declares them globally in `stdlib.h`
     (`_INTRIMP double __cdecl floor`; also `cmnintrin.h`) but the reduced `<cmath>` only
     includes `<math.h>` and never exposes them → add `using ::floor;` … for the full
     double set inside namespace std in `cmath`.
   - `std::min`/`std::max` → templates in `utility` (genuinely absent — see above).
3. Why using-declarations are mandatory, not style: the linker needs std::X to BE ::X so
   corelibc.lib resolves it; a distinct std:: definition mangles to a symbol the CRT never
   exports.

## Patching conventions
- Prefer the smallest source patch guarded by `_WIN32_WCE`/`UNDER_CE`; reserve SDK header
  edits for headers genuinely incomplete for every consumer (math.h, utility, iostream, xstddef, cmath).
- Keep a running list of patched files — the set grows across cycles and a stale patch
  masquerades as a new error.
- Label behavior-changing fixes as compile-correct but runtime-unverified (GetDIBits→
  BitBlt path, LUCENE_DISABLE_HASHING) until exercised on target.
