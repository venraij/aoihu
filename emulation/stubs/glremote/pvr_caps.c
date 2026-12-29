#include "pvr_caps.h"
/* SEED values = the GLSL ES 1.00 spec minimums, pending the research note's
   Rogue-specific regrade (adr/0005). Index: 0 = GL_LOW_FLOAT, 1 = GL_MEDIUM_FLOAT,
   2 = GL_HIGH_FLOAT; columns {rangeMin, rangeMax, precision bits}. */
static const int frag[3][3] = { { 2, 2, 8 }, { 15, 15, 10 }, { 127, 127, 23 } };
static const int vert[3][3] = { { 2, 2, 8 }, { 15, 15, 10 }, { 127, 127, 23 } };

int pvrPrecision(GLenum shader, GLenum precision, int range[2], int *bits)
{
    if (shader != GL_FRAGMENT_SHADER && shader != GL_VERTEX_SHADER) return 0;
    if (precision < GL_LOW_FLOAT || precision > GL_HIGH_FLOAT) return 0;
    const int *p = (shader == GL_FRAGMENT_SHADER ? frag : vert)[precision - GL_LOW_FLOAT];
    range[0] = p[0]; range[1] = p[1]; *bits = p[2];
    return 1;
}
