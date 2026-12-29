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
