// Host test for softgles.cpp: draws with Qt 5.1 Quick's shader shapes, checks pixels.
//   see tests/test_gl.sh
#include "../gl_names.h"
#include <cstdio>
#include <cstdlib>
typedef unsigned u32;
extern "C" {
void benchglSetTarget(void *, int, int);
u32 glCreateShader(u32); u32 glCreateProgram(void); void glShaderSource(u32, int, const char *const *, const int *);
void glAttachShader(u32, u32); void glBindAttribLocation(u32, u32, const char *); void glLinkProgram(u32); void glUseProgram(u32);
int glGetUniformLocation(u32, const char *); int glGetAttribLocation(u32, const char *);
void glUniform4f(int, float, float, float, float); void glUniform2f(int, float, float); void glUniform1f(int, float); void glUniform1i(int, int);
void glUniformMatrix4fv(int, int, unsigned char, const float *);
void glVertexAttribPointer(u32, int, u32, unsigned char, int, const void *); void glEnableVertexAttribArray(u32); void glDisableVertexAttribArray(u32);
void glDrawArrays(u32, int, int); void glDrawElements(u32, int, u32, const void *);
void glClear(u32); void glClearColor(float, float, float, float); void glEnable(u32); void glDisable(u32);
void glBlendFunc(u32, u32); void glScissor(int, int, int, int); void glDepthFunc(u32); void glViewport(int, int, int, int);
void glGenTextures(int, u32 *); void glBindTexture(u32, u32); void glTexParameteri(u32, u32, int); void glPixelStorei(u32, int);
void glTexImage2D(u32, int, int, int, int, int, u32, u32, const void *);
void glGenFramebuffers(int, u32 *); void glBindFramebuffer(u32, u32); void glFramebufferTexture2D(u32, u32, u32, u32, int);
void glStencilFunc(u32, int, u32); void glStencilOp(u32, u32, u32); void glColorMask(unsigned char, unsigned char, unsigned char, unsigned char);
}
static const int W = 32, H = 32; static u32 px[W * H]; static int bad;
static u32 at(int x, int y) { return px[y * W + x]; }
static void eq(const char *w, u32 g, u32 e, int tol = 0)
{
    for (int i = 0; i < 32; i += 8) if (std::abs(int(g >> i & 255) - int(e >> i & 255)) > tol) { std::printf("FAIL %s got %08x want %08x\n", w, g, e); ++bad; return; }
    std::printf("ok   %s\n", w);
}
static u32 program(const char *v, const char *f, const char *a0, const char *a1)
{
    u32 p = glCreateProgram(), s = glCreateShader(GL_VERTEX_SHADER), t = glCreateShader(GL_FRAGMENT_SHADER);
    glShaderSource(s, 1, &v, 0); glShaderSource(t, 1, &f, 0); glAttachShader(p, s); glAttachShader(p, t);
    if (a0) glBindAttribLocation(p, 0, a0);
    if (a1) glBindAttribLocation(p, 1, a1);
    glLinkProgram(p); glUseProgram(p);
    return p;
}
static const float M[16] = { 2.f / W, 0, 0, 0, 0, 2.f / H, 0, 0, 0, 0, 1, 0, -1, -1, 0, 1 }; // pixels -> clip
static void quad(float x0, float y0, float x1, float y1, float z = 0, float u1 = 1, float v1 = 1)
{
    static float v[20]; const float q[20] = { x0, y0, z, 0, 0, x1, y0, z, u1, 0, x0, y1, z, 0, v1, x1, y1, z, u1, v1 };
    for (int i = 0; i < 20; ++i) v[i] = q[i];
    glVertexAttribPointer(0, 3, GL_FLOAT, 0, 20, v); glVertexAttribPointer(1, 2, GL_FLOAT, 0, 20, v + 3);
    glEnableVertexAttribArray(0); glEnableVertexAttribArray(1); glDrawArrays(5, 0, 4);
}
int main()
{
    benchglSetTarget(px, W, H);
    glClearColor(0, 0, 0, 1); glClear((GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT)); eq("clear", at(5, 5), 0xff000000);

    const char *vFlat = "attribute highp vec4 vCoord; uniform highp mat4 matrix; void main() { gl_Position = matrix * vCoord; }";
    u32 flat = program(vFlat, "uniform lowp vec4 color; void main() { gl_FragColor = color; }", "vCoord", 0);
    int fm = glGetUniformLocation(flat, "matrix"), fc = glGetUniformLocation(flat, "color");
    glUniformMatrix4fv(fm, 1, 0, M); glUniform4f(fc, 1, 0, 0, 1); quad(4, 4, 12, 10);
    eq("flat inside", at(4, 4), 0xffff0000); eq("flat last", at(11, 9), 0xffff0000);
    eq("flat right edge excluded", at(12, 5), 0xff000000); eq("flat top edge excluded", at(5, 10), 0xff000000);

    glEnable(GL_BLEND); glBlendFunc(1, GL_ONE_MINUS_SRC_ALPHA); glUniform4f(fc, 0, 0, .5f, .5f); quad(4, 4, 12, 10);
    eq("premultiplied blend (no double hit on diagonal)", at(7, 7), 0xff7f0080, 2); eq("blend other half", at(11, 4), 0xff7f0080, 2);
    glDisable(GL_BLEND);

    glEnable(GL_SCISSOR_TEST); glScissor(0, 0, 6, 32); glUniform4f(fc, 0, 1, 0, 1); quad(4, 4, 12, 10); glDisable(GL_SCISSOR_TEST);
    eq("scissor in", at(5, 5), 0xff00ff00); eq("scissor out", at(6, 5), 0xff7f0080, 2);

    glEnable(GL_DEPTH_TEST); glDepthFunc(GL_LESS); glUniform4f(fc, 1, 1, 1, 1); quad(20, 20, 28, 28, -.5f);
    glUniform4f(fc, 1, 0, 0, 1); quad(20, 20, 28, 28, .5f); glDisable(GL_DEPTH_TEST); eq("depth test", at(22, 22), 0xffffffff);

    glEnable(GL_STENCIL_TEST); glStencilFunc(GL_ALWAYS, 1, 255); glStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE); glColorMask(0, 0, 0, 0);
    quad(0, 20, 4, 28);
    glColorMask(1, 1, 1, 1); glStencilFunc(GL_EQUAL, 1, 255); glStencilOp(GL_KEEP, GL_KEEP, GL_KEEP); glUniform4f(fc, 0, 0, 1, 1); quad(0, 20, 8, 28);
    glDisable(GL_STENCIL_TEST); eq("stencil in", at(2, 24), 0xff0000ff); eq("stencil out", at(6, 24), 0xff000000);

    u32 t[2]; glGenTextures(2, t); glBindTexture(GL_TEXTURE_2D, t[0]); glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    const unsigned char rgba[16] = { 255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255 };
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 2, 2, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
    const char *vTex = "uniform highp mat4 qt_Matrix; attribute highp vec4 qt_VertexPosition; attribute highp vec2 qt_VertexTexCoord; varying highp vec2 qt_TexCoord;";
    u32 tx = program(vTex, "varying highp vec2 qt_TexCoord; uniform sampler2D qt_Texture; uniform lowp float opacity; void main() { gl_FragColor = texture2D(qt_Texture, qt_TexCoord) * opacity; }", "qt_VertexPosition", "qt_VertexTexCoord");
    glUniformMatrix4fv(glGetUniformLocation(tx, "qt_Matrix"), 1, 0, M); glUniform1f(glGetUniformLocation(tx, "opacity"), 1);
    quad(16, 0, 20, 4); eq("tex 00", at(16, 0), 0xffff0000); eq("tex 10", at(19, 0), 0xff00ff00); eq("tex 01", at(16, 3), 0xff0000ff);
    glUniform1f(glGetUniformLocation(tx, "opacity"), .5f); quad(16, 0, 20, 4); eq("tex opacity", at(19, 3), 0x80808080, 1);

    glBindTexture(GL_TEXTURE_2D, t[1]); unsigned char al[64]; for (int i = 0; i < 64; ++i) al[i] = i % 8 < 4 ? 0 : 255;
    glTexImage2D(GL_TEXTURE_2D, 0, GL_ALPHA, 8, 8, 0, GL_ALPHA, GL_UNSIGNED_BYTE, al);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    u32 df = program("uniform highp mat4 matrix; uniform highp vec2 textureScale; attribute highp vec4 vCoord; attribute highp vec2 tCoord;",
        "uniform mediump sampler2D texture; uniform lowp vec4 color; uniform mediump float alphaMin; uniform mediump float alphaMax; void main() { gl_FragColor = color * smoothstep(alphaMin, alphaMax, texture2D(texture, sampleCoord).a); }", "vCoord", "tCoord");
    glUniformMatrix4fv(glGetUniformLocation(df, "matrix"), 1, 0, M); glUniform2f(glGetUniformLocation(df, "textureScale"), 1 / 8.f, 1 / 8.f);
    glUniform4f(glGetUniformLocation(df, "color"), 1, 1, 0, 1); glUniform1f(glGetUniformLocation(df, "alphaMin"), .4f); glUniform1f(glGetUniformLocation(df, "alphaMax"), .6f);
    quad(8, 12, 16, 20, 0, 8, 8); eq("distance field in", at(14, 15), 0xffffff00); eq("distance field out", at(9, 15), 0);

    u32 vc = program("attribute highp vec4 vertexCoord; attribute highp vec4 vertexColor; uniform highp mat4 matrix; uniform highp float opacity; varying lowp vec4 color;",
        "varying lowp vec4 color; void main() { gl_FragColor = color; }", "vertexCoord", "vertexColor");
    glUniformMatrix4fv(glGetUniformLocation(vc, "matrix"), 1, 0, M); glUniform1f(glGetUniformLocation(vc, "opacity"), 1);
    struct { float x, y; unsigned char c[4]; } g[4] = { { 0, 12, { 0, 0, 0, 255 } }, { 8, 12, { 0, 0, 0, 255 } }, { 0, 20, { 255, 0, 0, 255 } }, { 8, 20, { 255, 0, 0, 255 } } };
    glVertexAttribPointer(0, 2, GL_FLOAT, 0, 12, g); glVertexAttribPointer(1, 4, GL_UNSIGNED_BYTE, 1, 12, g[0].c);
    unsigned short ix[6] = { 0, 1, 2, 2, 1, 3 }; glDrawElements(4, 6, GL_UNSIGNED_SHORT, ix);
    eq("gradient low", at(3, 12), 0xff100000, 2); eq("gradient high", at(3, 19), 0xffef0000, 2);

    u32 fb; glGenFramebuffers(1, &fb); u32 rt; glGenTextures(1, &rt); glBindTexture(GL_TEXTURE_2D, rt);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 4, 4, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0); glBindFramebuffer(GL_FRAMEBUFFER, fb);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, rt, 0);
    glClearColor(0, 1, 1, 1); glClear(GL_COLOR_BUFFER_BIT); glBindFramebuffer(GL_FRAMEBUFFER, 0); glUseProgram(tx);
    glUniform1f(glGetUniformLocation(tx, "opacity"), 1);
    quad(28, 0, 32, 4); eq("render to texture", at(30, 2), 0xff00ffff);

    // Qt's antialiased rectangle: outer vertices fade to transparent over one pixel.
    u32 aa = program("uniform highp vec2 pixelSize; uniform highp mat4 matrix; uniform lowp float opacity; attribute highp vec4 vertex; attribute lowp vec4 vertexColor; attribute highp vec2 vertexOffset; varying lowp vec4 color;",
        "varying lowp vec4 color; void main() { gl_FragColor = color; }", "vertex", "vertexColor");
    eq("auto attribute location", glGetAttribLocation(aa, "vertexOffset"), 2);
    std::printf(bad ? "%d FAILED\n" : "all passed\n", bad);
    return bad != 0;
}
