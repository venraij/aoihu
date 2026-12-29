# Emulate the IHU GPU at behaviour level in the bench's glhost

The bench runs real Windows CE apps in QEMU, but its GL path is not the IHU's:
`libEGL.dll`/`libGLESv2.dll` (the glremote client) ship OpenGL ES 2.0 calls over
shared VM memory to `glhost` on the Linux host, which runs them on Mesa. The
IHU's GPU is a PowerVR Rogue (the `ddi_rgx.dll`/`DRV_RGX.LOG` log names; the
G6400 model is assumed from the community-sourced R-Car H2 SoC claim), and the
bench already mimics its visible surface: strings, two EGL configs, the
gpuinfo-agreed limits, an ES-3 refusal. Two things are knowingly wrong
(emulation/wince/README.md, "GPU"): `mediump`/`lowp` run at higher precision
than the chip's, and rendering semantics are Mesa's, so precision bugs and
driver-visible behaviour can hide from an app that works on the bench.

Decision: a behaviour-level PowerVR profile inside the existing glhost binary,
selected with `--rogue` and exposed as `bench.py --gpu rogue`. It keeps the
guest side and the glremote protocol untouched, and adds, on the host:

- a precision/caps table (pvr_caps.c) served to glGetShaderPrecisionFormat,
  seeded from the repo's research note on Rogue precision;
- an exact fp16 round-to-nearest-even reference (pvr_f16) plus a GLSL ES 1.00
  twin, injected into shaders, and a conservative source rewriter that
  quantizes mediump/lowp float math at assignment and varying-write sites;
- deterministic rendering: llvmpipe, single-threaded, in rogue mode.

Fidelity ladder (recorded, not all built): rung 1 — behaviour-level parity
(this decision); rung 2 — a USC-like instruction-set interpreter for shaders;
rung 3 — emulating the RGX kernel interface so recovered driver binaries run.

## What we adopt

- Opt-in profile: the default glhost path is unchanged; rogue is explicit.
- Precision and caps live in one C table; the research note is its source of
  truth, and values are data, so regrading is an edit.
- Quantization is exact where it acts: the C reference is tested bit-exactly
  against Python's IEEE-half conversion; the GLSL twin is validated by golden
  renders against the same expectations.
- A construct the rewriter does not understand passes through unquantized and
  is logged — visibility over silent wrongness.
- What is NOT emulated stays documented: blending and interpolation
  internals, texture-filter rounding, driver bugs, speed.

## Considered options

- Emulate the RGX hardware interface and run the unit's driver binaries
  unmodified: rejected for now — the driver binaries are not in hand (gaining
  file access from the unit is an open workstream) and the kernel interface is
  undocumented. Recorded as rung 3; the user-space seam keeps it reachable.
- Own GLSL interpreter with a USC-like instruction set: rejected for v1 — a
  compiler project before the first testable improvement. Recorded as rung 2.
- Keep forwarding to host Mesa and patch only the caps: rejected — leaves the
  documented precision divergence, and host-driver behaviour keeps leaking in.
- A standalone emulator binary beside glhost: rejected — the command stream is
  already decoded in glhost; a second binary doubles the plumbing.

## Open items

- The Rogue precision truth (lowp/mediump widths, fp16 overflow and
  subnormals, gl_FragColor storage) is graded in the research note; the table
  regrades as evidence lands (lowp is fp16 per IMG; the unit's DDK rows and
  the fp16 overflow/FTZ defaults are still open).
- The rewriter leaves `++`/`--` on floats, for-loop conditions, chained or
  parenthesized inner assignments, and uniform/varying reads unquantized —
  valid output, slightly higher precision than the chip; the pass-through is
  visible in the source, and `pvr_quant.c`'s header documents the list.
- In-VM validation of the rewriter needs a gltest.exe rebuild on the build VM.
- Rungs 2 and 3 stay unbuilt; this decision does not preclude them.

## Consequences

Apps on the bench behave like on the IHU for the GL surface they can observe,
and the known gaps are named rather than hidden. softgl and the plain host-GPU
profile remain available unchanged. Everything under emulation/ mirrors to the
public repository unchanged.
