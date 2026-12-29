// EGL 1.4 for the WinCE bench (libEGL.dll), on top of the remote GL driver.
// Finished frames come back from glhost and are blitted to the window.
// Bench only: never deploy to a car.
#include <windows.h>
#include "client.h"

typedef int EGLint; typedef unsigned int EGLBoolean;
#define EGLAPI extern "C"
extern "C" {
int benchConnect(void); Context *benchGetCurrent(void); void benchSetCurrent(Context *);
void benchForget(Context *); void benchRpc(u32, const u32 *, u32); void benchSwap(void (*)(void *, const void *), void *);
}
struct Surface { u32 id; HWND wnd; int w, h, bits; DWORD last; };
struct EglContext { Context gl; Surface *surface; int config; };

static EGLint lastError = 0x3000; static LONG nextId; static EGLint interval = 1; static bool ready;
static EGLBoolean fail(EGLint e) { lastError = e; return 0; }
static EGLBoolean ok() { lastError = 0x3000; return 1; }
static EglContext *cur() { return (EglContext *)benchGetCurrent(); }

// ---- configs: RGB565 and RGBA8888, both with 24-bit depth and 8-bit stencil -------
enum { CONFIGS = 2 };
static EGLint attrib(int cfg, EGLint a, bool *known)
{
    bool c16 = cfg == 1;
    switch (a) {
    case 0x3020: return c16 ? 16 : 32;               // BUFFER_SIZE
    case 0x3021: return c16 ? 0 : 8;                 // ALPHA
    case 0x3022: case 0x3024: return c16 ? 5 : 8;    // BLUE, RED
    case 0x3023: return c16 ? 6 : 8;                 // GREEN
    case 0x3025: return 24; case 0x3026: return 8;   // DEPTH, STENCIL
    case 0x3027: return 0x3038;                      // CONFIG_CAVEAT = NONE
    case 0x3028: return cfg;
    case 0x302A: case 0x302C: return 8192;           // MAX_PBUFFER_HEIGHT, WIDTH
    case 0x302B: return 8192 * 8192;
    case 0x302D: return 1;                           // NATIVE_RENDERABLE
    case 0x3033: return 5;                           // SURFACE_TYPE: window | pbuffer
    case 0x3034: return 0x3038;                      // TRANSPARENT_TYPE
    case 0x303B: return 0; case 0x303C: return 1;    // swap interval range
    case 0x303F: return 0x308E;                      // COLOR_BUFFER_TYPE = RGB
    case 0x3040: case 0x3042: return 4;              // RENDERABLE_TYPE, CONFORMANT = ES2
    case 0x3029: case 0x302E: case 0x302F: case 0x3031: case 0x3032: case 0x3035: case 0x3036: case 0x3037:
    case 0x3039: case 0x303A: case 0x303D: case 0x303E: return 0;
    }
    *known = false; return 0;
}
static bool matches(int cfg, const EGLint *l)
{
    for (; l && *l != 0x3038; l += 2) {
        EGLint a = l[0], want = l[1]; bool known = true;
        EGLint have = attrib(cfg, a, &known);
        if (!known || want == -1) continue;
        switch (a) {
        case 0x3020: case 0x3021: case 0x3022: case 0x3023: case 0x3024: case 0x3025: case 0x3026:
        case 0x3031: case 0x3032: case 0x303D: case 0x303E: if (have < want) return false; break;
        case 0x3033: case 0x3040: case 0x3042: if ((have & want) != want) return false; break;
        case 0x3035: case 0x3036: case 0x3037: case 0x302A: case 0x302B: case 0x302C: break;
        default: if (have != want) return false;
        }
    }
    return true;
}
EGLAPI EGLint eglGetError(void) { EGLint e = lastError; lastError = 0x3000; return e; }
EGLAPI void *eglGetDisplay(HDC) { return (void *)1; }
EGLAPI EGLBoolean eglInitialize(void *, EGLint *a, EGLint *b)
{ if (!benchConnect()) return fail(0x3001); ready = true; if (a) *a = 1; if (b) *b = 4; return ok(); }
EGLAPI EGLBoolean eglTerminate(void *) { return ok(); }
EGLAPI const char *eglQueryString(void *, EGLint n)
{ return n == 0x3053 ? "Imagination Technologies" : n == 0x3054 ? "1.4 build 1.3" : n == 0x308D ? "OpenGL_ES" : n == 0x3055 ? "" : 0; }
EGLAPI EGLBoolean eglGetConfigs(void *, void **c, EGLint n, EGLint *out)
{ int k = 0; for (; k < CONFIGS && (!c || k < n); ++k) if (c) c[k] = (void *)(k + 1); if (!out) return fail(0x300C); *out = k; return ok(); }
EGLAPI EGLBoolean eglChooseConfig(void *, const EGLint *l, void **c, EGLint n, EGLint *out)
{
    if (!out) return fail(0x300C);
    // EGL 1.4 sort order: most colour bits first if the caller asked for any, else the smallest buffer.
    bool deep = false; int k = 0;
    for (const EGLint *p = l; p && *p != 0x3038; p += 2) if (*p >= 0x3021 && *p <= 0x3024 && p[1] > 0) deep = true;
    for (int i = 0; i < CONFIGS; ++i) {
        int cfg = deep ? CONFIGS - i : i + 1;
        if (matches(cfg, l) && (!c || k < n)) { if (c) c[k] = (void *)cfg; ++k; }
    }
    *out = k; return ok();
}
EGLAPI EGLBoolean eglGetConfigAttrib(void *, void *c, EGLint a, EGLint *v)
{
    bool known = true; int cfg = (int)c;
    if (cfg < 1 || cfg > CONFIGS) return fail(0x3005);
    EGLint r = attrib(cfg, a, &known); if (!known) return fail(0x3004);
    *v = r; return ok();
}

// ---- surfaces -----------------------------------------------------------------------
static bool fit(Surface *s) // follow the window's size
{
    RECT r;
    if (!s->wnd) return true;
    if (!GetClientRect(s->wnd, &r)) return false;
    s->w = r.right > 0 ? r.right : 1; s->h = r.bottom > 0 ? r.bottom : 1;
    return true;
}
static void present(void *p, const void *px)
{
    Surface *s = (Surface *)p; BITMAPINFO bi; memset(&bi, 0, sizeof bi);
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER); bi.bmiHeader.biWidth = s->w; bi.bmiHeader.biHeight = s->h; // bottom-up = GL order
    bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; bi.bmiHeader.biCompression = BI_RGB;
    HDC d = GetDC(s->wnd);
    SetDIBitsToDevice(d, 0, 0, s->w, s->h, 0, 0, 0, s->h, px, &bi, DIB_RGB_COLORS);
    ReleaseDC(s->wnd, d);
}
static void attach(EglContext *c, Surface *s)
{ c->surface = s; c->gl.surface = s ? s->id : 0; c->gl.w = s ? s->w : 0; c->gl.h = s ? s->h : 0; c->gl.bits = s ? s->bits : 0; }
static Surface *create(void *cfg, HWND w, int pw, int ph)
{
    if ((int)cfg < 1 || (int)cfg > CONFIGS) { fail(0x3005); return 0; }
    Surface *s = (Surface *)calloc(1, sizeof(Surface));
    if (!s) { fail(0x3003); return 0; }
    s->id = 1 + (u32)InterlockedIncrement(&nextId) % 62; s->wnd = w; s->w = pw; s->h = ph; s->bits = (int)cfg == 1 ? 16 : 32;
    if (!fit(s)) { free(s); fail(0x3003); return 0; }
    ok(); return s;
}
EGLAPI void *eglCreateWindowSurface(void *, void *cfg, HWND w, const EGLint *)
{ if (!IsWindow(w)) { fail(0x300B); return 0; } return create(cfg, w, 0, 0); }
EGLAPI void *eglCreatePbufferSurface(void *, void *cfg, const EGLint *l)
{
    int w = 0, h = 0;
    for (; l && *l != 0x3038; l += 2) { if (*l == 0x3057) w = l[1]; if (*l == 0x3056) h = l[1]; }
    if (w < 0 || h < 0 || w > 8192 || h > 8192) { fail(0x300C); return 0; }
    return create(cfg, 0, w ? w : 1, h ? h : 1);
}
EGLAPI void *eglCreatePixmapSurface(void *, void *, void *, const EGLint *) { fail(0x3009); return 0; }
EGLAPI void *eglCreatePbufferFromClientBuffer(void *, unsigned, void *, void *, const EGLint *) { fail(0x300C); return 0; }
EGLAPI EGLBoolean eglDestroySurface(void *, void *p)
{
    Surface *s = (Surface *)p; EglContext *c = cur();
    if (!s) return fail(0x300D);
    if (c && c->surface == s) { attach(c, 0); benchForget(&c->gl); }
    benchRpc(OP_DestroySurface, &s->id, 1); free(s);
    return ok();
}
EGLAPI EGLBoolean eglQuerySurface(void *, void *p, EGLint a, EGLint *v)
{
    Surface *s = (Surface *)p; if (!s) return fail(0x300D);
    switch (a) {
    case 0x3057: *v = s->w; break; case 0x3056: *v = s->h; break;
    case 0x3028: *v = s->bits == 16 ? 1 : 2; break;
    case 0x3086: *v = 0x3084; break; // RENDER_BUFFER = BACK_BUFFER
    case 0x3093: *v = 0x3095; break; // SWAP_BEHAVIOR = BUFFER_DESTROYED
    default: return fail(0x3004);
    }
    return ok();
}
EGLAPI EGLBoolean eglSurfaceAttrib(void *, void *, EGLint, EGLint) { return ok(); }
EGLAPI EGLBoolean eglBindTexImage(void *, void *, EGLint) { return fail(0x3009); }
EGLAPI EGLBoolean eglReleaseTexImage(void *, void *, EGLint) { return fail(0x3009); }
EGLAPI EGLBoolean eglCopyBuffers(void *, void *, void *) { return fail(0x300A); }

// ---- contexts -------------------------------------------------------------------------
EGLAPI EGLBoolean eglBindAPI(unsigned a) { return a == 0x30A0 ? ok() : fail(0x300C); }
EGLAPI unsigned eglQueryAPI(void) { return 0x30A0; }
EGLAPI void *eglCreateContext(void *, void *cfg, void *share, const EGLint *l)
{
    EGLint ver = 1;
    for (; l && *l != 0x3038; l += 2) if (*l == 0x3098) ver = l[1];
    if (!ready) { fail(0x3001); return 0; }
    if (ver != 2) { fail(0x3005); return 0; } // only ES 2.0 is emulated
    EglContext *c = (EglContext *)calloc(1, sizeof(EglContext));
    if (!c) { fail(0x3003); return 0; }
    c->gl.id = 1 + (u32)InterlockedIncrement(&nextId) % 62; c->gl.pack = c->gl.unpack = 4; c->config = (int)cfg;
    u32 a[2] = { c->gl.id, share ? ((EglContext *)share)->gl.id : 0 };
    benchRpc(OP_CreateContext, a, 2); ok(); return c;
}
EGLAPI EGLBoolean eglMakeCurrent(void *, void *draw, void *, void *ctx)
{
    EglContext *c = (EglContext *)ctx, *was = cur(); Surface *s = (Surface *)draw;
    if (!c && s) return fail(0x3009);
    if (s && !fit(s)) return fail(0x300B);
    if (c && c == was && c->surface == s && (!s || (c->gl.w == s->w && c->gl.h == s->h))) return ok();
    if (c) attach(c, s);
    benchSetCurrent(c ? &c->gl : 0);
    return ok();
}
EGLAPI EGLBoolean eglDestroyContext(void *, void *p)
{
    EglContext *c = (EglContext *)p; if (!c) return fail(0x3006);
    if (cur() == c) benchSetCurrent(0);
    benchForget(&c->gl); benchRpc(OP_DestroyContext, &c->gl.id, 1); free(c);
    return ok();
}
EGLAPI EGLBoolean eglQueryContext(void *, void *p, EGLint a, EGLint *v)
{
    if (!p) return fail(0x3006);
    switch (a) {
    case 0x3028: *v = ((EglContext *)p)->config; break; case 0x3097: *v = 0x30A0; break;
    case 0x3098: *v = 2; break; case 0x3086: *v = 0x3084; break;
    default: return fail(0x3004);
    }
    return ok();
}
EGLAPI void *eglGetCurrentContext(void) { return cur(); }
EGLAPI void *eglGetCurrentSurface(EGLint) { return cur() ? cur()->surface : 0; }
EGLAPI void *eglGetCurrentDisplay(void) { return cur() ? (void *)1 : 0; }
EGLAPI EGLBoolean eglWaitClient(void) { return ok(); }
EGLAPI EGLBoolean eglWaitGL(void) { return ok(); }
EGLAPI EGLBoolean eglWaitNative(EGLint) { return ok(); }
EGLAPI EGLBoolean eglReleaseThread(void) { benchSetCurrent(0); return ok(); }
EGLAPI EGLBoolean eglSwapInterval(void *, EGLint n) { interval = n > 0; return ok(); }
EGLAPI EGLBoolean eglSwapBuffers(void *, void *p)
{
    Surface *s = (Surface *)p; EglContext *c = cur();
    if (!s || !c || c->surface != s) return fail(0x300D);
    if (!s->wnd) return ok(); // no effect on pbuffers
    while (interval && GetTickCount() - s->last < 16) Sleep(1); // 60 Hz panel
    s->last = GetTickCount();
    benchSwap(present, s);
    int w = s->w, h = s->h;
    if (!fit(s)) return fail(0x300B);
    if (s->w != w || s->h != h) { attach(c, s); benchForget(&c->gl); }
    return ok();
}
EGLAPI void *eglGetProcAddress(const char *) { return 0; } // no advertised extension adds functions
