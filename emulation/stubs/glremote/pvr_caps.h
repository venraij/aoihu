#ifndef PVR_CAPS_H
#define PVR_CAPS_H
#include <GLES2/gl2.h>
/* PowerVR Rogue G6400 profile. Sources: emulation/wince/README.md "GPU" section
   (gpuinfo.org Series-6 agreement) and the research note on Rogue precision.
   A pvrPrecision() hit writes range[0..1] and *bits and returns 1; misses fall
   through to the host driver. */
int pvrPrecision(GLenum shader, GLenum precision, int range[2], int *bits);
#endif
