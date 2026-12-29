# PowerVR Rogue precision and caps — what the seed table rests on

The Rogue GPU profile (`emulation/stubs/glremote/pvr_caps.c`, adr/0005) serves
precision values to `glGetShaderPrecisionFormat` and quantizes `mediump`/`lowp`
shader math to the chip's half-precision grid. This note is the table's source
of truth; every claim is graded, and the table's rows cite back here.

## 1. The spec minimums — proven

GLSL ES 1.00 (rev 17, §4.5.1 "Range and Precision", §4.5.2 "Precision
Qualifiers") and the OpenGL ES 2.0.25 spec (§6.1.8, `glGetShaderPrecisionFormat`)
fix what an implementation may claim at minimum:

| qualifier | range | relative precision |
|---|---|---|
| `highp`   | ±2^62 | 2^-24 (24-bit) |
| `mediump` | ±2^14 | 2^-10 (11-bit) |
| `lowp`    | ±2    | 2^-8 (8-bit fixed) |

`glGetShaderPrecisionFormat` reports `range[0]`/`range[1]` as base-2 logs of the
smallest and largest magnitudes and `precision` as mantissa bits — so a
full fp32 `highp` implementation reports 23 bits (the bench's own
`gl_checks.h` pins that). Sources: GLSL ES 1.0.17
(<https://www.khronos.org/files/opengles_shading_language.pdf>) and the OpenGL
ES 2.0.25 full spec
(<https://raw.githubusercontent.com/KhronosGroup/OpenGL-Registry/main/specs/es/2.0/es_full_spec_2.0.pdf>).

## 2. What the chip actually implements — open

- **gpuinfo.org does not record shader-precision fields.** The report pages of
  <https://opengles.gpuinfo.org/> (the source of the bench's Series-6 limits
  agreement) carry caps and extensions but no `glGetShaderPrecisionFormat`
  rows, so the *reported* precision values of a real PowerVR GLES2 driver are
  not publicly tabulated (checked 2026-12-29).
- **Whether PowerVR implements `lowp` as fp16 or as 8-bit fixed is open.**
  Mobile GLES2 drivers differ here (some report `lowp` as fp16, {15,15},10);
  the spec minimum is 8-bit fixed {2,2},8. The seed table takes the spec
  minimum for `lowp` — the conservative choice that makes the profile *stricter*
  than the chip if the chip is fp16, and correct if it is not.
- **fp16 overflow and subnormal behaviour on the USC: open.** The seed code
  (both the C reference and the injected GLSL) treats overflow as → Inf and
  keeps subnormals on the 2^-24 grid. IMG's public "PowerVR Instruction Set
  Reference" (<https://docs.imgtec.com/>) covers the Rogue ISA but, within its
  own stated scope, does not settle these rounding edge cases.
- **`gl_FragColor` storage precision (tile-buffer width): open.** Not emulated;
  the profile quantizes shader-side storage only.

## 3. The seed table — inferred, by design

`pvr_caps.c` seeds fragment and vertex rows identically: `lowp` {2,2},8
(spec minimum), `mediump` {15,15},10 (the fp16 grid), `highp` {127,127},23
(a full fp32 implementation's mantissa). Grades: `mediump`/`highp` inferred
(fp16/fp32 are the Rogue datapath's natural widths); `lowp` is the spec-minimum
placeholder pending item 2. Values are data: a regrade is a table edit plus a
`tools/tests/test_pvr_caps.py` update, nothing else.

## 4. The model identity — regraded

- The GPU family is **Rogue, proven by the log names** (`ddi_rgx.dll`,
  `DRV_RGX.LOG` — RGX is the Rogue driver family; see `emulation/wince/README.md`).
- The **G6400 model from the R-Car H2 SoC claim is consistent with public
  tables**: Wikipedia's PowerVR article lists Renesas R-Car H2 (R8A7790x) with
  a PowerVR G6400 (4 clusters, 600 MHz)
  (<https://en.wikipedia.org/wiki/PowerVR>, checked 2026-12-29). The SoC
  attribution itself remains community-sourced.
- **OpenIHU's system notes say "SGX on the R-Car H2"** — that label contradicts
  both the log-proven RGX names and the Renesas/Wikipedia G6400 identification.
  The wording sits in `system-notes.md` in the OpenIHU SDK source tree
  (<https://github.com/x119/OpenIHU>). Treat the "SGX" claim as a community-doc
  error, not evidence.

## 5. What this changes in the bench

Plain profiles (`host`, `softgl`) report the host stack's own precision values;
the rogue profile reports the table above and quantizes at the storage points
the rewriter understands (`pvr_quant.c`). What no profile models: blending and
interpolation internals, texture-filter rounding, driver bugs, speed.
