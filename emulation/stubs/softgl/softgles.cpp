// Software OpenGL ES 2.0 stand-in for the WinCE bench (libGLESv2.dll).
//
// The IHU has a PowerVR GPU; the QEMU bench has none. Qt 5.1 Quick only ever
// submits a small, fixed set of shaders, so instead of a GLSL compiler this
// recognises those shaders by source and runs an equivalent C++ rasteriser.
// Unrecognised shaders are logged to \Temp\benchgl.log and drawn best-effort.
// Bench only: never deploy to a car. Builds as C++03 (VS2008) and on the host.
#include "../gl_names.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>

typedef unsigned int u32;
typedef unsigned char u8;
typedef unsigned short u16;
typedef u32 GLenum; typedef u32 GLuint; typedef int GLint; typedef int GLsizei;
typedef float GLfloat; typedef u8 GLboolean; typedef u32 GLbitfield; typedef long GLintptr;
#define GL extern "C"

enum { MAX_TEX = 2048, MAX_BUF = 4096, MAX_OBJ = 256, MAX_ATTR = 16, MAX_UNI = 32, NAME = 48,
       MAX_TEX_SIZE = 2048 };

struct Tex { bool used; u32 *px; int w, h, minf, magf, ws, wt; };
struct Buf { bool used; u8 *d; int n; };
struct Rb { bool used; int w, h; float *z; u8 *st; };
struct Fbo { bool used; int tex, depth, stencil; };
struct Shader { bool used; GLenum type; char *src; };
enum Kind { K_CONST, K_UCOLOR, K_VCOLOR, K_TEX, K_MASK, K_GSHIFT, K_GOUTLINE, K_DF, K_DFSHIFT, K_DFOUTLINE };
struct Prog {
    bool used; int vs, fs;
    int nbind; char bindName[MAX_ATTR][NAME]; int bindLoc[MAX_ATTR];
    int nattr; char attr[MAX_ATTR][NAME]; int attrLoc[MAX_ATTR];
    int nuni; char uni[MAX_UNI][NAME]; float u[MAX_UNI][16];
    Kind kind; float constant[4];
    int aPos, aTex, aCol, aOff, aTexOff;
    int uMat, uColor, uStyle, uScale, uShift, uOpacity, uPixel, uSampler, uMin, uMax, uOut0, uOut1;
    bool lcd;
};
struct Attr { bool on; int size; GLenum type; bool norm; int stride; const u8 *ptr; int buf; float gen[4]; };
struct Target { u32 *px; float *z; u8 *st; int w, h; };
struct Vert { float x, y, z, u, v, c[4]; };

static Tex tex[MAX_TEX]; static Buf buf[MAX_BUF]; static Rb rb[MAX_OBJ]; static Fbo fbo[MAX_OBJ];
static Shader sh[MAX_OBJ]; static Prog prog[MAX_OBJ]; static Attr at[MAX_ATTR];
static Target screen;
static int boundTex[8], unit, arrayBuf, elemBuf, curFbo, curRb, curProg, unpackAlign = 4, packAlign = 4;
static int vp[4], sc[4];
static bool eBlend, eDepth, eScissor, eStencil, depthMask = true;
static u32 colorMask = 0xffffffff;
static GLenum bs = 1, bd = 0, bsa = 1, bda = 0, depthFunc = GL_LESS;
static float blendColor[4], clearColor[4], clearDepth = 1, lineWidth = 1, dNear = 0, dFar = 1;
static GLenum sFunc = GL_ALWAYS, sFail = GL_KEEP, sZFail = GL_KEEP, sPass = GL_KEEP;
static int sRef, clearSt; static u32 sMask = 0xff, sWrite = 0xff;

static void logLine(const char *a, const char *b)
{
#ifdef UNDER_CE
    FILE *f = fopen("\\Temp\\benchgl.log", "a");
#else
    FILE *f = stderr;
#endif
    if (!f) return;
    fprintf(f, "%s%s\r\n", a, b ? b : "");
#ifdef UNDER_CE
    fclose(f);
#endif
}

template <class T> static int alloc(T *a, int n)
{
    for (int i = 1; i < n; ++i)
        if (!a[i].used) { memset(&a[i], 0, sizeof(T)); a[i].used = true; return i; }
    logLine("out of GL objects", 0);
    return 0;
}
static bool ok(GLuint i, int n) { return i > 0 && i < (GLuint)n; }

// ---- pixel arithmetic: 0xAARRGGBB, premultiplied ----------------------------
static inline int clamp255(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }
static inline int f255(float f) { return clamp255((int)(f * 255.f + .5f)); }
static u32 pack(const float *c) { return (u32)f255(c[3]) << 24 | f255(c[0]) << 16 | f255(c[1]) << 8 | f255(c[2]); }
static inline u32 scale(u32 c, int a) // a: 0..255
{
    a += a >> 7;
    return (((c & 0xff00ff) * a >> 8) & 0xff00ff) | (((c >> 8 & 0xff00ff) * a) & 0xff00ff00);
}
static inline u32 lerp(u32 a, u32 b, int f) // f: 0..256
{
    int g = 256 - f;
    return ((((a & 0xff00ff) * g + (b & 0xff00ff) * f) >> 8) & 0xff00ff)
         | (((a >> 8 & 0xff00ff) * g + (b >> 8 & 0xff00ff) * f) & 0xff00ff00);
}
static inline u32 addSat(u32 a, u32 b)
{
    u32 rb2 = (a & 0xff00ff) + (b & 0xff00ff), ag = (a >> 8 & 0xff00ff) + (b >> 8 & 0xff00ff);
    rb2 |= 0x1000100 - (rb2 >> 8 & 0x10001); ag |= 0x1000100 - (ag >> 8 & 0x10001);
    return (rb2 & 0xff00ff) | (ag & 0xff00ff) << 8;
}
static int factor(GLenum f, int s, int d, int sa, int da, int c, int ca)
{
    switch (f) {
    case 0: return 0;
    case 1: return 255;
    case GL_SRC_COLOR: return s; case GL_ONE_MINUS_SRC_COLOR: return 255 - s;
    case GL_SRC_ALPHA: return sa; case GL_ONE_MINUS_SRC_ALPHA: return 255 - sa;
    case GL_DST_ALPHA: return da; case GL_ONE_MINUS_DST_ALPHA: return 255 - da;
    case GL_DST_COLOR: return d; case GL_ONE_MINUS_DST_COLOR: return 255 - d;
    case GL_SRC_ALPHA_SATURATE: return sa < 255 - da ? sa : 255 - da;
    case GL_CONSTANT_COLOR: return c; case GL_ONE_MINUS_CONSTANT_COLOR: return 255 - c;
    case GL_CONSTANT_ALPHA: return ca; case GL_ONE_MINUS_CONSTANT_ALPHA: return 255 - ca;
    }
    return 255;
}
static u32 blendAny(u32 s, u32 d)
{
    u32 k = pack(blendColor), out = 0;
    int sa = s >> 24, da = d >> 24, ka = k >> 24;
    for (int i = 0; i < 32; i += 8) {
        int sv = s >> i & 255, dv = d >> i & 255, kv = k >> i & 255;
        int fs = factor(i == 24 ? bsa : bs, sv, dv, sa, da, kv, ka);
        int fd = factor(i == 24 ? bda : bd, sv, dv, sa, da, kv, ka);
        out |= (u32)clamp255((sv * fs + dv * fd + 127) / 255) << i;
    }
    return out;
}

// ---- render target ----------------------------------------------------------
static bool target(Target &t)
{
    if (!curFbo) { t = screen; return t.px != 0; }
    Fbo &f = fbo[curFbo]; Tex &x = tex[f.tex];
    t.px = x.px; t.w = x.w; t.h = x.h; t.z = 0; t.st = 0;
    if (f.depth && rb[f.depth].w >= t.w && rb[f.depth].h >= t.h && rb[f.depth].w == t.w) t.z = rb[f.depth].z;
    if (f.stencil && rb[f.stencil].h >= t.h && rb[f.stencil].w == t.w) t.st = rb[f.stencil].st;
    return t.px != 0;
}
static void clipRect(const Target &t, bool useVp, int *r)
{
    r[0] = r[1] = 0; r[2] = t.w; r[3] = t.h;
    for (int k = 0; k < 2; ++k) {
        if (k == 0 ? !useVp : !eScissor) continue;
        const int *b = k == 0 ? vp : sc;
        if (b[0] > r[0]) r[0] = b[0];
        if (b[1] > r[1]) r[1] = b[1];
        if (b[0] + b[2] < r[2]) r[2] = b[0] + b[2];
        if (b[1] + b[3] < r[3]) r[3] = b[1] + b[3];
    }
}
// Called by libEGL: pixels are bottom-up 32-bit rows (GL row 0 first).
GL void benchglSetTarget(void *px, int w, int h)
{
    if (screen.w != w || screen.h != h || !screen.z) {
        free(screen.z); free(screen.st); screen.z = 0; screen.st = 0;
        if (w > 0 && h > 0) {
            screen.z = (float *)malloc(w * h * sizeof(float)); screen.st = (u8 *)calloc(w * h, 1);
            if (screen.z) for (int i = 0; i < w * h; ++i) screen.z[i] = 1.f;
        }
    }
    screen.px = (u32 *)px; screen.w = w; screen.h = h;
    if (!vp[2] && !vp[3]) { vp[2] = w; vp[3] = h; sc[2] = w; sc[3] = h; }
}

static bool cmp(GLenum f, float a, float b)
{
    switch (f) {
    case GL_NEVER: return false; case GL_LESS: return a < b; case GL_EQUAL: return a == b;
    case GL_LEQUAL: return a <= b; case GL_GREATER: return a > b; case GL_NOTEQUAL: return a != b;
    case GL_GEQUAL: return a >= b;
    }
    return true;
}
static u8 stOp(GLenum op, u8 v)
{
    u8 n = v;
    switch (op) {
    case 0: n = 0; break; case GL_REPLACE: n = (u8)sRef; break;
    case GL_INCR: n = v < 255 ? v + 1 : v; break; case GL_DECR: n = v ? v - 1 : v; break;
    case GL_INVERT: n = ~v; break; case GL_INCR_WRAP: n = v + 1; break; case GL_DECR_WRAP: n = v - 1; break;
    }
    return (u8)((n & sWrite) | (v & ~sWrite));
}

// ---- texturing --------------------------------------------------------------
static inline int wrap(int x, int n, int mode)
{
    if ((u32)x < (u32)n) return x;
    if (mode == GL_CLAMP_TO_EDGE) return x < 0 ? 0 : n - 1;
    x %= n; return x < 0 ? x + n : x;
}
static inline u32 texel(const Tex &t, int x, int y) { return t.px[wrap(y, t.h, t.wt) * t.w + wrap(x, t.w, t.ws)]; }
static u32 sample(const Tex &t, int u, int v, bool linear) // 16.16 texel coordinates
{
    if (!linear) return texel(t, u >> 16, v >> 16);
    u -= 32768; v -= 32768;
    int x = u >> 16, y = v >> 16, fx = u >> 8 & 255, fy = v >> 8 & 255;
    u32 a = texel(t, x, y);
    if (fx) a = lerp(a, texel(t, x + 1, y), fx);
    if (!fy) return a;
    u32 b = texel(t, x, y + 1);
    if (fx) b = lerp(b, texel(t, x + 1, y + 1), fx);
    return lerp(a, b, fy);
}

// ---- rasteriser -------------------------------------------------------------
struct Draw {
    Target t; int clip[4]; Kind kind; const Tex *tx; bool linear, vary; u32 color, style;
    int su, sv; u8 t1[256], t2[256];
};
static float smooth(float a, float b, float x)
{
    if (b <= a) return x < a ? 0.f : 1.f;
    x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x;
    return x * x * (3 - 2 * x);
}
enum { MAX_SPAN = 4096 };
static u32 span[MAX_SPAN]; static u8 pass[MAX_SPAN];

static void shade(const Draw &d, int n, float u, float v, float du, float dv, const float *c, const float *dc)
{
    int i;
    if (d.kind <= K_UCOLOR) { for (i = 0; i < n; ++i) span[i] = d.color; return; }
    if (d.kind == K_VCOLOR) {
        int f[4], df[4];
        for (i = 0; i < 4; ++i) { f[i] = (int)(c[i] * 255 * 65536) + 32768; df[i] = (int)(dc[i] * 255 * 65536); }
        if (!df[0] && !df[1] && !df[2] && !df[3]) { u32 p = pack(c); for (i = 0; i < n; ++i) span[i] = p; return; }
        for (i = 0; i < n; ++i) {
            span[i] = (u32)clamp255(f[3] >> 16) << 24 | clamp255(f[0] >> 16) << 16 | clamp255(f[1] >> 16) << 8 | clamp255(f[2] >> 16);
            f[0] += df[0]; f[1] += df[1]; f[2] += df[2]; f[3] += df[3];
        }
        return;
    }
    const Tex &t = *d.tx;
    if (!t.px) { memset(span, 0, n * 4); return; }
    int U = (int)floor(u * t.w * 65536.f + .5f), V = (int)floor(v * t.h * 65536.f + .5f);
    int dU = (int)floor(du * t.w * 65536.f + .5f), dV = (int)floor(dv * t.h * 65536.f + .5f);
    bool lin = d.linear;
    // 1:1 mapping onto texel centres: bilinear equals nearest, only much slower.
    if (lin && dV == 0 && abs(dU - 65536) < 8 && abs((U & 65535) - 32768) < 512 && abs((V & 65535) - 32768) < 512) lin = false;
    int o = (int)(c[0] * 255 * 65536) + 32768, dO = (int)(dc[0] * 255 * 65536);
    for (i = 0; i < n; ++i, U += dU, V += dV, o += dO) {
        u32 s = sample(t, U, V, lin); int a = s >> 24, b;
        switch (d.kind) {
        case K_TEX: { int k = d.vary ? clamp255(o >> 16) : 255; span[i] = k == 255 ? s : scale(s, k); break; }
        case K_MASK: span[i] = (scale(s, d.color >> 24) & 0xffffff) | (s & 0xff000000); break;
        case K_DF: span[i] = scale(d.color, d.t1[a]); break;
        case K_DFOUTLINE: span[i] = scale(lerp(d.style, d.color, d.t1[a] + (d.t1[a] >> 7)), d.t2[a]); break;
        case K_DFSHIFT:
            b = d.t1[sample(t, U - d.su, V - d.sv, d.linear) >> 24]; a = d.t1[a];
            span[i] = lerp(scale(d.style, b), d.color, a + (a >> 7)); break;
        case K_GSHIFT:
            b = clamp255((int)(sample(t, U - d.su, V - d.sv, d.linear) >> 24) - a);
            span[i] = addSat(scale(d.style, b), scale(d.color, a)); break;
        default: // K_GOUTLINE
            b = clamp255((int)((sample(t, U, V + 65536, d.linear) >> 24) + (sample(t, U, V - 65536, d.linear) >> 24)
                             + (sample(t, U + 65536, V, d.linear) >> 24) + (sample(t, U - 65536, V, d.linear) >> 24)));
            b = clamp255(b - a);
            span[i] = addSat(scale(d.style, b), scale(d.color, a)); break;
        }
    }
}

static void emitSpan(const Draw &d, int x, int y, int n, float z, float dz, float u, float v, float du, float dv, const float *c, const float *dc)
{
    int i, idx = y * d.t.w + x; bool masked = false, any = true;
    if ((eStencil && d.t.st) || (eDepth && d.t.z)) {
        masked = true; any = false;
        for (i = 0; i < n; ++i, z += dz) {
            u8 *s = eStencil && d.t.st ? d.t.st + idx + i : 0;
            pass[i] = 0;
            if (s && !cmp(sFunc, (float)(sRef & sMask), (float)(*s & sMask))) { *s = stOp(sFail, *s); continue; }
            if (eDepth && d.t.z) {
                if (!cmp(depthFunc, z, d.t.z[idx + i])) { if (s) *s = stOp(sZFail, *s); continue; }
                if (depthMask) d.t.z[idx + i] = z;
            }
            if (s) *s = stOp(sPass, *s);
            pass[i] = 1; any = true;
        }
    }
    if (!any || !colorMask) return;
    shade(d, n, u, v, du, dv, c, dc);
    u32 *p = d.t.px + idx;
    bool over = bs == 1 && bsa == 1 && bd == GL_ONE_MINUS_SRC_ALPHA && bda == GL_ONE_MINUS_SRC_ALPHA;
    for (i = 0; i < n; ++i) {
        if (masked && !pass[i]) continue;
        u32 s = span[i];
        if (eBlend) {
            if (!over) s = blendAny(s, p[i]);
            else if (s >> 24 != 255) s = s ? addSat(s, scale(p[i], 255 - (s >> 24))) : p[i];
        }
        p[i] = colorMask == 0xffffffff ? s : (s & colorMask) | (p[i] & ~colorMask);
    }
}

static void triangle(const Draw &d, const Vert &A, const Vert &B, const Vert &C)
{
    float ex1 = B.x - A.x, ey1 = B.y - A.y, ex2 = C.x - A.x, ey2 = C.y - A.y, area = ex1 * ey2 - ex2 * ey1;
    if (!(fabs(area) > 1e-6f)) return;
    float inv = 1.f / area, gx[7], gy[7], f0[7]; int i;
    const float *a = &A.z, *b = &B.z, *c = &C.z; // z,u,v,c[4] are contiguous
    for (i = 0; i < 7; ++i) {
        float p = b[i] - a[i], q = c[i] - a[i];
        f0[i] = a[i]; gx[i] = (p * ey2 - q * ey1) * inv; gy[i] = (q * ex1 - p * ex2) * inv;
    }
    const Vert *s[3] = { &A, &B, &C }, *t;
    if (s[0]->y > s[1]->y) { t = s[0]; s[0] = s[1]; s[1] = t; }
    if (s[1]->y > s[2]->y) { t = s[1]; s[1] = s[2]; s[2] = t; }
    if (s[0]->y > s[1]->y) { t = s[0]; s[0] = s[1]; s[1] = t; }
    float ylo = s[0]->y, yhi = s[2]->y;
    if (ylo < d.clip[1]) ylo = (float)d.clip[1];
    if (yhi > d.clip[3]) yhi = (float)d.clip[3];
    int y0 = (int)ceil(ylo - .5f), y1 = (int)ceil(yhi - .5f);
    for (int y = y0; y < y1; ++y) {
        float yc = y + .5f;
        float xa = s[0]->x + (s[2]->x - s[0]->x) * (yc - s[0]->y) / (s[2]->y - s[0]->y), xb;
        const Vert *p = yc < s[1]->y ? s[0] : s[1], *q = yc < s[1]->y ? s[1] : s[2];
        xb = q->y > p->y ? p->x + (q->x - p->x) * (yc - p->y) / (q->y - p->y) : p->x;
        if (xa > xb) { float w = xa; xa = xb; xb = w; }
        if (xa < d.clip[0]) xa = (float)d.clip[0];
        if (xb > d.clip[2]) xb = (float)d.clip[2];
        int x0 = (int)ceil(xa - .5f), n = (int)ceil(xb - .5f) - x0;
        if (n <= 0) continue;
        if (n > MAX_SPAN) n = MAX_SPAN;
        float f[7], dx = x0 + .5f - A.x, dy = yc - A.y;
        for (i = 0; i < 7; ++i) f[i] = f0[i] + gx[i] * dx + gy[i] * dy;
        emitSpan(d, x0, y, n, f[0], gx[0], f[1], f[2], gx[1], gx[2], f + 3, gx + 3);
    }
}

// ---- vertex stage -----------------------------------------------------------
static void fetch(int loc, int idx, float *o)
{
    o[0] = o[1] = o[2] = 0; o[3] = 1;
    if (loc < 0) return;
    const Attr &a = at[loc];
    if (!a.on) { memcpy(o, a.gen, 16); return; }
    int es = a.type == GL_FLOAT || a.type == GL_FIXED ? 4 : a.type == GL_BYTE || a.type == GL_UNSIGNED_BYTE ? 1 : 2;
    const u8 *p = a.buf ? buf[a.buf].d + (size_t)a.ptr : a.ptr;
    if (!p) return;
    p += (a.stride ? a.stride : es * a.size) * idx;
    for (int i = 0; i < a.size; ++i, p += es) {
        switch (a.type) {
        case GL_FLOAT: memcpy(&o[i], p, 4); break;
        case GL_UNSIGNED_BYTE: o[i] = a.norm ? *p / 255.f : (float)*p; break;
        case GL_BYTE: o[i] = a.norm ? (signed char)*p / 127.f : (float)(signed char)*p; break;
        case GL_SHORT: { short v; memcpy(&v, p, 2); o[i] = a.norm ? v / 32767.f : (float)v; break; }
        case GL_UNSIGNED_SHORT: { u16 v; memcpy(&v, p, 2); o[i] = a.norm ? v / 65535.f : (float)v; break; }
        }
    }
}
// Qt's edge antialiasing: move the vertex by at most half a pixel along one axis.
static float edge(const float *col, float off, const float *pos, const float *px, float *gp)
{
    float dl[4]; int i;
    for (i = 0; i < 4; ++i) dl[i] = col[i] * off;
    float dx = dl[0] * pos[3] - pos[0] * dl[3], dy = dl[1] * pos[3] - pos[1] * dl[3];
    float nx = dx / px[0], ny = dy / px[1], len = (float)sqrt(nx * nx + ny * ny);
    if (len <= 0) return 0;
    nx = .5f * px[0] * nx / len; ny = .5f * px[1] * ny / len;
    dx -= nx * dl[3] * pos[3]; dy -= ny * dl[3] * pos[3];
    float num = (dx * nx + dy * ny) * pos[3] * pos[3], den = dx * dx + dy * dy, k;
    if (num < 0) k = 1; else k = den > 0 && num / den < 1 ? num / den : 1;
    for (i = 0; i < 4; ++i) gp[i] += k * dl[i];
    return k;
}
static bool vertex(const Prog &p, int idx, Vert &o)
{
    float a[4], pos[4], gp[4], t[4], c[4]; int i;
    fetch(p.aPos, idx, a);
    if (p.uMat >= 0) {
        const float *m = p.u[p.uMat];
        for (i = 0; i < 4; ++i) pos[i] = m[i] * a[0] + m[4 + i] * a[1] + m[8 + i] * a[2] + m[12 + i] * a[3];
    } else memcpy(pos, a, 16);
    memcpy(gp, pos, 16);
    fetch(p.aTex, idx, t);
    float op = p.uOpacity >= 0 ? p.u[p.uOpacity][0] : 1.f;
    if (p.aOff >= 0) {
        float off[4], to[4], k; const float *m = p.u[p.uMat], *px = p.u[p.uPixel];
        fetch(p.aOff, idx, off); fetch(p.aTexOff, idx, to);
        if (off[0] != 0) { k = edge(m, off[0], pos, px, gp); t[0] += k * to[0]; }
        if (off[1] != 0) { k = edge(m + 4, off[1], pos, px, gp); t[1] += k * to[1]; }
        if (p.kind == K_TEX && (off[0] != 0 || off[1] != 0) && to[0] == 0 && to[1] == 0) op = 0;
    }
    if (p.uScale >= 0) { t[0] *= p.u[p.uScale][0]; t[1] *= p.u[p.uScale][1]; }
    if (p.kind == K_VCOLOR) { fetch(p.aCol, idx, c); for (i = 0; i < 4; ++i) c[i] *= op; }
    else c[0] = c[1] = c[2] = c[3] = op;
    if (gp[3] <= 0) return false;
    float w = 1.f / gp[3];
    o.x = vp[0] + (gp[0] * w + 1) * .5f * vp[2]; o.y = vp[1] + (gp[1] * w + 1) * .5f * vp[3];
    o.z = dNear + (gp[2] * w + 1) * .5f * (dFar - dNear);
    o.u = t[0]; o.v = t[1]; memcpy(o.c, c, 16);
    return true;
}
static void line(const Draw &d, const Vert &a, const Vert &b)
{
    float dx = b.x - a.x, dy = b.y - a.y, l = (float)sqrt(dx * dx + dy * dy), h = (lineWidth < 1 ? 1 : lineWidth) * .5f;
    if (l <= 0) return;
    dx *= h / l; dy *= h / l;
    Vert q[4] = { a, a, b, b };
    q[0].x -= dy; q[0].y += dx; q[1].x += dy; q[1].y -= dx; q[2].x -= dy; q[2].y += dx; q[3].x += dy; q[3].y -= dx;
    triangle(d, q[0], q[1], q[2]); triangle(d, q[2], q[1], q[3]);
}
static void draw(GLenum mode, int first, int count, GLenum type, const u8 *ind)
{
    if (!curProg || count <= 0) return;
    const Prog &p = prog[curProg]; Draw d; int i;
    if (!target(d.t)) return;
    clipRect(d.t, true, d.clip); d.kind = p.kind;
    d.color = p.kind == K_CONST ? pack(p.constant) : p.uColor >= 0 ? pack(p.u[p.uColor]) : 0;
    if ((p.kind == K_CONST || p.kind == K_UCOLOR) && p.uOpacity >= 0) d.color = scale(d.color, f255(p.u[p.uOpacity][0]));
    if (p.lcd) d.color = (d.color >> 24) * 0x01010101u;
    d.style = p.uStyle >= 0 ? pack(p.u[p.uStyle]) : 0;
    d.tx = &tex[boundTex[p.uSampler >= 0 ? (int)p.u[p.uSampler][0] & 7 : 0]];
    d.linear = d.tx->magf != GL_NEAREST; d.vary = p.uOpacity >= 0 || p.aOff >= 0;
    d.su = d.sv = 0;
    if (p.uShift >= 0) { d.su = (int)(p.u[p.uShift][0] * 65536); d.sv = (int)(p.u[p.uShift][1] * 65536); }
    if (p.kind == K_DF || p.kind == K_DFSHIFT || p.kind == K_DFOUTLINE)
        for (i = 0; i < 256; ++i) {
            d.t1[i] = (u8)f255(smooth(p.u[p.uMin][0], p.u[p.uMax][0], i / 255.f));
            d.t2[i] = p.uOut0 >= 0 ? (u8)f255(smooth(p.u[p.uOut0][0], p.u[p.uOut1][0], i / 255.f)) : 255;
        }
    Vert a, b, c, s; bool va = false, vb = false, vc, vs0 = false;
    for (i = 0; i < count; ++i) {
        int k = first + i;
        if (ind) k = type == GL_UNSIGNED_BYTE ? ind[i] : type == GL_UNSIGNED_SHORT ? ((const u16 *)ind)[i] : (int)((const u32 *)ind)[i];
        vc = vertex(p, k, c);
        if (i == 0) { s = c; vs0 = vc; }
        switch (mode) {
        case 0: if (vc) { Vert e = c; c.x -= .5f; e.x += .5f; line(d, c, e); } break;
        case 1: if ((i & 1) && vb && vc) line(d, b, c); break;
        case 2: case 3:
            if (i && vb && vc) line(d, b, c);
            if (mode == 2 && i == count - 1 && vc && vs0) line(d, c, s);
            break;
        case 4: if (i % 3 == 2 && va && vb && vc) triangle(d, a, b, c); break;
        case 5: if (i >= 2 && va && vb && vc) triangle(d, a, b, c); break;
        case 6: if (i >= 2 && vs0 && vb && vc) triangle(d, s, b, c); break;
        }
        a = b; va = vb; b = c; vb = vc;
    }
}

// ---- shader recognition -----------------------------------------------------
static bool ident(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_'; }
static const char *token(const char *s, char *out)
{
    for (;;) {
        while (*s && !ident(*s) && *s != '/' && *s != '#') ++s;
        if (*s == '#' || (*s == '/' && s[1] == '/')) { while (*s && *s != '\n') ++s; continue; }
        if (*s == '/' && s[1] == '*') { s = strstr(s, "*/"); if (!s) return 0; s += 2; continue; }
        if (*s == '/') { ++s; continue; }
        break;
    }
    if (!*s) return 0;
    int n = 0;
    while (ident(*s)) { if (n < NAME - 1) out[n++] = *s; ++s; }
    out[n] = 0;
    return s;
}
static int find(const char (*names)[NAME], int n, const char *w)
{
    for (int i = 0; i < n; ++i) if (!strcmp(names[i], w)) return i;
    return -1;
}
static void declare(Prog &p, const char *src, bool vs)
{
    char t[NAME], ty[NAME];
    for (const char *s = src; s && (s = token(s, t)) != 0;) {
        bool attr = vs && !strcmp(t, "attribute"), uni = !strcmp(t, "uniform");
        if (!attr && !uni) continue;
        do s = token(s, ty); while (s && (!strcmp(ty, "highp") || !strcmp(ty, "mediump") || !strcmp(ty, "lowp")));
        if (!s || !(s = token(s, t))) return;
        if (uni) {
            if (find(p.uni, p.nuni, t) >= 0 || p.nuni == MAX_UNI) continue;
            if (!strcmp(ty, "mat4") && p.uMat < 0) p.uMat = p.nuni;
            if (!strcmp(ty, "sampler2D") && p.uSampler < 0) p.uSampler = p.nuni;
            strcpy(p.uni[p.nuni++], t);
        } else if (p.nattr < MAX_ATTR) strcpy(p.attr[p.nattr++], t);
    }
}
static int uni(const Prog &p, const char *n) { return find(p.uni, p.nuni, n); }
static void link(Prog &p)
{
    const char *vs = p.vs && sh[p.vs].src ? sh[p.vs].src : "", *fs = p.fs && sh[p.fs].src ? sh[p.fs].src : "";
    int i; bool taken[MAX_ATTR];
    memset(taken, 0, sizeof taken);
    p.nattr = p.nuni = 0; p.uMat = p.uSampler = p.aPos = p.aTex = p.aCol = p.aOff = p.aTexOff = -1; p.lcd = false;
    memset(p.u, 0, sizeof p.u);
    declare(p, vs, true); declare(p, fs, false);
    for (i = 0; i < p.nattr; ++i) {
        int b = find(p.bindName, p.nbind, p.attr[i]);
        p.attrLoc[i] = b >= 0 ? p.bindLoc[b] : -1;
        if (b >= 0) taken[p.attrLoc[i]] = true;
    }
    for (i = 0; i < p.nattr; ++i) {
        for (int k = 0; p.attrLoc[i] < 0 && k < MAX_ATTR; ++k) if (!taken[k]) { taken[k] = true; p.attrLoc[i] = k; }
        const char *n = p.attr[i]; int l = p.attrLoc[i];
        if (!strcmp(n, "vertexOffset")) p.aOff = l;
        else if (!strcmp(n, "texCoordOffset")) p.aTexOff = l;
        else if (strstr(n, "Color")) p.aCol = l;
        else if (!strcmp(n, "tCoord") || strstr(n, "TexCoord") || strstr(n, "textureCoord")) p.aTex = l;
        else if (p.aPos < 0) p.aPos = l;
    }
    p.uColor = uni(p, "color"); p.uStyle = uni(p, "styleColor"); p.uScale = uni(p, "textureScale"); p.uShift = uni(p, "shift");
    p.uPixel = uni(p, "pixelSize"); p.uMin = uni(p, "alphaMin"); p.uMax = uni(p, "alphaMax");
    p.uOut0 = uni(p, "outlineAlphaMax0"); p.uOut1 = uni(p, "outlineAlphaMax1");
    p.uOpacity = uni(p, "opacity"); if (p.uOpacity < 0) p.uOpacity = uni(p, "qt_Opacity");
    bool known = true;
    if (strstr(fs, "texture2D")) {
        if (strstr(fs, "smoothstep") && p.uMin >= 0 && p.uMax >= 0) {
            p.lcd = strstr(fs, "texture2DProj") != 0;
            p.kind = p.uOut0 >= 0 && p.uOut1 >= 0 ? K_DFOUTLINE : strstr(fs, "shiftedSampleCoord") ? K_DFSHIFT : K_DF;
        } else if (strstr(fs, "glyph.rgb")) p.kind = K_MASK;
        else if (strstr(fs, "sCoordUp")) p.kind = K_GOUTLINE;
        else if (strstr(fs, "shiftedSampleCoord")) p.kind = K_GSHIFT;
        else {
            p.kind = K_TEX;
            const char *a = strstr(fs, "texture2D"); known = !strstr(a + 1, "texture2D");
        }
    } else if (p.aCol >= 0) p.kind = K_VCOLOR;
    else if (p.uColor >= 0) p.kind = K_UCOLOR;
    else {
        p.kind = K_CONST; p.constant[0] = p.constant[1] = p.constant[2] = 0; p.constant[3] = 1;
        const char *v = strstr(fs, "vec4(");
        if (v) { v += 5; for (i = 0; i < 4 && v; ++i) { p.constant[i] = (float)atof(v); v = strchr(v, ','); if (v) ++v; } }
        known = v != 0 || i == 4;
    }
    if (!known) logLine("unrecognised shader, drawing best-effort:\r\n", fs);
}

// ---- API: objects -----------------------------------------------------------
#define GEN(name, arr, max) GL void name(GLsizei n, GLuint *o) { while (n-- > 0) *o++ = alloc(arr, max); }
GEN(glGenTextures, tex, MAX_TEX) GEN(glGenBuffers, buf, MAX_BUF) GEN(glGenFramebuffers, fbo, MAX_OBJ) GEN(glGenRenderbuffers, rb, MAX_OBJ)
GL void glDeleteTextures(GLsizei n, const GLuint *o)
{
    for (; n-- > 0; ++o) if (ok(*o, MAX_TEX)) {
        free(tex[*o].px); memset(&tex[*o], 0, sizeof(Tex));
        for (int i = 0; i < 8; ++i) if (boundTex[i] == (int)*o) boundTex[i] = 0;
    }
}
GL void glDeleteBuffers(GLsizei n, const GLuint *o)
{
    for (; n-- > 0; ++o) if (ok(*o, MAX_BUF)) {
        free(buf[*o].d); memset(&buf[*o], 0, sizeof(Buf));
        if (arrayBuf == (int)*o) arrayBuf = 0;
        if (elemBuf == (int)*o) elemBuf = 0;
    }
}
GL void glDeleteFramebuffers(GLsizei n, const GLuint *o)
{ for (; n-- > 0; ++o) if (ok(*o, MAX_OBJ)) { fbo[*o].used = false; if (curFbo == (int)*o) curFbo = 0; } }
GL void glDeleteRenderbuffers(GLsizei n, const GLuint *o)
{ for (; n-- > 0; ++o) if (ok(*o, MAX_OBJ)) { free(rb[*o].z); free(rb[*o].st); memset(&rb[*o], 0, sizeof(Rb)); } }
GL void glActiveTexture(GLenum t) { unit = (t - GL_TEXTURE0) & 7; }
GL void glBindTexture(GLenum, GLuint t)
{
    if (t >= MAX_TEX) return;
    if (t && !tex[t].used) { memset(&tex[t], 0, sizeof(Tex)); tex[t].used = true; }
    if (t && !tex[t].magf) { tex[t].minf = GL_NEAREST_MIPMAP_LINEAR; tex[t].magf = GL_LINEAR; tex[t].ws = tex[t].wt = GL_REPEAT; }
    boundTex[unit] = t;
}
GL void glBindBuffer(GLenum t, GLuint b) { if (b < MAX_BUF) { if (b) buf[b].used = true; (t == GL_ARRAY_BUFFER ? arrayBuf : elemBuf) = b; } }
GL void glBindFramebuffer(GLenum, GLuint f) { if (f < MAX_OBJ) curFbo = f; }
GL void glBindRenderbuffer(GLenum, GLuint r) { if (r < MAX_OBJ) curRb = r; }
GL void glBufferData(GLenum t, GLintptr n, const void *p, GLenum)
{
    Buf &b = buf[t == GL_ARRAY_BUFFER ? arrayBuf : elemBuf];
    free(b.d); b.d = (u8 *)malloc(n ? n : 1); b.n = b.d ? (int)n : 0;
    if (p && b.d) memcpy(b.d, p, n);
}
GL void glBufferSubData(GLenum t, GLintptr o, GLintptr n, const void *p)
{ Buf &b = buf[t == GL_ARRAY_BUFFER ? arrayBuf : elemBuf]; if (o >= 0 && o + n <= b.n) memcpy(b.d + o, p, n); }
GL void glRenderbufferStorage(GLenum, GLenum, GLsizei w, GLsizei h)
{
    Rb &r = rb[curRb]; free(r.z); free(r.st); r.w = w; r.h = h;
    r.z = (float *)calloc(w * h, sizeof(float)); r.st = (u8 *)calloc(w * h, 1);
}
GL void glFramebufferTexture2D(GLenum, GLenum, GLenum, GLuint t, GLint) { if (curFbo && t < MAX_TEX) fbo[curFbo].tex = t; }
GL void glFramebufferRenderbuffer(GLenum, GLenum a, GLenum, GLuint r)
{ if (curFbo && r < MAX_OBJ) (a == GL_STENCIL_ATTACHMENT ? fbo[curFbo].stencil : fbo[curFbo].depth) = r; }
GL GLenum glCheckFramebufferStatus(GLenum) { return !curFbo || tex[fbo[curFbo].tex].px ?
    GL_FRAMEBUFFER_COMPLETE : GL_FRAMEBUFFER_INCOMPLETE_ATTACHMENT; }
#define IS(name, arr, max) GL GLboolean name(GLuint o) { return ok(o, max) && arr[o].used; }
IS(glIsBuffer, buf, MAX_BUF) IS(glIsFramebuffer, fbo, MAX_OBJ) IS(glIsProgram, prog, MAX_OBJ)
IS(glIsRenderbuffer, rb, MAX_OBJ) IS(glIsShader, sh, MAX_OBJ) IS(glIsTexture, tex, MAX_TEX)

// ---- API: textures ----------------------------------------------------------
static int bytesPer(GLenum f, GLenum t)
{ return t != GL_UNSIGNED_BYTE ? 2 : f == GL_ALPHA || f == GL_LUMINANCE ? 1 : f == GL_LUMINANCE_ALPHA ? 2 : f == GL_RGB ? 3 : 4; }
static u32 decode(const u8 *p, GLenum f, GLenum t)
{
    if (t != GL_UNSIGNED_BYTE) {
        u32 v = p[0] | p[1] << 8, r, g, b, a = 255;
        if (t == GL_UNSIGNED_SHORT_5_6_5) { r = v >> 11; g = v >> 5 & 63; b = v & 31; r = r << 3 | r >> 2; g = g << 2 | g >> 4; b = b << 3 | b >> 2; }
        else if (t == GL_UNSIGNED_SHORT_4_4_4_4) { r = (v >> 12) * 17; g = (v >> 8 & 15) * 17; b = (v >> 4 & 15) * 17; a = (v & 15) * 17; }
        else { r = v >> 11; g = v >> 6 & 31; b = v >> 1 & 31; r = r << 3 | r >> 2; g = g << 3 | g >> 2; b = b << 3 | b >> 2; a = v & 1 ? 255 : 0; }
        return a << 24 | r << 16 | g << 8 | b;
    }
    switch (f) {
    case GL_ALPHA: return (u32)p[0] << 24;
    case GL_LUMINANCE: return 0xff000000 | p[0] * 0x010101u;
    case GL_LUMINANCE_ALPHA: return (u32)p[1] << 24 | p[0] * 0x010101u;
    case GL_RGB: return 0xff000000 | p[0] << 16 | p[1] << 8 | p[2];
    case GL_BGRA_EXT: return (u32)p[3] << 24 | p[2] << 16 | p[1] << 8 | p[0];
    }
    return (u32)p[3] << 24 | p[0] << 16 | p[1] << 8 | p[2];
}
GL void glTexSubImage2D(GLenum, GLint, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum t, const void *px);
GL void glTexImage2D(GLenum g, GLint level, GLint, GLsizei w, GLsizei h, GLint, GLenum f, GLenum t, const void *px)
{
    if (level || !boundTex[unit] || w < 0 || h < 0 || w > MAX_TEX_SIZE || h > MAX_TEX_SIZE) return;
    Tex &x = tex[boundTex[unit]];
    free(x.px); x.w = w; x.h = h; x.px = w && h ? (u32 *)calloc(w * h, 4) : 0;
    if (px) glTexSubImage2D(g, 0, 0, 0, w, h, f, t, px);
}
GL void glTexSubImage2D(GLenum, GLint level, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum t, const void *px)
{
    Tex &d = tex[boundTex[unit]];
    if (level || !d.px || !px || x < 0 || y < 0 || x + w > d.w || y + h > d.h) return;
    int bpp = bytesPer(f, t), pitch = (w * bpp + unpackAlign - 1) / unpackAlign * unpackAlign;
    for (int j = 0; j < h; ++j) {
        const u8 *s = (const u8 *)px + j * pitch; u32 *o = d.px + (y + j) * d.w + x;
        for (int i = 0; i < w; ++i, s += bpp) o[i] = decode(s, f, t);
    }
}
GL void glCopyTexSubImage2D(GLenum, GLint level, GLint xo, GLint yo, GLint x, GLint y, GLsizei w, GLsizei h)
{
    Target s; Tex &d = tex[boundTex[unit]];
    if (level || !d.px || !target(s)) return;
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i)
        if ((u32)(x + i) < (u32)s.w && (u32)(y + j) < (u32)s.h && (u32)(xo + i) < (u32)d.w && (u32)(yo + j) < (u32)d.h)
            d.px[(yo + j) * d.w + xo + i] = s.px[(y + j) * s.w + x + i];
}
GL void glCopyTexImage2D(GLenum g, GLint level, GLenum f, GLint x, GLint y, GLsizei w, GLsizei h, GLint)
{ glTexImage2D(g, level, f, w, h, 0, f, GL_UNSIGNED_BYTE, 0); glCopyTexSubImage2D(g, level, 0, 0, x, y, w, h); }
GL void glTexParameteri(GLenum, GLenum n, GLint v)
{
    Tex &x = tex[boundTex[unit]];
    if (n == GL_TEXTURE_MAG_FILTER) x.magf = v; else if (n == GL_TEXTURE_MIN_FILTER) x.minf = v; else if (n == GL_TEXTURE_WRAP_S) x.ws = v;
    else if (n == GL_TEXTURE_WRAP_T) x.wt = v;
}
GL void glTexParameterf(GLenum g, GLenum n, GLfloat v) { glTexParameteri(g, n, (GLint)v); }
GL void glTexParameterfv(GLenum g, GLenum n, const GLfloat *v) { glTexParameteri(g, n, (GLint)*v); }
GL void glTexParameteriv(GLenum g, GLenum n, const GLint *v) { glTexParameteri(g, n, *v); }
GL void glGetTexParameteriv(GLenum, GLenum n, GLint *v)
{ Tex &x = tex[boundTex[unit]]; *v = n == GL_TEXTURE_MAG_FILTER ? x.magf : n == GL_TEXTURE_MIN_FILTER ? x.minf : n == GL_TEXTURE_WRAP_S ?
    x.ws : x.wt; }
GL void glGetTexParameterfv(GLenum g, GLenum n, GLfloat *v) { GLint i; glGetTexParameteriv(g, n, &i); *v = (GLfloat)i; }
GL void glGenerateMipmap(GLenum) {}
GL void glCompressedTexImage2D(GLenum, GLint, GLenum, GLsizei, GLsizei, GLint, GLsizei, const void *) { logLine("compressed textures unsupported", 0); }
GL void glCompressedTexSubImage2D(GLenum, GLint, GLint, GLint, GLsizei, GLsizei, GLenum, GLsizei, const void *) {}
GL void glPixelStorei(GLenum n, GLint v) { if (v == 1 || v == 2 || v == 4 || v == 8) { if (n == GL_UNPACK_ALIGNMENT) unpackAlign = v;
    else if (n == GL_PACK_ALIGNMENT) packAlign = v; } }
GL void glReadPixels(GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum, void *px)
{
    Target t; if (!target(t)) return;
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i) {
        u32 c = (u32)(x + i) < (u32)t.w && (u32)(y + j) < (u32)t.h ? t.px[(y + j) * t.w + x + i] : 0;
        u8 *o = (u8 *)px + (j * w + i) * 4; bool bgra = f == GL_BGRA_EXT;
        o[bgra ? 2 : 0] = (u8)(c >> 16); o[1] = (u8)(c >> 8); o[bgra ? 0 : 2] = (u8)c; o[3] = (u8)(c >> 24);
    }
}

// ---- API: shaders -----------------------------------------------------------
GL GLuint glCreateShader(GLenum t) { int i = alloc(sh, MAX_OBJ); sh[i].type = t; return i; }
GL GLuint glCreateProgram(void) { return alloc(prog, MAX_OBJ); }
GL void glDeleteShader(GLuint s) { if (ok(s, MAX_OBJ)) { free(sh[s].src); memset(&sh[s], 0, sizeof(Shader)); } }
GL void glDeleteProgram(GLuint p) { if (ok(p, MAX_OBJ)) { prog[p].used = false; if (curProg == (int)p) curProg = 0; } }
GL void glShaderSource(GLuint s, GLsizei n, const char *const *src, const GLint *len)
{
    if (!ok(s, MAX_OBJ)) return;
    size_t tot = 0; int i;
    for (i = 0; i < n; ++i) tot += len && len[i] >= 0 ? len[i] : strlen(src[i]);
    free(sh[s].src); sh[s].src = (char *)malloc(tot + 1); if (!sh[s].src) return;
    char *o = sh[s].src;
    for (i = 0; i < n; ++i) { size_t l = len && len[i] >= 0 ? len[i] : strlen(src[i]); memcpy(o, src[i], l); o += l; }
    *o = 0;
}
GL void glCompileShader(GLuint) {}
GL void glAttachShader(GLuint p, GLuint s) { if (ok(p, MAX_OBJ) && ok(s, MAX_OBJ)) (sh[s].type == GL_VERTEX_SHADER ? prog[p].vs : prog[p].fs) = s; }
GL void glDetachShader(GLuint p, GLuint s) { if (ok(p, MAX_OBJ)) { if (prog[p].vs == (int)s) prog[p].vs = 0; if (prog[p].fs == (int)s) prog[p].fs = 0; } }
GL void glBindAttribLocation(GLuint p, GLuint l, const char *n)
{
    if (!ok(p, MAX_OBJ) || l >= MAX_ATTR || strlen(n) >= NAME) return;
    Prog &g = prog[p]; int i = find(g.bindName, g.nbind, n);
    if (i < 0) { if (g.nbind == MAX_ATTR) return; i = g.nbind++; strcpy(g.bindName[i], n); }
    g.bindLoc[i] = l;
}
GL void glLinkProgram(GLuint p) { if (ok(p, MAX_OBJ)) link(prog[p]); }
GL void glUseProgram(GLuint p) { if (p < MAX_OBJ) curProg = p; }
GL void glValidateProgram(GLuint) {}
GL GLint glGetAttribLocation(GLuint p, const char *n)
{ if (!ok(p, MAX_OBJ)) return -1; int i = find(prog[p].attr, prog[p].nattr, n); return i < 0 ? -1 : prog[p].attrLoc[i]; }
GL GLint glGetUniformLocation(GLuint p, const char *n) { return ok(p, MAX_OBJ) ? uni(prog[p], n) : -1; }
GL void glGetShaderiv(GLuint s, GLenum n, GLint *v)
{ *v = n == GL_COMPILE_STATUS ? 1 : n == GL_SHADER_TYPE ? (GLint)sh[s % MAX_OBJ].type : n == GL_SHADER_SOURCE_LENGTH && sh[s % MAX_OBJ].src ?
    (GLint)strlen(sh[s % MAX_OBJ].src) + 1 : 0; }
GL void glGetProgramiv(GLuint, GLenum n, GLint *v) { *v = n == GL_LINK_STATUS || n == GL_VALIDATE_STATUS ? 1 : 0; }
static void emptyLog(GLsizei n, GLsizei *l, char *o) { if (l) *l = 0; if (n > 0 && o) *o = 0; }
GL void glGetShaderInfoLog(GLuint, GLsizei n, GLsizei *l, char *o) { emptyLog(n, l, o); }
GL void glGetProgramInfoLog(GLuint, GLsizei n, GLsizei *l, char *o) { emptyLog(n, l, o); }
GL void glGetShaderSource(GLuint s, GLsizei n, GLsizei *l, char *o)
{
    emptyLog(n, l, o); const char *t = sh[s % MAX_OBJ].src;
    if (t && n > 0) { strncpy(o, t, n - 1); o[n - 1] = 0; if (l) *l = (GLsizei)strlen(o); }
}
GL void glGetActiveAttrib(GLuint, GLuint, GLsizei n, GLsizei *l, GLint *s, GLenum *t, char *o) { emptyLog(n, l, o); *s = 0; *t = 0; }
GL void glGetActiveUniform(GLuint, GLuint, GLsizei n, GLsizei *l, GLint *s, GLenum *t, char *o) { emptyLog(n, l, o); *s = 0; *t = 0; }
GL void glGetAttachedShaders(GLuint p, GLsizei n, GLsizei *c, GLuint *o)
{ int k = 0; if (n > k && prog[p % MAX_OBJ].vs) o[k++] = prog[p % MAX_OBJ].vs; if (n > k && prog[p % MAX_OBJ].fs) o[k++] = prog[p % MAX_OBJ].fs; if (c) *c = k; }
GL void glGetShaderPrecisionFormat(GLenum, GLenum, GLint *r, GLint *p) { r[0] = r[1] = 127; *p = 23; }
GL void glShaderBinary(GLsizei, const GLuint *, GLenum, const void *, GLsizei) {}
GL void glReleaseShaderCompiler(void) {}

static void setU(GLint l, const float *v, int n) { if (curProg && l >= 0 && l < MAX_UNI) memcpy(prog[curProg].u[l], v, n * 4); }
static void setI(GLint l, const GLint *v, int n) { float f[4]; for (int i = 0; i < n; ++i) f[i] = (float)v[i]; setU(l, f, n); }
GL void glUniform1f(GLint l, GLfloat a) { setU(l, &a, 1); }
GL void glUniform2f(GLint l, GLfloat a, GLfloat b) { float v[] = { a, b }; setU(l, v, 2); }
GL void glUniform3f(GLint l, GLfloat a, GLfloat b, GLfloat c) { float v[] = { a, b, c }; setU(l, v, 3); }
GL void glUniform4f(GLint l, GLfloat a, GLfloat b, GLfloat c, GLfloat d) { float v[] = { a, b, c, d }; setU(l, v, 4); }
GL void glUniform1i(GLint l, GLint a) { setI(l, &a, 1); }
GL void glUniform2i(GLint l, GLint a, GLint b) { int v[] = { a, b }; setI(l, v, 2); }
GL void glUniform3i(GLint l, GLint a, GLint b, GLint c) { int v[] = { a, b, c }; setI(l, v, 3); }
GL void glUniform4i(GLint l, GLint a, GLint b, GLint c, GLint d) { int v[] = { a, b, c, d }; setI(l, v, 4); }
GL void glUniform1fv(GLint l, GLsizei, const GLfloat *v) { setU(l, v, 1); }
GL void glUniform2fv(GLint l, GLsizei, const GLfloat *v) { setU(l, v, 2); }
GL void glUniform3fv(GLint l, GLsizei, const GLfloat *v) { setU(l, v, 3); }
GL void glUniform4fv(GLint l, GLsizei, const GLfloat *v) { setU(l, v, 4); }
GL void glUniform1iv(GLint l, GLsizei, const GLint *v) { setI(l, v, 1); }
GL void glUniform2iv(GLint l, GLsizei, const GLint *v) { setI(l, v, 2); }
GL void glUniform3iv(GLint l, GLsizei, const GLint *v) { setI(l, v, 3); }
GL void glUniform4iv(GLint l, GLsizei, const GLint *v) { setI(l, v, 4); }
GL void glUniformMatrix2fv(GLint l, GLsizei, GLboolean, const GLfloat *v) { setU(l, v, 4); }
GL void glUniformMatrix3fv(GLint l, GLsizei, GLboolean, const GLfloat *v) { setU(l, v, 9); }
GL void glUniformMatrix4fv(GLint l, GLsizei, GLboolean, const GLfloat *v) { setU(l, v, 16); }
GL void glGetUniformfv(GLuint p, GLint l, GLfloat *v) { if (ok(p, MAX_OBJ) && l >= 0 && l < MAX_UNI) *v = prog[p].u[l][0]; }
GL void glGetUniformiv(GLuint p, GLint l, GLint *v) { if (ok(p, MAX_OBJ) && l >= 0 && l < MAX_UNI) *v = (GLint)prog[p].u[l][0]; }

// ---- API: vertices and drawing ----------------------------------------------
GL void glEnableVertexAttribArray(GLuint i) { if (i < MAX_ATTR) at[i].on = true; }
GL void glDisableVertexAttribArray(GLuint i) { if (i < MAX_ATTR) at[i].on = false; }
GL void glVertexAttribPointer(GLuint i, GLint n, GLenum t, GLboolean norm, GLsizei stride, const void *p)
{ if (i < MAX_ATTR) { Attr &a = at[i]; a.size = n; a.type = t; a.norm = norm != 0; a.stride = stride; a.ptr = (const u8 *)p; a.buf = arrayBuf; } }
GL void glVertexAttrib4f(GLuint i, GLfloat a, GLfloat b, GLfloat c, GLfloat d)
{ if (i < MAX_ATTR) { at[i].gen[0] = a; at[i].gen[1] = b; at[i].gen[2] = c; at[i].gen[3] = d; } }
GL void glVertexAttrib1f(GLuint i, GLfloat a) { glVertexAttrib4f(i, a, 0, 0, 1); }
GL void glVertexAttrib2f(GLuint i, GLfloat a, GLfloat b) { glVertexAttrib4f(i, a, b, 0, 1); }
GL void glVertexAttrib3f(GLuint i, GLfloat a, GLfloat b, GLfloat c) { glVertexAttrib4f(i, a, b, c, 1); }
GL void glVertexAttrib1fv(GLuint i, const GLfloat *v) { glVertexAttrib4f(i, v[0], 0, 0, 1); }
GL void glVertexAttrib2fv(GLuint i, const GLfloat *v) { glVertexAttrib4f(i, v[0], v[1], 0, 1); }
GL void glVertexAttrib3fv(GLuint i, const GLfloat *v) { glVertexAttrib4f(i, v[0], v[1], v[2], 1); }
GL void glVertexAttrib4fv(GLuint i, const GLfloat *v) { glVertexAttrib4f(i, v[0], v[1], v[2], v[3]); }
GL void glGetVertexAttribiv(GLuint i, GLenum n, GLint *v)
{ *v = 0; if (i < MAX_ATTR) *v = n == GL_VERTEX_ATTRIB_ARRAY_ENABLED ? at[i].on : n == GL_VERTEX_ATTRIB_ARRAY_SIZE ? at[i].size
    : n == GL_VERTEX_ATTRIB_ARRAY_STRIDE ? at[i].stride : n == GL_VERTEX_ATTRIB_ARRAY_BUFFER_BINDING ? at[i].buf : 0; }
GL void glGetVertexAttribfv(GLuint i, GLenum n, GLfloat *v)
{ if (i < MAX_ATTR && n == GL_CURRENT_VERTEX_ATTRIB) memcpy(v, at[i].gen, 16); else { GLint k; glGetVertexAttribiv(i, n, &k); *v = (GLfloat)k; } }
GL void glGetVertexAttribPointerv(GLuint i, GLenum, void **p) { *p = i < MAX_ATTR ? (void *)at[i].ptr : 0; }
GL void glDrawArrays(GLenum m, GLint f, GLsizei n) { draw(m, f, n, 0, 0); }
GL void glDrawElements(GLenum m, GLsizei n, GLenum t, const void *i)
{ const u8 *p = elemBuf ? buf[elemBuf].d + (size_t)i : (const u8 *)i; if (p) draw(m, 0, n, t, p); }
GL void glClear(GLbitfield m)
{
    Target t; int r[4]; if (!target(t)) return;
    clipRect(t, false, r); u32 c = pack(clearColor);
    for (int y = r[1]; y < r[3]; ++y) for (int x = r[0], i = y * t.w + x; x < r[2]; ++x, ++i) {
        if (m & GL_COLOR_BUFFER_BIT) t.px[i] = (c & colorMask) | (t.px[i] & ~colorMask);
        if ((m & GL_DEPTH_BUFFER_BIT) && depthMask && t.z) t.z[i] = clearDepth;
        if ((m & GL_STENCIL_BUFFER_BIT) && t.st) t.st[i] = (u8)((clearSt & sWrite) | (t.st[i] & ~sWrite));
    }
}

// ---- API: state -------------------------------------------------------------
static bool *cap(GLenum c) { static bool other; return c == GL_BLEND ? &eBlend : c == GL_DEPTH_TEST ? &eDepth : c == GL_SCISSOR_TEST ?
    &eScissor : c == GL_STENCIL_TEST ? &eStencil : (other = false, &other); }
GL void glEnable(GLenum c) { *cap(c) = true; }
GL void glDisable(GLenum c) { *cap(c) = false; }
GL GLboolean glIsEnabled(GLenum c) { return *cap(c); }
GL void glViewport(GLint x, GLint y, GLsizei w, GLsizei h) { vp[0] = x; vp[1] = y; vp[2] = w; vp[3] = h; }
GL void glScissor(GLint x, GLint y, GLsizei w, GLsizei h) { sc[0] = x; sc[1] = y; sc[2] = w; sc[3] = h; }
GL void glBlendColor(GLfloat r, GLfloat g, GLfloat b, GLfloat a) { blendColor[0] = r; blendColor[1] = g; blendColor[2] = b; blendColor[3] = a; }
GL void glBlendEquation(GLenum) {}
GL void glBlendEquationSeparate(GLenum, GLenum) {}
GL void glBlendFunc(GLenum s, GLenum d) { bs = bsa = s; bd = bda = d; }
GL void glBlendFuncSeparate(GLenum s, GLenum d, GLenum sa, GLenum da) { bs = s; bd = d; bsa = sa; bda = da; }
GL void glClearColor(GLfloat r, GLfloat g, GLfloat b, GLfloat a) { clearColor[0] = r; clearColor[1] = g; clearColor[2] = b; clearColor[3] = a; }
GL void glClearDepthf(GLfloat d) { clearDepth = d; }
GL void glClearStencil(GLint s) { clearSt = s; }
GL void glColorMask(GLboolean r, GLboolean g, GLboolean b, GLboolean a) { colorMask = (a ? 0xff000000 : 0) | (r ? 0xff0000 : 0) | (g ? 0xff00 : 0) | (b ? 0xff : 0); }
GL void glDepthFunc(GLenum f) { depthFunc = f; }
GL void glDepthMask(GLboolean m) { depthMask = m != 0; }
GL void glDepthRangef(GLfloat n, GLfloat f) { dNear = n; dFar = f; }
GL void glStencilFunc(GLenum f, GLint r, GLuint m) { sFunc = f; sRef = r; sMask = m; }
GL void glStencilFuncSeparate(GLenum, GLenum f, GLint r, GLuint m) { glStencilFunc(f, r, m); }
GL void glStencilMask(GLuint m) { sWrite = m; }
GL void glStencilMaskSeparate(GLenum, GLuint m) { sWrite = m; }
GL void glStencilOp(GLenum f, GLenum z, GLenum p) { sFail = f; sZFail = z; sPass = p; }
GL void glStencilOpSeparate(GLenum, GLenum f, GLenum z, GLenum p) { glStencilOp(f, z, p); }
GL void glLineWidth(GLfloat w) { lineWidth = w; }
GL void glCullFace(GLenum) {}
GL void glFrontFace(GLenum) {}
GL void glHint(GLenum, GLenum) {}
GL void glPolygonOffset(GLfloat, GLfloat) {}
GL void glSampleCoverage(GLfloat, GLboolean) {}
GL void glFinish(void) {}
GL void glFlush(void) {}
GL GLenum glGetError(void) { return 0; }
GL const u8 *glGetString(GLenum n)
{
    return (const u8 *)(n == GL_VENDOR ? "aoihu bench" : n == GL_RENDERER ? "software Qt Quick rasteriser" : n == GL_VERSION ? "OpenGL ES 2.0 bench"
                      : n == GL_SHADING_LANGUAGE_VERSION ? "OpenGL ES GLSL ES 1.00" : n == GL_EXTENSIONS ? "GL_OES_texture_npot" : "");
}
GL void glGetIntegerv(GLenum n, GLint *v)
{
    switch (n) {
    case GL_MAX_TEXTURE_SIZE: case GL_MAX_RENDERBUFFER_SIZE: *v = MAX_TEX_SIZE; return;
    case GL_VIEWPORT: memcpy(v, vp, 16); return;
    case GL_SCISSOR_BOX: memcpy(v, sc, 16); return;
    case GL_MAX_VIEWPORT_DIMS: v[0] = v[1] = 4096; return;
    case GL_FRAMEBUFFER_BINDING: *v = curFbo; return;
    case GL_RENDERBUFFER_BINDING: *v = curRb; return;
    case GL_TEXTURE_BINDING_2D: *v = boundTex[unit]; return;
    case GL_ACTIVE_TEXTURE: *v = GL_TEXTURE0 + unit; return;
    case GL_ARRAY_BUFFER_BINDING: *v = arrayBuf; return;
    case GL_ELEMENT_ARRAY_BUFFER_BINDING: *v = elemBuf; return;
    case GL_CURRENT_PROGRAM: *v = curProg; return;
    case GL_MAX_VERTEX_ATTRIBS: *v = MAX_ATTR; return;
    case GL_MAX_TEXTURE_IMAGE_UNITS: case GL_MAX_COMBINED_TEXTURE_IMAGE_UNITS: *v = 8; return;
    case GL_MAX_VERTEX_UNIFORM_VECTORS: case GL_MAX_FRAGMENT_UNIFORM_VECTORS: *v = 128; return;
    case GL_MAX_VARYING_VECTORS: *v = 8; return;
    case GL_RED_BITS: case GL_GREEN_BITS: case GL_BLUE_BITS: case GL_ALPHA_BITS: case GL_STENCIL_BITS: *v = 8; return;
    case GL_DEPTH_BITS: *v = 24; return;
    case GL_UNPACK_ALIGNMENT: *v = unpackAlign; return;
    case GL_PACK_ALIGNMENT: *v = packAlign; return;
    case GL_DEPTH_WRITEMASK: *v = depthMask; return;
    case GL_BLEND: case GL_DEPTH_TEST: case GL_SCISSOR_TEST: case GL_STENCIL_TEST: *v = *cap(n); return;
    }
    *v = 0;
}
GL void glGetFloatv(GLenum n, GLfloat *v) { GLint i[4]; glGetIntegerv(n, i); *v = (GLfloat)i[0]; }
GL void glGetBooleanv(GLenum n, GLboolean *v) { GLint i[4]; glGetIntegerv(n, i); *v = i[0] != 0; }
GL void glGetBufferParameteriv(GLenum t, GLenum n, GLint *v) { *v = n == GL_BUFFER_SIZE ? buf[t == GL_ARRAY_BUFFER ? arrayBuf : elemBuf].n : 0; }
GL void glGetFramebufferAttachmentParameteriv(GLenum, GLenum, GLenum, GLint *v) { *v = 0; }
GL void glGetRenderbufferParameteriv(GLenum, GLenum n, GLint *v) { *v = n == GL_RENDERBUFFER_WIDTH ? rb[curRb].w : n == GL_RENDERBUFFER_HEIGHT ?
    rb[curRb].h : 0; }
