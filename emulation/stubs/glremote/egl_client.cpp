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

static EGLint lastError = EGL_SUCCESS; static LONG nextId; static EGLint interval = 1; static bool ready;
static EGLBoolean fail(EGLint e) { lastError = e; return 0; }
static EGLBoolean ok() { lastError = EGL_SUCCESS; return 1; }
static EglContext *cur() { return (EglContext *)benchGetCurrent(); }

// ---- configs: RGB565 and RGBA8888, both with 24-bit depth and 8-bit stencil -------
enum { CONFIGS = 2 };
static EGLint attrib(int cfg, EGLint a, bool *known)
{
    bool c16 = cfg == 1;
    switch (a) {
    case EGL_BUFFER_SIZE: return c16 ? 16 : 32;
    case EGL_ALPHA_SIZE: return c16 ? 0 : 8;
    case EGL_BLUE_SIZE: case EGL_RED_SIZE: return c16 ? 5 : 8;
    case EGL_GREEN_SIZE: return c16 ? 6 : 8;
    case EGL_DEPTH_SIZE: return 24; case EGL_STENCIL_SIZE: return 8;
    case EGL_CONFIG_CAVEAT: return EGL_NONE;
    case EGL_CONFIG_ID: return cfg;
    case EGL_MAX_PBUFFER_HEIGHT: case EGL_MAX_PBUFFER_WIDTH: return 8192;
    case EGL_MAX_PBUFFER_PIXELS: return 8192 * 8192;
    case EGL_NATIVE_RENDERABLE: return 1;
    case EGL_SURFACE_TYPE: return 5; // window | pbuffer
    case EGL_TRANSPARENT_TYPE: return EGL_NONE;
    case EGL_MIN_SWAP_INTERVAL: return 0; case EGL_MAX_SWAP_INTERVAL: return 1;
    case EGL_COLOR_BUFFER_TYPE: return EGL_RGB_BUFFER;
    case EGL_RENDERABLE_TYPE: case EGL_CONFORMANT: return 4; // ES 2
    case EGL_LEVEL: case EGL_NATIVE_VISUAL_ID: case EGL_NATIVE_VISUAL_TYPE: case EGL_SAMPLES: case EGL_SAMPLE_BUFFERS:
    case EGL_TRANSPARENT_BLUE_VALUE: case EGL_TRANSPARENT_GREEN_VALUE: case EGL_TRANSPARENT_RED_VALUE:
    case EGL_BIND_TO_TEXTURE_RGB: case EGL_BIND_TO_TEXTURE_RGBA: case EGL_LUMINANCE_SIZE: case EGL_ALPHA_MASK_SIZE: return 0;
    }
    *known = false; return 0;
}
static bool matches(int cfg, const EGLint *l)
{
    for (; l && *l != EGL_NONE; l += 2) {
        EGLint a = l[0], want = l[1]; bool known = true;
        EGLint have = attrib(cfg, a, &known);
        if (!known || want == -1) continue;
        switch (a) {
        case EGL_BUFFER_SIZE: case EGL_ALPHA_SIZE: case EGL_BLUE_SIZE: case EGL_GREEN_SIZE: case EGL_RED_SIZE: case EGL_DEPTH_SIZE:
        case EGL_STENCIL_SIZE:
        case EGL_SAMPLES: case EGL_SAMPLE_BUFFERS: case EGL_LUMINANCE_SIZE: case EGL_ALPHA_MASK_SIZE: if (have < want) return false; break;
        case EGL_SURFACE_TYPE: case EGL_RENDERABLE_TYPE: case EGL_CONFORMANT: if ((have & want) != want) return false; break;
        case EGL_TRANSPARENT_BLUE_VALUE: case EGL_TRANSPARENT_GREEN_VALUE: case EGL_TRANSPARENT_RED_VALUE: case EGL_MAX_PBUFFER_HEIGHT:
        case EGL_MAX_PBUFFER_PIXELS: case EGL_MAX_PBUFFER_WIDTH: break;
        default: if (have != want) return false;
        }
    }
    return true;
}
EGLAPI EGLint eglGetError(void) { EGLint e = lastError; lastError = EGL_SUCCESS; return e; }
EGLAPI void *eglGetDisplay(HDC) { return (void *)1; }
EGLAPI EGLBoolean eglInitialize(void *, EGLint *a, EGLint *b)
{ if (!benchConnect()) return fail(EGL_NOT_INITIALIZED); ready = true; if (a) *a = 1; if (b) *b = 4; return ok(); }
EGLAPI EGLBoolean eglTerminate(void *) { return ok(); }
EGLAPI const char *eglQueryString(void *, EGLint n)
{ return n == EGL_VENDOR ? "Imagination Technologies" : n == EGL_VERSION ? "1.4 build 1.3" : n == EGL_CLIENT_APIS ? "OpenGL_ES"
    : n == EGL_EXTENSIONS ? "" : 0; }
EGLAPI EGLBoolean eglGetConfigs(void *, void **c, EGLint n, EGLint *out)
{ int k = 0; for (; k < CONFIGS && (!c || k < n); ++k) if (c) c[k] = (void *)(k + 1);
    if (!out) return fail(EGL_BAD_PARAMETER); *out = k; return ok(); }
EGLAPI EGLBoolean eglChooseConfig(void *, const EGLint *l, void **c, EGLint n, EGLint *out)
{
    if (!out) return fail(EGL_BAD_PARAMETER);
    // EGL 1.4 sort order: most colour bits first if the caller asked for any, else the smallest buffer.
    bool deep = false; int k = 0;
    for (const EGLint *p = l; p && *p != EGL_NONE; p += 2) if (*p >= EGL_ALPHA_SIZE && *p <= EGL_RED_SIZE && p[1] > 0) deep = true;
    for (int i = 0; i < CONFIGS; ++i) {
        int cfg = deep ? CONFIGS - i : i + 1;
        if (matches(cfg, l) && (!c || k < n)) { if (c) c[k] = (void *)cfg; ++k; }
    }
    *out = k; return ok();
}
EGLAPI EGLBoolean eglGetConfigAttrib(void *, void *c, EGLint a, EGLint *v)
{
    bool known = true; int cfg = (int)c;
    if (cfg < 1 || cfg > CONFIGS) return fail(EGL_BAD_CONFIG);
    EGLint r = attrib(cfg, a, &known); if (!known) return fail(EGL_BAD_ATTRIBUTE);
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
    if ((int)cfg < 1 || (int)cfg > CONFIGS) { fail(EGL_BAD_CONFIG); return 0; }
    Surface *s = (Surface *)calloc(1, sizeof(Surface));
    if (!s) { fail(EGL_BAD_ALLOC); return 0; }
    s->id = 1 + (u32)InterlockedIncrement(&nextId) % 62; s->wnd = w; s->w = pw; s->h = ph; s->bits = (int)cfg == 1 ? 16 : 32;
    if (!fit(s)) { free(s); fail(EGL_BAD_ALLOC); return 0; }
    ok(); return s;
}
EGLAPI void *eglCreateWindowSurface(void *, void *cfg, HWND w, const EGLint *)
{ if (!IsWindow(w)) { fail(EGL_BAD_NATIVE_WINDOW); return 0; } return create(cfg, w, 0, 0); }
EGLAPI void *eglCreatePbufferSurface(void *, void *cfg, const EGLint *l)
{
    int w = 0, h = 0;
    for (; l && *l != EGL_NONE; l += 2) { if (*l == EGL_WIDTH) w = l[1]; if (*l == EGL_HEIGHT) h = l[1]; }
    if (w < 0 || h < 0 || w > 8192 || h > 8192) { fail(EGL_BAD_PARAMETER); return 0; }
    return create(cfg, 0, w ? w : 1, h ? h : 1);
}
EGLAPI void *eglCreatePixmapSurface(void *, void *, void *, const EGLint *) { fail(EGL_BAD_MATCH); return 0; }
EGLAPI void *eglCreatePbufferFromClientBuffer(void *, unsigned, void *, void *, const EGLint *) { fail(EGL_BAD_PARAMETER); return 0; }
EGLAPI EGLBoolean eglDestroySurface(void *, void *p)
{
    Surface *s = (Surface *)p; EglContext *c = cur();
    if (!s) return fail(EGL_BAD_SURFACE);
    if (c && c->surface == s) { attach(c, 0); benchForget(&c->gl); }
    benchRpc(OP_DestroySurface, &s->id, 1); free(s);
    return ok();
}
EGLAPI EGLBoolean eglQuerySurface(void *, void *p, EGLint a, EGLint *v)
{
    Surface *s = (Surface *)p; if (!s) return fail(EGL_BAD_SURFACE);
    switch (a) {
    case EGL_WIDTH: *v = s->w; break; case EGL_HEIGHT: *v = s->h; break;
    case EGL_CONFIG_ID: *v = s->bits == 16 ? 1 : 2; break;
    case EGL_RENDER_BUFFER: *v = EGL_BACK_BUFFER; break;
    case EGL_SWAP_BEHAVIOR: *v = EGL_BUFFER_DESTROYED; break;
    default: return fail(EGL_BAD_ATTRIBUTE);
    }
    return ok();
}
EGLAPI EGLBoolean eglSurfaceAttrib(void *, void *, EGLint, EGLint) { return ok(); }
EGLAPI EGLBoolean eglBindTexImage(void *, void *, EGLint) { return fail(EGL_BAD_MATCH); }
EGLAPI EGLBoolean eglReleaseTexImage(void *, void *, EGLint) { return fail(EGL_BAD_MATCH); }
EGLAPI EGLBoolean eglCopyBuffers(void *, void *, void *) { return fail(EGL_BAD_NATIVE_PIXMAP); }

// ---- contexts -------------------------------------------------------------------------
EGLAPI EGLBoolean eglBindAPI(unsigned a) { return a == EGL_OPENGL_ES_API ? ok() : fail(EGL_BAD_PARAMETER); }
EGLAPI unsigned eglQueryAPI(void) { return EGL_OPENGL_ES_API; }
EGLAPI void *eglCreateContext(void *, void *cfg, void *share, const EGLint *l)
{
    EGLint ver = 1;
    for (; l && *l != EGL_NONE; l += 2) if (*l == EGL_CONTEXT_CLIENT_VERSION) ver = l[1];
    if (!ready) { fail(EGL_NOT_INITIALIZED); return 0; }
    if (ver != 2) { fail(EGL_BAD_CONFIG); return 0; } // only ES 2.0 is emulated
    EglContext *c = (EglContext *)calloc(1, sizeof(EglContext));
    if (!c) { fail(EGL_BAD_ALLOC); return 0; }
    c->gl.id = 1 + (u32)InterlockedIncrement(&nextId) % 62; c->gl.pack = c->gl.unpack = 4; c->config = (int)cfg;
    u32 a[2] = { c->gl.id, share ? ((EglContext *)share)->gl.id : 0 };
    benchRpc(OP_CreateContext, a, 2); ok(); return c;
}
EGLAPI EGLBoolean eglMakeCurrent(void *, void *draw, void *, void *ctx)
{
    EglContext *c = (EglContext *)ctx, *was = cur(); Surface *s = (Surface *)draw;
    if (!c && s) return fail(EGL_BAD_MATCH);
    if (s && !fit(s)) return fail(EGL_BAD_NATIVE_WINDOW);
    if (c && c == was && c->surface == s && (!s || (c->gl.w == s->w && c->gl.h == s->h))) return ok();
    if (c) attach(c, s);
    benchSetCurrent(c ? &c->gl : 0);
    return ok();
}
EGLAPI EGLBoolean eglDestroyContext(void *, void *p)
{
    EglContext *c = (EglContext *)p; if (!c) return fail(EGL_BAD_CONTEXT);
    if (cur() == c) benchSetCurrent(0);
    benchForget(&c->gl); benchRpc(OP_DestroyContext, &c->gl.id, 1); free(c);
    return ok();
}
EGLAPI EGLBoolean eglQueryContext(void *, void *p, EGLint a, EGLint *v)
{
    if (!p) return fail(EGL_BAD_CONTEXT);
    switch (a) {
    case EGL_CONFIG_ID: *v = ((EglContext *)p)->config; break; case EGL_CONTEXT_CLIENT_TYPE: *v = EGL_OPENGL_ES_API; break;
    case EGL_CONTEXT_CLIENT_VERSION: *v = 2; break; case EGL_RENDER_BUFFER: *v = EGL_BACK_BUFFER; break;
    default: return fail(EGL_BAD_ATTRIBUTE);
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
    if (!s || !c || c->surface != s) return fail(EGL_BAD_SURFACE);
    if (!s->wnd) return ok(); // no effect on pbuffers
    while (interval && GetTickCount() - s->last < 16) Sleep(1); // 60 Hz panel
    s->last = GetTickCount();
    benchSwap(present, s);
    int w = s->w, h = s->h;
    if (!fit(s)) return fail(EGL_BAD_NATIVE_WINDOW);
    if (s->w != w || s->h != h) { attach(c, s); benchForget(&c->gl); }
    return ok();
}
EGLAPI void *eglGetProcAddress(const char *) { return 0; } // no advertised extension adds functions
