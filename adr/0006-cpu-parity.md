# Emulate the IHU CPU at QEMU-configuration level

The bench runs real Windows CE apps in QEMU (`-machine vexpress-a15 -cpu
cortex-a15`), but what the guest can see or measure about its CPU must match
the reference unit. The unit's log export reports MIDR `0x413FC0F2`
(`IHUInfo.txt` `[Main-CPU] CPU Ver. : 413fc0f2` — proven, measured), its APM
whole-system accounting proves ≥3 cores (inferred, measured — `Kern:163.41%`
alone exceeds 100%; 3-vs-4 stays open), and the logs name a separate sub-CPU
(`subcpu_scif.dll`, `sub_cpu_id=0x00000001`, source paths under
`C:\SPAIHU\M-CPU\`) that the bench does not run. `bench.py` now pins
`-global cortex-a15-arm-cpu.midr=0x413fc0f2` and boots `-smp 4`
(`CPU_CORES = 4`; QEMU 11.1.4 accepted it first try). The QEMU property census
for the rest: `cntfrq` is settable; `ctr`, `mpidr`, `clidr`, `csselr` are not
exposed as properties on this build — and the machine hard-codes its timer
and GIC topology.

Decision: **QEMU-config parity** — every guest-visible CPU fact QEMU exposes
as a property is set from the unit's measured value; everything else is
documented as not modelled, not hacked (no QEMU patching on this branch). The
research note (`research-ihu-cpu-configuration.md`) is the source of truth;
values are data, so regrading is an edit.

Fidelity ladder (recorded, not all built): rung 1 — QEMU-config parity (this
decision): MIDR done, core count `-smp 4` done, CNTFRQ settable but its unit
value open; rung 2 — instruction semantics, already inherent in TCG (no work);
rung 3 — cycle accuracy via gem5, unbuilt and not precluded.

## What we adopt

- `-smp` matches the core-count evidence (`CPU_CORES = 4` in `bench.py`, the
  comment cites the research note); a boot failure would walk the documented
  fallback ladder 4 → 3 → documented 1, never silently.
- MIDR is forced to the unit's measured value: CPU *identity* is pinned.
- The guest-side CPU surface is probed by `cputest.exe`
  (`GetSystemInfo.dwNumberOfProcessors`/`dwProcessorType`,
  `QueryPerformanceFrequency`, `GetVersionEx`), built by the build box beside
  `gltest.exe` and logged to `\Temp\cputest.log`.
- The sub-CPU is a boundary, not a modelling target: the bench emulates the
  M-CPU side only. "Sub-CPU" is not "the second core" — the evidence says a
  separate processor (`sub_cpu_id`, its own SCIF).
- What QEMU cannot set stays documented: CTR, MPIDR, CLIDR/CSSELR are not
  properties on QEMU 11.1.4, and `vexpress-a15` hard-codes the machine's
  timer and GIC topology.

## Considered options

- gem5 for cycle accuracy: rejected for now — outside the agreed fidelity
  ceiling (QEMU-config parity); recorded as rung 3, reachable later.
- Patching QEMU to expose CTR/MPIDR: rejected — a patched emulator is not the
  stock tool the bench validates against, and the divergences must stay
  visible.
- Modelling the sub-CPU: rejected — out of scope by decision; the bench
  emulates the M-CPU side only.
- Keeping core count at 1 until the count is proven: rejected — the APM
  evidence is multi-core accounting, and `-smp 4` boots the bench unchanged.

## Not modelled (known gaps)

- Cycle/instruction timing: TCG is not cycle-accurate; no icount determinism
  (out of scope by decision).
- Cache geometry: CTR, CLIDR, CSSELR — not QEMU properties on this build, so
  the guest reads the Cortex-A15 model's defaults, not the unit's.
- MPIDR topology: not settable; QEMU presents 4 identical A15 cores where the
  (weakened) H2 identification would be 2×A15 + 4×A7.
- Frequency scaling / DVFS: not modelled; the guest sees a fixed clock.
- The sub-CPU: a separate processor, out of scope by decision.
- The unit's actual CNTFRQ value: the register is settable in QEMU, the
  unit's value is still open (needs an on-unit or in-guest read).

## Open items

- **3 vs 4 cores**: the 297.10% APM ceiling proves ≥3; `-smp 4` boots; the
  in-guest `dwNumberOfProcessors` reading (cputest.exe) decides — gated on
  the build VM.
- **CNTFRQ**: settable; the unit's value is open.
- **SoC = R-Car H2?**: weakened by the ≥3-core evidence; the GPU profile is
  unaffected (it targets Rogue-family documented behaviour).

## Consequences

Apps on the bench see the unit's CPU identity and a 4-core CPU topology, and
the gaps (cache geometry, MPIDR topology, timing) are named rather than
hidden. The plain `-cpu cortex-a15` bench remains available by reverting the
two configuration lines. Everything under `emulation/` mirrors to the public
repository unchanged.
