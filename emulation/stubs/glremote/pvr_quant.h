#ifndef PVR_QUANT_H
#define PVR_QUANT_H
/* Pure C, GL-free: pvr_quant.c compiles standalone for the unit tests.
   pvr_f16 rounds to nearest-even at IEEE half precision — the Rogue mediump
   grid — as the reference the GLSL twin must match.
   The quantize_* rewriters instrument a GLSL ES 1.00 shader so mediump/lowp
   float math quantizes at assignment and varying-write sites; they return a
   malloc'd string, or NULL when they decline the shader (the caller then
   passes the original through and logs). */
float pvr_f16(float v);
/* The GLSL twin of pvr_f16 (plus vector helpers), injected into shaders. */
const char *pvrPreamble(void);
char *pvr_quantize_fragment(const char *src);
char *pvr_quantize_vertex(const char *src);
#endif
