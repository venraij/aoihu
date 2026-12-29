#include "pvr_caps.h"
/* Rogue rows: IMG's own "Demystifying Precision" doc states that on PowerVR
   Rogue lowp and mediump share the same fp16 representation, and published
   G6430/GX6450 driver rows agree — {15,15,10} for both. highp is fp32
   {127,127,23} (the spec's own IEEE-single example). Index: 0 = GL_LOW_FLOAT,
   1 = GL_MEDIUM_FLOAT, 2 = GL_HIGH_FLOAT; columns {rangeMin, rangeMax, bits}.
   Grade: inferred (IMG doc + community rows; the unit's own DDK values are
   open). Source of truth: research-powervr-rogue-precision.md. */
static const int frag[3][3] = { { 15, 15, 10 }, { 15, 15, 10 }, { 127, 127, 23 } };
static const int vert[3][3] = { { 15, 15, 10 }, { 15, 15, 10 }, { 127, 127, 23 } };

int pvrPrecision(GLenum shader, GLenum precision, int range[2], int *bits)
{
    if (shader != GL_FRAGMENT_SHADER && shader != GL_VERTEX_SHADER) return 0;
    if (precision < GL_LOW_FLOAT || precision > GL_HIGH_FLOAT) return 0;
    const int *p = (shader == GL_FRAGMENT_SHADER ? frag : vert)[precision - GL_LOW_FLOAT];
    range[0] = p[0]; range[1] = p[1]; *bits = p[2];
    return 1;
}
