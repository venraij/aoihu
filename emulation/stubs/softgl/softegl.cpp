// EGL 1.4 stand-in for the WinCE bench (libEGL.dll): window surfaces are DIB
// sections that softgles.cpp draws into and eglSwapBuffers blits to the window.
// Bench only: never deploy to a car.
#include <windows.h>
#include "../gl_names.h"

typedef int EGLint; typedef unsigned int EGLBoolean;
#define EGLAPI extern "C"
extern "C" void benchglSetTarget(void *px, int w, int h);

struct Surface { HWND wnd; HDC dc; HBITMAP bmp; HGDIOBJ old; void *px; int w, h; };
static Surface *current; static void *currentContext; static EGLint lastError = EGL_SUCCESS;

static void release(Surface *s)
{
    if (s->dc) { SelectObject(s->dc, s->old); DeleteDC(s->dc); }
    if (s->bmp) DeleteObject(s->bmp);
    s->dc = 0; s->bmp = 0; s->px = 0; s->w = s->h = 0;
}
static bool fit(Surface *s) // (re)create the backing store at the window's size
{
    RECT r;
    if (!GetClientRect(s->wnd, &r)) return false;
    int w = r.right > 0 ? r.right : 1, h = r.bottom > 0 ? r.bottom : 1;
    if (s->px && s->w == w && s->h == h) return true;
    release(s);
    BITMAPINFO bi; memset(&bi, 0, sizeof bi);
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER); bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = h; // bottom-up = GL order
    bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; bi.bmiHeader.biCompression = BI_RGB;
    HDC d = GetDC(s->wnd);
    s->dc = CreateCompatibleDC(d);
    s->bmp = CreateDIBSection(d, &bi, DIB_RGB_COLORS, &s->px, 0, 0);
    ReleaseDC(s->wnd, d);
    if (!s->dc || !s->bmp || !s->px) { if (s->bmp) DeleteObject(s->bmp); if (s->dc) DeleteDC(s->dc); s->dc = 0; s->bmp = 0; s->px = 0; lastError = EGL_BAD_ALLOC; return false; }
    s->old = SelectObject(s->dc, s->bmp); s->w = w; s->h = h;
    return true;
}

EGLAPI EGLint eglGetError(void) { EGLint e = lastError; lastError = EGL_SUCCESS; return e; }
EGLAPI void *eglGetDisplay(HDC) { return (void *)1; }
EGLAPI EGLBoolean eglInitialize(void *, EGLint *a, EGLint *b) { if (a) *a = 1; if (b) *b = 4; return 1; }
EGLAPI EGLBoolean eglTerminate(void *) { return 1; }
EGLAPI const char *eglQueryString(void *, EGLint n) { return n == EGL_VENDOR ? "aoihu bench" : n == EGL_VERSION ? "1.4" : n == EGL_CLIENT_APIS ? "OpenGL_ES" : ""; }
EGLAPI EGLBoolean eglGetConfigs(void *, void **c, EGLint n, EGLint *out) { if (c && n > 0) c[0] = (void *)1; if (out) *out = 1; return 1; }
EGLAPI EGLBoolean eglChooseConfig(void *d, const EGLint *, void **c, EGLint n, EGLint *out) { return eglGetConfigs(d, c, n, out); }
EGLAPI EGLBoolean eglGetConfigAttrib(void *, void *, EGLint a, EGLint *v)
{
    switch (a) {
    case EGL_BUFFER_SIZE: *v = 32; break;
    case EGL_ALPHA_SIZE: case EGL_BLUE_SIZE: case EGL_GREEN_SIZE: case EGL_RED_SIZE: case EGL_STENCIL_SIZE: *v = 8; break;
    case EGL_DEPTH_SIZE: *v = 24; break;
    case EGL_CONFIG_ID: *v = 1; break;
    case EGL_SURFACE_TYPE: case EGL_RENDERABLE_TYPE: *v = 4; break;
    default: *v = 0;
    }
    return 1;
}
EGLAPI void *eglCreateWindowSurface(void *, void *, HWND w, const EGLint *)
{
    Surface *s = (Surface *)calloc(1, sizeof(Surface));
    if (!s) return 0;
    s->wnd = w;
    if (!fit(s)) { free(s); return 0; }
    return s;
}
EGLAPI EGLBoolean eglDestroySurface(void *, void *p)
{
    Surface *s = (Surface *)p;
    if (!s) return 0;
    if (current == s) { current = 0; benchglSetTarget(0, 0, 0); }
    release(s); free(s);
    return 1;
}
EGLAPI EGLBoolean eglQuerySurface(void *, void *p, EGLint a, EGLint *v)
{ Surface *s = (Surface *)p; if (!s) return 0; *v = a == EGL_WIDTH ? s->w : a == EGL_HEIGHT ? s->h : 0; return 1; }
EGLAPI EGLBoolean eglBindAPI(unsigned) { return 1; }
EGLAPI unsigned eglQueryAPI(void) { return EGL_OPENGL_ES_API; }
EGLAPI EGLBoolean eglWaitClient(void) { return 1; }
EGLAPI EGLBoolean eglReleaseThread(void) { return 1; }
EGLAPI EGLBoolean eglSwapInterval(void *, EGLint) { return 1; }
EGLAPI void *eglCreateContext(void *, void *, void *, const EGLint *) { return calloc(1, 4); }
EGLAPI EGLBoolean eglDestroyContext(void *, void *c) { if (currentContext == c) currentContext = 0; free(c); return 1; }
EGLAPI EGLBoolean eglMakeCurrent(void *, void *draw, void *, void *ctx)
{
    current = (Surface *)draw; currentContext = ctx;
    if (current && !fit(current)) { current = 0; return 0; }
    benchglSetTarget(current ? current->px : 0, current ? current->w : 0, current ? current->h : 0);
    return 1;
}
EGLAPI void *eglGetCurrentContext(void) { return currentContext; }
EGLAPI void *eglGetCurrentSurface(EGLint) { return current; }
EGLAPI void *eglGetCurrentDisplay(void) { return currentContext ? (void *)1 : 0; }
EGLAPI EGLBoolean eglWaitGL(void) { return 1; }
EGLAPI EGLBoolean eglWaitNative(EGLint) { return 1; }
EGLAPI EGLBoolean eglSwapBuffers(void *, void *p)
{
    Surface *s = (Surface *)p;
    if (!s || !s->px) return 0;
    HDC d = GetDC(s->wnd);
    BOOL done = BitBlt(d, 0, 0, s->w, s->h, s->dc, 0, 0, SRCCOPY);
    ReleaseDC(s->wnd, d);
    return done ? 1 : 0;
}
EGLAPI void *eglGetProcAddress(const char *) { return 0; }
