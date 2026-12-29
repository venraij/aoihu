# PowerVR Rogue precision and caps — what the seed table rests on

The Rogue GPU profile (`emulation/stubs/glremote/pvr_caps.c`, adr/0005) serves
precision values to `glGetShaderPrecisionFormat` and quantizes `mediump`/`lowp`
shader math to the chip's half-precision grid. This note is the table's source
of truth; every claim is graded, and the table's rows cite back here.

## 1. The spec minimums — proven

GLSL ES 1.00 (rev 17, §4.5.1 "Range and Precision", §4.5.2 "Precision
Qualifiers") and the OpenGL ES 2.0.25 spec fix what an implementation may claim
at minimum:

| qualifier | float range | minimum precision |
|---|---|---|
| `highp`   | (−2^62, 2^62) | relative 2^-16 (1 part in 65536) |
| `mediump` | (−2^14, 2^14) | relative 2^-10 (1 part in 1024) |
| `lowp`    | (−2, 2)       | absolute 2^-8 (fixed-point-friendly) |

Stage minima are weaker still in places: vertex float must reach the `highp`
row, fragment float only (−16384, +16384) at 1 part in 1024, and **`highp` is
optional in fragment shaders** under ES 2.0. Implementations "may use greater
range and precision than requested, but not less", and an operation must run at
at least the highest precision of its operands. `glGetShaderPrecisionFormat`
(ES 2.0.25 §6.1.8) reports `range[0]`/`range[1]` as ⌊log2⌋ of the smallest and
largest magnitudes and `precision` as mantissa bits; the spec's own example
gives **IEEE single ⇒ {127, 127, 23}**. Sources: GLSL ES 1.0.17
(<https://www.khronos.org/files/opengles_shading_language.pdf>) and the
OpenGL ES 2.0.25 full spec
(<https://raw.githubusercontent.com/KhronosGroup/OpenGL-Registry/main/specs/es/2.0/es_full_spec_2.0.pdf>).

## 2. What Rogue implements — lowp is fp16, proven

- **On PowerVR Rogue, `lowp` and `mediump` share one fp16 representation.**
  IMG's live doc: "On PowerVR Rogue & Volcanic devices lowp is represented as a
  16 bit floating point value, meaning lowp and mediump have identical
  representations as far as the hardware is concerned"
  (<https://docs.imgtec.com/performance-guides/graphics-recommendations/html/topics/demystifying-precision.html>).
  Published community-measured rows agree: IMG Rogue G6430 (iPad Air) and
  GX6450 (iPhone 6 Plus) GLES2 drivers report
  `GL_LOW_FLOAT`/`GL_MEDIUM_FLOAT` = **{15, 15, 10}**, `GL_HIGH_FLOAT` =
  **{127, 127, 23}** for vertex and fragment
  (<https://stackoverflow.com/questions/4414041/what-is-the-precision-of-highp-floats-in-glsl-es-2-0-for-iphone-ipod-touch-ipad>).
- **The 8-bit-fixed `lowp` idea is SGX-era, not Rogue**: the older IMG SGX543
  (iPhone 5) reported `GL_LOW_FLOAT` as {0, 0, 8} — fixed point. The spec's
  absolute-2^-8 `lowp` minimum is what SGX met with fixed point; Rogue went
  fp16 instead. A G6400 profile must NOT model lowp as 8-bit fixed.
- `glGetShaderPrecisionFormat` values of the IHU's own DDK: **open** —
  gpuinfo.org does not record shader-precision fields (checked report pages,
  2026-12-29), and the unit's logs carry none. Mali/Adreno/Mesa comparison
  rows: open this pass; ANGLE's GL backend forwards the underlying driver's
  values (<https://github.com/google/angle/blob/main/src/libANGLE/renderer/gl/renderergl_utils.cpp>).

## 3. The seed table — inferred, IMG-documented

`pvr_caps.c` serves, for fragment and vertex alike: `lowp` {15, 15, 10},
`mediump` {15, 15, 10}, `highp` {127, 127, 23}. Grades: lowp/mediump inferred
on IMG's own statement plus the published Rogue rows (the unit's own DDK values
would upgrade them to proven); highp inferred (fp32 datapath, published rows,
the spec's IEEE-single example). The quantizer already treats lowp as fp16 —
`pvr_f16` — so only the reported row changed with this regrade.

## 4. USC datapath and rounding behaviour

The public "PowerVR Instruction Set Reference"
(<https://docs.imgtec.com/reference-manuals/powervr-instruction-set-reference/html/topics/general-architecture-information.html>)
scopes itself to Series6XT; G6400 is non-XT, so per-fact grading applies:

- USC pipelines are scalar with **optional F16 ALU phases**; F16SOP instructions
  compute 16-bit-float sums of products with a selectable result format
  (packed F16 or converted to F32); `.F16`/`.F32` result-format modifiers and
  `.E0`–`.E3` element selectors exist for sub-32-bit types — proven within the
  doc's scope. IMG's performance docs state mediump executes as FP16 with a
  dedicated FP16 SOP pipeline "available on most PowerVR Rogue graphics cores".
- **`.SAT`/`.CLAMP` are opt-in modifiers** — saturation is not the default —
  so the seed's fp16 overflow behaviour (→ ±Inf, no clamp) is consistent with
  the documented ISA. Still **open**: whether the DDK's default F16 arithmetic
  actually produces Inf or flushes, and the subnormal/FTZ behaviour. The seed
  keeps subnormals on the 2^-24 grid.
- **`gl_FragColor` storage precision (tile-buffer width): open.** Not emulated;
  the profile quantizes shader-side storage only.

## 5. The SoC identity — regraded to proven

- Renesas's own R-Car H2 product page lists **"PowerVR Series 6 G6400 (3D)"**
  and markets it as the first automotive use of the G6400
  (<https://www.renesas.com/en/products/r-car-h2>); Wikipedia's PowerVR table
  rows the same pairing (R8A7790x, 4 clusters, 600 MHz)
  (<https://en.wikipedia.org/wiki/PowerVR>). The R-Car H2 ⇒ G6400 pairing is
  therefore **proven**; that the IHU's SoC is an R-Car H2 remains
  community-sourced.
- **OpenIHU's system notes say "SGX on the R-Car H2"** — that label contradicts
  the log-proven RGX names (`ddi_rgx.dll`, `DRV_RGX.LOG`) and the
  Renesas/Wikipedia G6400 identification. The wording sits in `system-notes.md`
  in the OpenIHU SDK source tree (<https://github.com/x119/OpenIHU>). Treat the
  "SGX" claim as a community-doc error, not evidence.

## 6. GL strings

IMG GLES drivers format their version string as
"OpenGL ES <maj.min> build <branch>@<rev>" — proven on a public Rogue GE8320
report: "OpenGL ES 3.2 build 1.13@5776728"
(<https://opengles.gpuinfo.org/displayreport.php?id=8442>). The bench's
synthetic "OpenGL ES 2.0 build 1.3" matches the format; the IHU's own string is
**open** (in unit logs only, not yet extracted).

## 7. What this changes in the bench

Plain profiles (`host`, `softgl`) report the host stack's own precision values;
the rogue profile reports the table above and quantizes lowp/mediump at the
storage points the rewriter understands (`pvr_quant.c`). What no profile
models: blending and interpolation internals, texture-filter rounding, driver
bugs, speed.
