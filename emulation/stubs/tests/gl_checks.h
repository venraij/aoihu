// Behavioural checks for the bench GL driver. Runs the same on the laptop
// (test_glremote.cpp) and inside the VM (gltest.cpp). Returns the failure count.
#ifndef GL_CHECKS_H
#define GL_CHECKS_H
#include "../gl_names.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stddef.h>

typedef unsigned int U; typedef unsigned char B;
extern "C" {
void glActiveTexture(U); void glAttachShader(U, U); void glBindAttribLocation(U, U, const char *); void glBindBuffer(U, U);
void glBindFramebuffer(U, U); void glBindTexture(U, U); void glBufferData(U, ptrdiff_t, const void *, U); U glCheckFramebufferStatus(U);
void glClear(U); void glClearColor(float, float, float, float); void glCompileShader(U); U glCreateProgram(void); U glCreateShader(U);
void glDisable(U); void glDisableVertexAttribArray(U); void glDrawArrays(U, int, int); void glDrawElements(U, int, U, const void *);
void glEnable(U); void glEnableVertexAttribArray(U); void glFramebufferTexture2D(U, U, U, U, int); void glGenBuffers(int, U *);
void glGenFramebuffers(int, U *); void glGenTextures(int, U *); U glGetError(void); void glGetIntegerv(U, int *);
void glGetProgramiv(U, U, int *); void glGetShaderInfoLog(U, int, int *, char *); void glGetShaderiv(U, U, int *);
const B *glGetString(U); int glGetUniformLocation(U, const char *); void glGetUniformfv(U, int, float *); void glLinkProgram(U);
void glReadPixels(int, int, int, int, U, U, void *); void glShaderSource(U, int, const char *const *, const int *);
void glTexImage2D(U, int, int, int, int, int, U, U, const void *); void glTexParameteri(U, U, int); void glUniform1f(int, float);
void glUniform1i(int, int); void glUniform4f(int, float, float, float, float); void glUseProgram(U);
void glVertexAttribPointer(U, int, U, B, int, const void *); void glViewport(int, int, int, int);
void glGetShaderPrecisionFormat(U, U, int *, int *);
}
static FILE *out; static int failed, total; static int rogueProfile;
static void check(const char *w, bool ok, const char *extra = "")
{ ++total; if (!ok) ++failed; fprintf(out, "%s %s %s\n", ok ? "ok  " : "FAIL", w, extra); fflush(out); }
static void px(const char *w, int x, int y, int r, int g, int b, int tol = 9) // 565 surfaces round by up to 8
{
    B p[4] = { 0, 0, 0, 0 }; char s[80]; glReadPixels(x, y, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, p);
    sprintf(s, "got %d,%d,%d want %d,%d,%d", p[0], p[1], p[2], r, g, b);
    check(w, abs(p[0] - r) <= tol && abs(p[1] - g) <= tol && abs(p[2] - b) <= tol, s);
}
static U compile(U type, const char *src, int *ok) { U s = glCreateShader(type); glShaderSource(s, 1, &src, 0); glCompileShader(s); glGetShaderiv(s, GL_COMPILE_STATUS, ok); return s; }
static U program(const char *fs)
{
    const char *vs = "attribute highp vec2 p; varying highp vec2 t; void main() { t = p * .5 + .5; gl_Position = vec4(p, 0., 1.); }";
    int a, b, l; U g = glCreateProgram(); glAttachShader(g, compile(GL_VERTEX_SHADER, vs, &a));
    glAttachShader(g, compile(GL_FRAGMENT_SHADER, fs, &b));
    glBindAttribLocation(g, 0, "p"); glLinkProgram(g); glGetProgramiv(g, GL_LINK_STATUS, &l); check("compile and link", a && b && l);
    glUseProgram(g); return g;
}
static int glChecks(FILE *f, int W, int H)
{
    out = f; int v[4] = { 0, 0, 0, 0 }; char s[400];
    fprintf(out, "%s | %s | %s\n", glGetString(GL_VENDOR), glGetString(GL_RENDERER), glGetString(GL_VERSION));
    glGetIntegerv(GL_MAX_TEXTURE_SIZE, v); check("max texture size 8192", v[0] == 8192);
    glGetIntegerv(GL_MAX_VARYING_VECTORS, v); check("max varying vectors 15", v[0] == 15);
    v[2] = 77; glGetIntegerv(GL_MAX_VIEWPORT_DIMS, v); check("viewport dims fills exactly two", v[0] == 8192 && v[1] == 8192 && v[2] == 77);
    glViewport(0, 0, W, H); glGetIntegerv(GL_VIEWPORT, v); check("viewport round trip", v[2] == W && v[3] == H);
    int range[2], bits; glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_HIGH_FLOAT, range, &bits);
    check("fragment highp is 32-bit float", bits == 23);
    if (rogueProfile) {
        char ps[80];
        glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_MEDIUM_FLOAT, range, &bits);
        sprintf(ps, "got %d..%d bits %d", range[0], range[1], bits);
        check("rogue: fragment mediump is fp16", range[0] == 15 && range[1] == 15 && bits == 10, ps);
        glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_LOW_FLOAT, range, &bits);
        sprintf(ps, "got %d..%d bits %d", range[0], range[1], bits);
        check("rogue: fragment lowp is fp16 like mediump", range[0] == 15 && range[1] == 15 && bits == 10, ps);
    }
    check("no error so far", glGetError() == 0);

    static const float quad[8] = { -1, -1, 1, -1, -1, 1, 1, 1 };
    glClearColor(1, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT); px("clear", W / 2, H / 2, 255, 0, 0);

    // A shader no table could anticipate: loops, branches, functions, derivatives.
    program("#extension GL_OES_standard_derivatives : enable\nprecision highp float; varying highp vec2 t;"
            "float f(float x) { float a = 0.; for (int i = 0; i < 4; ++i) a += x * .25; return a; }"
            "void main() { float w = fwidth(t.x); if (w <= 0.) gl_FragColor = vec4(1.); else gl_FragColor = vec4(f(t.x), t.y > .5 ? 1. : 0., mod(floor(t.x * 4.), 2.), 1.); }");
    glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, quad); glEnableVertexAttribArray(0); glDrawArrays(5, 0, 4);
    px("custom shader, lower left", W / 8, H / 4, 32, 0, 0); px("custom shader, upper right", W * 7 / 8, H * 3 / 4, 223, 255, 255);

    int ok, n = 0; char log[300] = "";
    U bad = compile(GL_FRAGMENT_SHADER, "void main() { gl_FragColor = nonsense; }", &ok); glGetShaderInfoLog(bad, 300, &n, log);
    log[strcspn(log, "\n")] = 0; sprintf(s, "[%.200s]", log); check("broken shader is rejected with a log", !ok && n > 0 && strstr(log, "nonsense"), s);
    compile(GL_FRAGMENT_SHADER, "#version 300 es\nprecision highp float; out vec4 c; void main() { c = vec4(1.); }", &ok);
    check("GLSL ES 3.00 is rejected", !ok);
    compile(GL_FRAGMENT_SHADER, "varying float x; void main() { gl_FragColor = vec4(x); }", &ok); check("missing float precision is rejected", !ok);

    U u = program("uniform lowp vec4 c; void main() { gl_FragColor = c; }"); int c = glGetUniformLocation(u, "c"); float back[5] = { 0, 0, 0, 0, 7 };
    glUniform4f(c, 0, 1, 0, 1); glGetUniformfv(u, c, back); check("uniform read back, four values only", back[1] == 1 && back[3] == 1 && back[4] == 7);
    static const B i8[6] = { 0, 1, 2, 2, 1, 3 }; glDrawElements(4, 6, GL_UNSIGNED_BYTE, i8); px("client arrays + client indices", 3, 3, 0, 255, 0);
    U b[2]; glGenBuffers(2, b); glBindBuffer(GL_ARRAY_BUFFER, b[0]); glBufferData(GL_ARRAY_BUFFER, sizeof quad, quad, GL_STATIC_DRAW);
    glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, 0);
    static const unsigned short i16[7] = { 9, 0, 1, 2, 2, 1, 3 }; glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, b[1]);
    glBufferData(GL_ELEMENT_ARRAY_BUFFER, sizeof i16, i16, GL_STATIC_DRAW);
    glUniform4f(c, 0, 0, 1, 1); glDrawElements(4, 6, GL_UNSIGNED_SHORT, (void *)2);
    px("buffer objects with an index offset", W - 3, H - 3, 0, 0, 255);
    glBindBuffer(GL_ARRAY_BUFFER, 0); glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, quad); glUniform4f(c, 1, 1, 0, 1);
    glDrawElements(4, 6, GL_UNSIGNED_SHORT, (void *)2);
    px("client arrays + buffered indices", 3, H - 3, 255, 255, 0); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0);

    // 1536x1536 RGBA is 9 MB, more than one command block.
    const int T = 1536; B *img = (B *)malloc(T * T * 4); U t[2];
    for (int i = 0; i < T * T; ++i) { img[i * 4] = i / T < T / 2 ? 0 : 255; img[i * 4 + 1] = i % T < T / 2 ? 0 : 255; img[i * 4 + 2] = 0; img[i * 4 + 3] = 255; }
    glGenTextures(2, t); glBindTexture(GL_TEXTURE_2D, t[0]); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, T, T, 0, GL_RGBA, GL_UNSIGNED_BYTE, img); free(img);
    U g = program("uniform sampler2D s; varying highp vec2 t; void main() { gl_FragColor = texture2D(s, t); }"); glUniform1i(glGetUniformLocation(g, "s"), 0);
    glDrawArrays(5, 0, 4); px("9 MB texture, first rows", W - 3, 3, 0, 255, 0); px("9 MB texture, last rows", 3, H - 3, 255, 0, 0);

    U fb; glGenFramebuffers(1, &fb); glBindTexture(GL_TEXTURE_2D, t[1]); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 16, 16, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
    glBindFramebuffer(GL_FRAMEBUFFER, fb); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t[1], 0);
    check("framebuffer complete", glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE);
    glViewport(0, 0, 16, 16); glClearColor(0, 1, 1, 1); glClear(GL_COLOR_BUFFER_BIT); glBindFramebuffer(GL_FRAMEBUFFER, 0); glViewport(0, 0, W, H);
    glDrawArrays(5, 0, 4); px("render to texture", W / 2, H / 2, 0, 255, 255);

    check("no unexpected GL error", glGetError() == 0);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 8193, 1, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
    check("texture above the PowerVR limit is refused", glGetError() == GL_INVALID_VALUE);
    glEnable(0x1234); check("bad enum is reported", glGetError() == GL_INVALID_ENUM);
    fprintf(out, "%d of %d checks failed\n", failed, total); fflush(out);
    return failed;
}
#endif
