// Runs gl_checks.h inside the WinCE VM through the real EGL path, then animates a
// custom shader and times it. Log: \Temp\gltest.log
#include <windows.h>
#include "gl_checks.h"
extern "C" {
void *eglGetDisplay(HDC); U eglInitialize(void *, int *, int *); U eglChooseConfig(void *, const int *, void **, int, int *);
void *eglCreateWindowSurface(void *, void *, HWND, const int *); void *eglCreateContext(void *, void *, void *, const int *);
U eglMakeCurrent(void *, void *, void *, void *); U eglSwapBuffers(void *, void *); int eglGetError(void);
U eglDestroySurface(void *, void *); U eglDestroyContext(void *, void *); U eglGetConfigAttrib(void *, void *, int, int *);
}
int WINAPI WinMain(HINSTANCE inst, HINSTANCE, LPWSTR, int)
{
    FILE *f = fopen("\\Temp\\gltest.log", "w");
    WNDCLASS wc; memset(&wc, 0, sizeof wc); wc.lpfnWndProc = DefWindowProc; wc.hInstance = inst; wc.lpszClassName = L"gltest"; RegisterClass(&wc);
    int W = GetSystemMetrics(SM_CXSCREEN), H = GetSystemMetrics(SM_CYSCREEN), n = 0, bad = 0;
    HWND w = CreateWindowEx(WS_EX_TOPMOST, L"gltest", L"gltest", WS_POPUP | WS_VISIBLE, 0, 0, W, H, 0, 0, inst, 0);
    void *d = eglGetDisplay(0); if (!eglInitialize(d, 0, 0)) { fprintf(f, "eglInitialize failed\n"); fclose(f); return 1; }
    static const int want[2][9] = { { EGL_RED_SIZE, 5, EGL_GREEN_SIZE, 6, EGL_BLUE_SIZE, 5, EGL_BUFFER_SIZE, 16, EGL_NONE },
        { EGL_RED_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_RENDERABLE_TYPE, 4, EGL_STENCIL_SIZE, 8, EGL_NONE } };
    static const int es2[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    for (int pass = 0; pass < 2; ++pass) {
        void *cfg[4] = { 0 }; int bits = 0, k; eglChooseConfig(d, want[pass], cfg, 4, &n);
        void *c = 0; for (k = 0; k < n; ++k) { eglGetConfigAttrib(d, cfg[k], EGL_BUFFER_SIZE, &bits); if (bits == (pass ?
            32 : 16)) { c = cfg[k]; break; } }
        void *s = eglCreateWindowSurface(d, c, w, 0), *x = eglCreateContext(d, c, 0, es2);
        U cur = eglMakeCurrent(d, s, s, x); fprintf(f, "== %d bpp surface %dx%d, makeCurrent %u\n", bits, W, H, cur);
        if (!cur) { ++bad; continue; }
        failed = total = 0; bad += glChecks(f, W, H);
        static const float quad[8] = { -1, -1, 1, -1, -1, 1, 1, 1 };
        glBindBuffer(GL_ARRAY_BUFFER, 0); glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, quad); glEnableVertexAttribArray(0);
        U g = program("precision highp float; varying highp vec2 t; uniform float k; void main() { vec2 p = (t - .5) * 8.; float v = 0.;"
                      "for (int i = 1; i < 6; ++i) { p += vec2(sin(p.y + k), cos(p.x - k)) / float(i); v += sin(length(p) + k); }"
                      "gl_FragColor = vec4(.5 + .5 * cos(v + vec3(0., 2., 4.)), 1.); }");
        int u = glGetUniformLocation(g, "k"); DWORD t0 = GetTickCount(); const int N = 120;
        for (int i = 0; i < N; ++i) { glUniform1f(u, i * .05f); glDrawArrays(5, 0, 4); eglSwapBuffers(d, s); }
        fprintf(f, "%.1f ms per full-screen frame, GL error %x, EGL error %x\n", (GetTickCount() - t0) / (double)N, glGetError(), eglGetError()); fflush(f);
        if (pass) Sleep(15000);
        eglMakeCurrent(d, 0, 0, 0); eglDestroyContext(d, x); eglDestroySurface(d, s);
    }
    fprintf(f, "TOTAL FAILED %d\n", bad); fclose(f); DestroyWindow(w);
    return bad;
}
