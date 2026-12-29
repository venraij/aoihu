# IHU CPU configuration — what the WinCE guest can see or measure

Graded research note for the CPU-parity work (QEMU-config edition). Companion
to the GPU-precision note `research-powervr-rogue-precision.md` (lives on the
GPU branch — same graded convention, its §5 carries the R-Car H2 ⇒ GPU
identification). Evidence source: the unit's log export (gitignored lab
artifacts; see `research-ihu-log-export.md` for the format decode). The grep
commands below were re-run against that export when this note was written; the
outputs are pasted verbatim. Benchmark context: `emulation/bench.py::vm_arguments`
already pins `-machine vexpress-a15 -cpu cortex-a15 -m 2048` plus
`-global cortex-a15-arm-cpu.midr=0x413fc0f2`.

Grades follow the repo convention: **proven / inferred / open**.

## MIDR — the CPU's identity register: proven (measured)

`IHUInfo.txt` `[Main-CPU]` section:

```
CPU Ver. : 413fc0f2
```

`0x413FC0F2` is the MIDR_EL1 read of a Cortex-A15 r2p4-class core (Arm
implementer 0x41, part 0xC0F). The bench already forces it:
`-global cortex-a15-arm-cpu.midr=0x413fc0f2` (comment: "the IHU's own value").
The same value appears in the unit's own log lines
(`SYS.DLL : CPU Ver.   : 413fc0f2`). CPU *identity* is therefore pinned.

## Main CPU core count: ≥3 — inferred (measured); 3-vs-4 open

The unit's APM (application power management) service prints whole-system CPU
accounting into its log. Re-run:

```
$ grep -rhoE "total CPU: [0-9.]+%" <log export> | sort -t: -k2 -rn | head -3
total CPU: 297.10%
total CPU: 297.10%
total CPU: 216.33%
```

Value frequency (same export):

```
      6 total CPU: 176.56%
      4 total CPU: 216.33%
      2 total CPU: 297.10%
      2 total CPU: 136.00%
```

The full line format (User+Kern = total):

```
[APM] <%> total CPU: 297.10% (User:133.69% Kern:163.41%) PhysicalMem: ... by KDataStruct in 9997msec
```

Argument: **Kern alone reads 163.41%**, and the max sample is 297.10% —
single-core accounting cannot exceed 100%, so the kernel is counting over
multiple cores. **The main CPU has ≥3 cores — inferred (measured, the
reference unit).**

Per-core data is deliberately hidden — the APM prints this line verbatim
(14 occurrences in the export):

```
[APM] <%> not show log per core.
```

So 3-vs-4 stays **open**: the identical 297.10% ceiling across two samples
(max otherwise 216.33%) hints the APM clamps its display, or one core is
excluded from the accounting — a 3-core reading can hide a 4-core SoC.
Decision gate: boot experiments with `-smp 3` vs `-smp 4` (and eventually the
guest's own `GetSystemInfo.dwNumberOfProcessors`).

## Main-CPU / sub-CPU split: proven (names); emulation boundary

The logs name a second processor — the bench emulates the **M-CPU side only**;
the sub-CPU is a boundary, not something to model:

```
    116 M-CPU
     20 NSubCpuComThread_00
    110 sub_cpu_id=0x00000001
     11 subcpu_scif.dll
```

Source paths under `C:\SPAIHU\M-CPU\` confirm the split naming. Do **not**
read "sub-CPU" as "the second core": `sub_cpu_id` plus a separate SCIF
(`subcpu_scif.dll`) point to a separate processor, not a core of the main
SoC's cluster.

## SoC identification tension: R-Car H2 — inferred, weakened

The GPU work assumed an R-Car H2 (⇒ PowerVR G6400). An H2 is 2×Cortex-A15 +
4×Cortex-A7; a ≥3-core APM total means either WinCE also accounts on A7 cores,
the APM accounting is non-obvious, **or the SoC is not an H2**. The H2
identification was already graded *inferred*; this weakens it. The GPU profile
itself is unaffected — it targets PowerVR Rogue-family documented behaviour,
not H2-specific quirks — see `research-powervr-rogue-precision.md` §5 (grades
there are unchanged by this note). Record: SoC identification **inferred,
weakened**.

**Revision↔CPU split resolves it (2026-12-29, owner-stated).** The owner
reports the IHU hardware revisions split by CPU — **3.0 uses a Cortex-A9, 3.1
and 3.2 a Cortex-A15** (owner-stated; the unit's own history, not re-measured
here). That dissolves the apparent H1-vs-H2 contradiction: the `R-Car H1
Adaptation kit` string sits in the **stock IHU 3.0** OS image (`SH.bin`;
`EXE_32141792AB`, decoded first-hand — `docs/updates/vbf-ihu-install.md` §1),
and R-Car H1 / M1 are the **A9-generation** R-Car families, whereas R-Car H2 —
established above as Cortex-A15-based — is the A15 generation. So the H1 string
and the community "R-Car H2 / Cortex-A15" note describe **different IHU
revisions**, not a contradiction. Consequence for the reference unit: its
measured MIDR is Cortex-A15 (`0x413FC0F2`), so under the owner's mapping it is
a **3.1 or 3.2** unit (H2-class), not a 3.0. Record: the reference unit's SoC
moves from *inferred, weakened* to **inferred (H2-class, 3.1/3.2)**; the 3.0
revision's SoC is an A9-era R-Car (H1/M1). A definitive per-revision SoC↔P/N
mapping stays **open**.

## Timer surface: open

The APM measures its own measurement window:

```
[APM] APM and AMI Mesurement CPUTimes=146ms Tick=150ms
[APM] APM and AMI Mesurement CPUTimes=143ms Tick=145ms
[APM] APM and AMI Mesurement CPUTimes=140ms Tick=144ms
```

CPUTimes/Tick are the APM's measurement window and tick, ~140–150 ms — **open**:
this is not the OS tick rate and says nothing yet about the guest-visible
timer frequency (CNTFRQ).

## QEMU knobs — property census (measured, QEMU 11.1.4)

`qemu-system-arm --version`:

```
QEMU emulator version 11.1.4 (qemu-11.1.4-1.fc45)
```

`-cpu cortex-a15,help` (and `,?`) is **rejected** on this build
(`qemu-system-arm: Expected key=value format, found help.`) — this QEMU does
not expose a help/listing pseudo-property for CPU models, so each candidate
was probed by actually setting it (`-cpu cortex-a15,<prop>=0x0 -machine none`):

| Property | Result |
|---|---|
| `midr`  | accepted — bench already uses it |
| `cntfrq` | accepted (counter-timer frequency register is settable) |
| `ctr`   | **not found** — `can't apply global cortex-a15-arm-cpu.ctr=0x0: Property 'cortex-a15-arm-cpu.ctr' not found` |
| `mpidr` | **not found** — same error form |
| `clidr` / `csselr` | **not found** (probed alongside; cache-geometry registers are not exposed either) |

Machine (per plan step 2):

```
$ qemu-system-arm -machine help | grep -i vexpress
vexpress-a15         ARM Versatile Express for Cortex-A15
vexpress-a9          ARM Versatile Express for Cortex-A9
```

`vexpress-a15` is the machine; QEMU hard-codes the machine's timer and GIC
topology, so those are guest-visible facts that configuration cannot change.
Machine-level options (`-M vexpress-a15,help`) show only board/kernel-level
knobs (`secure`, `virtualization`, `smp`, …) — no CPU-register overrides.

## Open items

1. **3 vs 4 cores** — the 297.10% ceiling proves ≥3, not 4; boot experiments
   (`-smp 3` / `-smp 4`) and an in-guest `dwNumberOfProcessors` probe decide.
2. **CTR / MPIDR / CLIDR / CSSELR are not QEMU properties** on this build —
   open items for the ADR's not-modelled list, not code hacks (no QEMU
   patching on this branch).
3. **SoC = R-Car H2?** — weakened by the ≥3-core evidence; see the tension
   section.
4. **CNTFRQ is settable** — the guest-visible timer frequency can be pinned;
   the unit's actual value is still open (needs an on-unit or in-guest read).
5. **cputest.exe in-VM run** — prepared but not run: gated on the build VM
   (see the T5 section below); the `dwNumberOfProcessors` reading decides
   open item 1 in the guest.


## Boot experiments (T3, 2026-12-29 — measured)

Setup: `bench.py` grew a `CPU_CORES = 4` constant and `-smp` is now passed
right after `-cpu cortex-a15` in `vm_arguments` (QEMU 11.1.4). Scratch VM:

```
$ python3 emulation/install-wince-vm.py --dir ~/vms/cpu-test \
      --app /home/nickhypr/repos/prive/aoihu/lab/apps/FileExport_app/build/0x00000080
downloading the CE 7 kernel image
kernel image patched
eMMC image built
graphics: this computer's GPU
HDD image built
app package: .../FileExport_app/build/0x00000080
The WinCE VM is ready in /home/nickhypr/vms/cpu-test

$ python3 emulation/bench.py --dir ~/vms/cpu-test up
starting WinCE; its screen is at vnc://127.0.0.1:5903
ready
```

**-smp 4 booted.** `ready` means the WinCE taskbar reached a still screen
(`bench.py wait_desktop`), and the running QEMU command line carries `-smp 4`
(`ps -eo args | grep [q]emu-system-arm` → `-smp` `4`). No fallback ladder was
needed: neither `-smp 3` nor `-smp 1` had to be tried, so `CPU_CORES = 4`
stays. (The BSP was feared to be MPIDR-topology-sensitive — it is not: the
stock CE 7 NK boots with 4 identical A15 cores.)

## The bench NK has no APM service (measured — comparison impossible)

The plan's in-VM proof ("a bench `Kern:` value exceeding 100%") cannot be
taken with the current bench, and the finding is recorded instead of forcing
the comparison:

```
$ python3 emulation/bench.py --dir ~/vms/cpu-test get '\SD\APM_LOG.LOG' /tmp/cpu-apm.log
\SD\APM_LOG.LOG did not arrive; does it exist in the VM?

$ grep -a -o "APM[A-Za-z_]*" ~/vms/cpu-test/NK-ihu.raw | sort | uniq -c
$ grep -a -o "total CPU" ~/vms/cpu-test/NK-ihu.raw | sort | uniq -c
$ grep -a "total CPU" ~/vms/cpu-test/serial.log   # nothing
$ cat ~/vms/cpu-test/serial.log
OEM
Windows CE Kernel for ARM (Thumb Enabled)
```

Zero `APM*` strings and zero `total CPU` strings in **both** `NK-ihu.raw` and
the pristine `NK-stock.raw`; the guest's filesystem root (browsed with the
FileExport app) carries only the standard CE folders (`Mounted Volume`…9,
`My Documents`, `Network`, …) — no APM artifacts. The unit's APM process
(`[APM] LogFile:APM_LOG.LOG OpenSucceed!`, SER_MSG.LOG line 8657) is part of
the IHU's own OS/app image, which the bench does not run — the bench NK is the
public CE 7 kernel image, patched only for the vexpress boot. **The APM
comparison stays unit-side evidence only**; the in-VM CPU-surface probe is
`cputest.exe` (`dwNumberOfProcessors`), prepared in T5 and gated on the build
VM.

Consequence for the TDD framing: the RED state (Kern ≤100% on a 1-core bench)
is unobservable through the guest, so the `-smp 4` change is validated by boot
success plus the QEMU argument, and multi-core accounting remains proven by
the unit's own APM lines (`total CPU: 297.10% (User:133.69% Kern:163.41%)`,
Kern alone >100%).

## T5 — cputest.exe: prepared, not run (build VM busy)

`emulation/stubs/tests/cputest.cpp` exists (gltest-style: labels + a
`%d of %d checks failed` summary line, log `\Temp\cputest.log`) and
`emulation/build-box/build-bench.bat` compiles/links it next to the gltest
line (same `cl`/`link` flags, no GL libs). The package step was **not** run:
`ps aux | grep [q]emu-system` showed a `sensus-build` qemu process active
throughout the T5 window (the user-run install/build session), and the
convention forbids building into that VM while it is in use — an earlier
attempt also hit `C1083 'QObject'` in `IVIExtensionStub.cpp` while the guest's
Qt tree was mid-reinstall. So the in-VM `dwNumberOfProcessors` reading stays
open: run `python3 emulation/build-box/guest.py package`, boot `~/vms/cpu-test`,
`python3 emulation/bench.py --dir ~/vms/cpu-test run '"\Mounted Volume3\Qt\0x00000080\app\cputest.exe"'`
and record the log here. Expected: `dwNumberOfProcessors: 4` (matching
`CPU_CORES`).
