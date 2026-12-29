// libGLESv2 for the WinCE bench: forwards every call to glhost on the laptop,
// which runs it on a real GPU. Bench only: never deploy to a car.
// C++03 (VS2008); also builds on Linux for tests/test_glremote.cpp.
#include "client.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static u8 *base;
static volatile GlrControl *ctl;
static u32 used;
static bool dead;
static Context *sent; // context the host currently has bound
static struct { u8 *d; u32 n; } *elems; // CPU copies of element buffers, by name
static u32 nelems;

void glrLog(const char *a, const char *b)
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

static bool wait(volatile unsigned *p, unsigned v, u32 ms)
{
    int spin = 0;
    for (u32 t0 = glrTicks(); *p != v;) {
        if (++spin < 2000) continue;
        glrSleep(1);
        if (glrTicks() - t0 > ms) return false;
    }
    glrBarrier();
    return true;
}

bool glrConnect()
{
    if (base || dead) return base && !dead;
    base = (u8 *)glrAlloc(GLR_PAGES * GLR_PAGE);
    if (!base) { dead = true; glrLog("cannot allocate the shared block", 0); return false; }
    u32 nonce = glrTicks() * 2654435761u | 1;
    memset(base, 0, sizeof(GlrControl));
    for (u32 i = 0; i < GLR_PAGES; ++i) {
        GlrTag *t = (GlrTag *)(base + i * GLR_PAGE);
        t->magic1 = GLR_MAGIC1; t->nonce = nonce; t->index = i; t->total = GLR_PAGES;
        glrBarrier(); t->magic0 = GLR_MAGIC0;
    }
    ctl = (volatile GlrControl *)base;
    if (!wait(&ctl->ack, nonce, 15000)) {
        dead = true; glrLog("glhost is not answering: start it with emulation/bench.py up", 0);
        return false;
    }
    return true;
}
void glrFlush()
{
    if (!used || dead) { used = 0; return; }
    ctl->cmdBytes = used; glrBarrier();
    unsigned seq = ctl->cmdSeq + 1;
    ctl->cmdSeq = seq; used = 0;
    if (!wait(&ctl->doneSeq, seq, 20000)) { dead = true; glrLog("glhost stopped answering", 0); }
}
void glrBye() { if (base && !dead) { glrFlush(); ctl->bye = 1; } }

const u32 *glrReply() { return (const u32 *)(base + GLR_PAGE + GLR_CMD); }
static u8 *reserve(u32 op, u32 bytes)
{
    static u32 sink[64];
    bytes = (bytes + 3) & ~3u;
    if (dead || !base || bytes + 8 > GLR_CMD) {
        if (bytes + 8 > GLR_CMD) glrLog("command too large, dropped", 0);
        return bytes <= sizeof sink ? (u8 *)sink : 0;
    }
    if (used + bytes + 8 > GLR_CMD) glrFlush();
    u32 *p = (u32 *)(base + GLR_PAGE + used);
    p[0] = op; p[1] = bytes; used += bytes + 8;
    return (u8 *)(p + 2);
}
static void bind(Context *c)
{
    if (c == sent) return;
    sent = c;
    u32 *p = (u32 *)reserve(OP_MakeCurrent, 20);
    p[0] = c ? c->id : 0; p[1] = c ? c->surface : 0; p[2] = c ? c->w : 0; p[3] = c ? c->h : 0; p[4] = c ? c->bits : 0;
}
void glrForget(Context *c) { if (!c || sent == c) sent = 0; }

Call::Call(u32 op, u32 bytes) { glrLock(); if (op < OP_CreateContext || op > OP_DestroySurface) bind(glrCurrent()); w = (u32 *)reserve(op, bytes); }
Call::~Call() { glrUnlock(); }
const u32 *Call::sync() { static u32 zero[256]; glrFlush(); return dead || !base ? zero : glrReply(); }

#include "client_auto.inc"

static Context &cx() { static Context none; Context *c = glrCurrent(); return c ? *c : none; }
static void fail(GLenum e) { if (!cx().error) cx().error = e; }

GL GLenum glGetError(void)
{
    GLenum e = cx().error;
    if (e) { cx().error = 0; return e; }
    Call c(OP_glGetError, 0); return c.sync()[0];
}
GL void glFlush(void) { Call c(OP_glFlush, 0); }

// ---- names and strings ------------------------------------------------------
#define GEN(name) GL void name(GLsizei n, GLuint *o) { if (n < 0 || n > 4096) { fail(GL_INVALID_VALUE); return; } Call c(OP_##name, 4); c.u(n); memcpy(o, c.sync(), n * 4); }
GEN(glGenBuffers) GEN(glGenFramebuffers) GEN(glGenRenderbuffers) GEN(glGenTextures)
#define DEL(name) GL void name(GLsizei n, const GLuint *o) { if (n < 0 || n > 4096) { fail(GL_INVALID_VALUE); return; } Call c(OP_##name, 4 + n * 4); c.u(n); c.data(o, n * 4); }
DEL(glDeleteFramebuffers) DEL(glDeleteRenderbuffers) DEL(glDeleteTextures)
GL void glDeleteBuffers(GLsizei n, const GLuint *o)
{
    if (n < 0 || n > 4096) { fail(GL_INVALID_VALUE); return; }
    Context &x = cx();
    for (int i = 0; i < n; ++i) {
        if (o[i] && o[i] < nelems) { free(elems[o[i]].d); elems[o[i]].d = 0; elems[o[i]].n = 0; }
        if (x.arrayBuf == o[i]) x.arrayBuf = 0;
        if (x.elemBuf == o[i]) x.elemBuf = 0;
        for (int k = 0; k < 16; ++k) if (x.at[k].buf == o[i] && o[i]) { x.at[k].buf = 0; x.at[k].ptr = 0; }
    }
    Call c(OP_glDeleteBuffers, 4 + n * 4); c.u(n); c.data(o, n * 4);
}
GL void glBindAttribLocation(GLuint p, GLuint i, const char *s) { u32 n = (u32)strlen(s) + 1; Call c(OP_glBindAttribLocation, 8 + n); c.u(p); c.u(i); c.data(s, n); }
GL GLint glGetAttribLocation(GLuint p, const char *s) { u32 n = (u32)strlen(s) + 1; Call c(OP_glGetAttribLocation, 4 + n); c.u(p); c.data(s, n); return (GLint)c.sync()[0]; }
GL GLint glGetUniformLocation(GLuint p, const char *s) { u32 n = (u32)strlen(s) + 1; Call c(OP_glGetUniformLocation, 4 + n); c.u(p); c.data(s, n); return (GLint)c.sync()[0]; }
GL void glShaderSource(GLuint s, GLsizei n, const char *const *src, const GLint *len)
{
    u32 tot = 1; int i;
    for (i = 0; i < n; ++i) tot += len && len[i] >= 0 ? (u32)len[i] : (u32)strlen(src[i]);
    Call c(OP_glShaderSource, 4 + tot); c.u(s);
    char *o = (char *)c.w;
    if (!o) return;
    for (i = 0; i < n; ++i) { u32 l = len && len[i] >= 0 ? (u32)len[i] : (u32)strlen(src[i]); memcpy(o, src[i], l); o += l; }
    *o = 0;
}
// Values every PowerVR Series 6 report on opengles.gpuinfo.org agrees on; the
// IHU's own strings are not in its logs. Extensions: the part of the 44 common
// ones that glhost can honour without extra entry points.
GL const u8 *glGetString(GLenum n)
{
    const char *s = 0;
    switch (n) {
    case GL_VENDOR: s = "Imagination Technologies"; break;
    case GL_RENDERER: s = "PowerVR Rogue G6400"; break;
    case GL_VERSION: s = "OpenGL ES 2.0 build 1.3"; break;
    case GL_SHADING_LANGUAGE_VERSION: s = "OpenGL ES GLSL ES 1.00 build 1.3"; break;
    case GL_EXTENSIONS: s = "GL_EXT_blend_minmax GL_EXT_shader_texture_lod GL_EXT_texture_filter_anisotropic "
                     "GL_EXT_texture_format_BGRA8888 GL_EXT_texture_rg GL_IMG_read_format GL_IMG_texture_format_BGRA8888 "
                     "GL_IMG_texture_npot GL_OES_compressed_ETC1_RGB8_texture GL_OES_depth24 GL_OES_depth_texture "
                     "GL_OES_element_index_uint GL_OES_fragment_precision_high GL_OES_packed_depth_stencil "
                     "GL_OES_required_internalformat GL_OES_rgb8_rgba8 GL_OES_standard_derivatives GL_OES_texture_float "
                     "GL_OES_texture_half_float GL_OES_texture_npot GL_OES_vertex_half_float"; break;
    default: fail(GL_INVALID_ENUM);
    }
    return (const u8 *)s;
}

// ---- queries: reply is { count, values... } -----------------------------------
static void get(Call &c, void *o, u32 unit) { const u32 *r = c.sync(); if (r[0] <= 256) memcpy(o, r + 1, r[0] * unit); }
GL void glGetIntegerv(GLenum n, GLint *o)
{
    if (n == GL_ARRAY_BUFFER_BINDING) { *o = cx().arrayBuf; return; }
    Call c(OP_glGetIntegerv, 4); c.u(n); get(c, o, 4);
}
GL void glGetFloatv(GLenum n, GLfloat *o) { Call c(OP_glGetFloatv, 4); c.u(n); get(c, o, 4); }
GL void glGetBooleanv(GLenum n, GLboolean *o) { Call c(OP_glGetBooleanv, 4); c.u(n); get(c, o, 1); }
#define GET1(name, T) GL void name(GLuint a, GLenum n, T *o) { Call c(OP_##name, 8); c.u(a); c.u(n); get(c, o, 4); }
GET1(glGetBufferParameteriv, GLint) GET1(glGetProgramiv, GLint) GET1(glGetRenderbufferParameteriv, GLint) GET1(glGetShaderiv, GLint)
GET1(glGetTexParameteriv, GLint) GET1(glGetTexParameterfv, GLfloat) GET1(glGetUniformiv, GLint) GET1(glGetUniformfv, GLfloat)
GET1(glGetVertexAttribfv, GLfloat)
GL void glGetVertexAttribiv(GLuint i, GLenum n, GLint *o)
{
    if (i < 16) {
        const Attr &a = cx().at[i];
        switch (n) {
        case GL_VERTEX_ATTRIB_ARRAY_ENABLED: *o = a.on; return; case GL_VERTEX_ATTRIB_ARRAY_SIZE: *o = a.size; return;
        case GL_VERTEX_ATTRIB_ARRAY_STRIDE: *o = a.stride; return;
        case GL_VERTEX_ATTRIB_ARRAY_TYPE: *o = a.type; return; case GL_VERTEX_ATTRIB_ARRAY_NORMALIZED: *o = a.norm; return;
        case GL_VERTEX_ATTRIB_ARRAY_BUFFER_BINDING: *o = a.buf; return;
        }
    }
    Call c(OP_glGetVertexAttribiv, 8); c.u(i); c.u(n); get(c, o, 4);
}
GL void glGetVertexAttribPointerv(GLuint i, GLenum, void **o) { *o = i < 16 ? (void *)cx().at[i].ptr : 0; }
GL void glGetFramebufferAttachmentParameteriv(GLenum t, GLenum a, GLenum n, GLint *o)
{ Call c(OP_glGetFramebufferAttachmentParameteriv, 12); c.u(t); c.u(a); c.u(n); get(c, o, 4); }
GL void glGetShaderPrecisionFormat(GLenum s, GLenum p, GLint *r, GLint *b)
{ Call c(OP_glGetShaderPrecisionFormat, 8); c.u(s); c.u(p); const u32 *v = c.sync(); r[0] = v[0]; r[1] = v[1]; *b = v[2]; }
static void text(u32 op, GLuint s, GLsizei n, GLsizei *l, char *o)
{
    if (n < 0) { fail(GL_INVALID_VALUE); return; }
    if (n > 65536) n = 65536;
    Call c(op, 8); c.u(s); c.u(n); const u32 *r = c.sync();
    if (l) *l = r[0];
    if (n && o) { u32 k = r[0] < (u32)n ? r[0] : n - 1; memcpy(o, r + 1, k); o[k] = 0; }
}
GL void glGetShaderInfoLog(GLuint s, GLsizei n, GLsizei *l, char *o) { text(OP_glGetShaderInfoLog, s, n, l, o); }
GL void glGetProgramInfoLog(GLuint s, GLsizei n, GLsizei *l, char *o) { text(OP_glGetProgramInfoLog, s, n, l, o); }
GL void glGetShaderSource(GLuint s, GLsizei n, GLsizei *l, char *o) { text(OP_glGetShaderSource, s, n, l, o); }
static void active(u32 op, GLuint p, GLuint i, GLsizei n, GLsizei *l, GLint *s, GLenum *t, char *o)
{
    if (n < 0) { fail(GL_INVALID_VALUE); return; }
    if (n > 4096) n = 4096;
    Call c(op, 12); c.u(p); c.u(i); c.u(n); const u32 *r = c.sync();
    if (l) *l = r[0];
    *s = r[1]; *t = r[2];
    if (n && o) { u32 k = r[0] < (u32)n ? r[0] : n - 1; memcpy(o, r + 3, k); o[k] = 0; }
}
GL void glGetActiveAttrib(GLuint p, GLuint i, GLsizei n, GLsizei *l, GLint *s, GLenum *t, char *o) { active(OP_glGetActiveAttrib, p, i, n, l, s, t, o); }
GL void glGetActiveUniform(GLuint p, GLuint i, GLsizei n, GLsizei *l, GLint *s, GLenum *t, char *o) { active(OP_glGetActiveUniform, p, i, n, l, s, t, o); }
GL void glGetAttachedShaders(GLuint p, GLsizei n, GLsizei *k, GLuint *o)
{ Call c(OP_glGetAttachedShaders, 8); c.u(p); c.u(n > 64 ? 64 : n); const u32 *r = c.sync(); if (k) *k = r[0]; if (r[0] <= 64) memcpy(o, r + 1, r[0] * 4); }

// ---- uniforms and attributes --------------------------------------------------
#define UV(name, k) GL void name(GLint l, GLsizei n, const GLvoid *v) { if (n < 0) { fail(GL_INVALID_VALUE); return; } Call c(OP_##name, 8 + n * k * 4); c.u(l); c.u(n); c.data(v, n * k * 4); }
UV(glUniform1fv, 1) UV(glUniform2fv, 2) UV(glUniform3fv, 3) UV(glUniform4fv, 4)
UV(glUniform1iv, 1) UV(glUniform2iv, 2) UV(glUniform3iv, 3) UV(glUniform4iv, 4)
#define UM(name, k) GL void name(GLint l, GLsizei n, GLboolean t, const GLfloat *v) { if (n < 0) { fail(GL_INVALID_VALUE); return; } Call c(OP_##name, 12 + n * k * 4); c.u(l); c.u(n); c.u(t); c.data(v, n * k * 4); }
UM(glUniformMatrix2fv, 4) UM(glUniformMatrix3fv, 9) UM(glUniformMatrix4fv, 16)
#define AV(name, k) GL void name(GLuint i, const GLfloat *v) { Call c(OP_##name, 4 + k * 4); c.u(i); c.data(v, k * 4); }
AV(glVertexAttrib1fv, 1) AV(glVertexAttrib2fv, 2) AV(glVertexAttrib3fv, 3) AV(glVertexAttrib4fv, 4)
#define TP(name, T) GL void name(GLenum t, GLenum n, const T *v) { Call c(OP_##name, 12); c.u(t); c.u(n); c.data(v, 4); }
TP(glTexParameterfv, GLfloat) TP(glTexParameteriv, GLint)

GL void glEnableVertexAttribArray(GLuint i) { if (i < 16) cx().at[i].on = true; Call c(OP_glEnableVertexAttribArray, 4); c.u(i); }
GL void glDisableVertexAttribArray(GLuint i) { if (i < 16) cx().at[i].on = false; Call c(OP_glDisableVertexAttribArray, 4); c.u(i); }
GL void glVertexAttribPointer(GLuint i, GLint n, GLenum t, GLboolean norm, GLsizei stride, const void *p)
{
    if (i >= 16 || n < 1 || n > 4 || stride < 0) { fail(GL_INVALID_VALUE); return; }
    Attr &a = cx().at[i];
    a.size = n; a.type = t; a.norm = norm != 0; a.stride = stride; a.ptr = (const u8 *)p; a.buf = cx().arrayBuf;
    if (!a.buf) return; // sent with each draw
    Call c(OP_glVertexAttribPointer, 24); c.u(i); c.u(n); c.u(t); c.u(norm); c.u(stride); c.u((u32)(size_t)p);
}

// ---- buffers --------------------------------------------------------------------
GL void glBindBuffer(GLenum t, GLuint b)
{
    if (t == GL_ARRAY_BUFFER) cx().arrayBuf = b; else if (t == GL_ELEMENT_ARRAY_BUFFER) cx().elemBuf = b;
    Call c(OP_glBindBuffer, 8); c.u(t); c.u(b);
}
enum { CHUNK = 4 << 20 };
GL void glBufferSubData(GLenum t, GLsizeiptr o, GLsizeiptr n, const void *p)
{
    if (o < 0 || n < 0) { fail(GL_INVALID_VALUE); return; }
    u32 e = cx().elemBuf;
    if (t == GL_ELEMENT_ARRAY_BUFFER && e < nelems && elems[e].d && (u32)(o + n) <= elems[e].n) memcpy(elems[e].d + o, p, n);
    for (GLsizeiptr i = 0; i < n; i += CHUNK) {
        u32 k = n - i < CHUNK ? (u32)(n - i) : (u32)CHUNK;
        Call c(OP_glBufferSubData, 12 + k); c.u(t); c.u((u32)(o + i)); c.u(k); c.data((const u8 *)p + i, k);
    }
}
GL void glBufferData(GLenum t, GLsizeiptr n, const void *p, GLenum usage)
{
    if (n < 0) { fail(GL_INVALID_VALUE); return; }
    u32 e = cx().elemBuf;
    if (t == GL_ELEMENT_ARRAY_BUFFER && e) {
        if (e >= nelems) {
            u32 m = e + 256; void *q = realloc(elems, m * sizeof *elems);
            if (!q) { fail(GL_OUT_OF_MEMORY); return; }
            *(void **)&elems = q; memset(elems + nelems, 0, (m - nelems) * sizeof *elems); nelems = m;
        }
        free(elems[e].d); elems[e].d = (u8 *)calloc(n ? n : 1, 1); elems[e].n = elems[e].d ? (u32)n : 0;
        if (p && elems[e].d) memcpy(elems[e].d, p, n);
    }
    bool inl = p && n <= CHUNK;
    { Call c(OP_glBufferData, 16 + (inl ? (u32)n : 0)); c.u(t); c.u((u32)n); c.u(usage); c.u(inl); if (inl) c.data(p, (u32)n); }
    if (p && !inl) glBufferSubData(t, 0, n, p);
}

// ---- drawing ----------------------------------------------------------------------
static u32 typeSize(GLenum t) { return t == GL_BYTE || t == GL_UNSIGNED_BYTE ? 1 : t == GL_SHORT || t == GL_UNSIGNED_SHORT || t == GL_HALF_FLOAT_OES ? 2 : 4; }
static u32 indexAt(const u8 *p, GLenum t, u32 i) { return t == GL_UNSIGNED_BYTE ? p[i] : t == GL_UNSIGNED_SHORT ? ((const u16 *)p)[i] : ((const u32 *)p)[i]; }
static bool clientArrays() { for (int i = 0; i < 16; ++i) if (cx().at[i].on && !cx().at[i].buf) return true; return false; }
static void drawClient(GLenum mode, u32 first, u32 count, GLenum type, const u8 *idx, u32 idxBytes, u32 verts)
{
    Context &x = cx(); u32 n = 0, bytes = 24 + ((idxBytes + 3) & ~3u), len[16]; int i;
    for (i = 0; i < 16; ++i) {
        const Attr &a = x.at[i];
        if (!a.on || a.buf) continue;
        if (!a.ptr) { glrLog("draw with an enabled but unset vertex array, skipped", 0); return; }
        u32 es = typeSize(a.type) * a.size, st = a.stride ? a.stride : es;
        len[i] = verts ? st * (verts - 1) + es : 0; bytes += 24 + ((len[i] + 3) & ~3u); ++n;
    }
    Call c(OP_DrawClient, bytes);
    if (!c.w) return;
    c.u(mode); c.u(first); c.u(count); c.u(type); c.u(idxBytes); c.u(n);
    for (i = 0; i < 16; ++i) {
        const Attr &a = x.at[i];
        if (!a.on || a.buf) continue;
        u32 st = a.stride ? a.stride : typeSize(a.type) * a.size;
        c.u(i); c.u(a.size); c.u(a.type); c.u(a.norm); c.u(st); c.u(len[i]);
        c.data(a.ptr + (type ? 0 : (size_t)first * st), len[i]);
    }
    c.data(idx, idxBytes);
}
GL void glDrawArrays(GLenum m, GLint f, GLsizei n)
{
    if (n < 0 || f < 0) { fail(GL_INVALID_VALUE); return; }
    if (!n) return;
    if (clientArrays()) { drawClient(m, f, n, 0, 0, 0, n); return; }
    Call c(OP_glDrawArrays, 12); c.u(m); c.u(f); c.u(n);
}
GL void glDrawElements(GLenum m, GLsizei n, GLenum t, const void *p)
{
    if (n < 0) { fail(GL_INVALID_VALUE); return; }
    if (t != GL_UNSIGNED_BYTE && t != GL_UNSIGNED_SHORT && t != GL_UNSIGNED_INT) { fail(GL_INVALID_ENUM); return; }
    if (!n || dead) return;
    u32 e = cx().elemBuf; bool ca = clientArrays();
    if (e && !ca) { Call c(OP_glDrawElements, 16); c.u(m); c.u(n); c.u(t); c.u((u32)(size_t)p); return; }
    const u8 *ix = (const u8 *)p; u32 bytes = n * typeSize(t), top = 0;
    if (e) {
        if (e >= nelems || !elems[e].d || (size_t)p + bytes > elems[e].n) { fail(GL_INVALID_OPERATION); return; }
        ix = elems[e].d + (size_t)p;
    }
    if (ca) for (int i = 0; i < n; ++i) { u32 v = indexAt(ix, t, i); if (v > top) top = v; }
    drawClient(m, 0, n, t, ix, bytes, top + 1);
}

// ---- pixels -------------------------------------------------------------------------
static u32 pixelSize(GLenum f, GLenum t)
{
    if (t == GL_UNSIGNED_SHORT_5_6_5 || t == GL_UNSIGNED_SHORT_4_4_4_4 || t == GL_UNSIGNED_SHORT_5_5_5_1) return 2;
    if (t == GL_UNSIGNED_INT_24_8_OES) return 4;
    u32 n = f == GL_RGBA || f == GL_BGRA_EXT ? 4 : f == GL_RGB ? 3 : f == GL_LUMINANCE_ALPHA || f == GL_RG_EXT ? 2 : 1;
    return n * typeSize(t);
}
GL void glPixelStorei(GLenum n, GLint v)
{
    if (v != 1 && v != 2 && v != 4 && v != 8) { fail(GL_INVALID_VALUE); return; }
    if (n == GL_UNPACK_ALIGNMENT) cx().unpack = v; else if (n == GL_PACK_ALIGNMENT) cx().pack = v; else { fail(GL_INVALID_ENUM); return; }
    Call c(OP_glPixelStorei, 8); c.u(n); c.u(v);
}
GL void glTexSubImage2D(GLenum g, GLint level, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum t, const void *px)
{
    if (w < 0 || h < 0) { fail(GL_INVALID_VALUE); return; }
    u32 row = w * pixelSize(f, t), al = cx().unpack, pitch = (row + al - 1) / al * al;
    if (!row || !h || !px) return;
    int step = CHUNK / pitch ? CHUNK / pitch : 1;
    for (int j = 0; j < h; j += step) {
        int k = h - j < step ? h - j : step; u32 n = pitch * (k - 1) + row;
        Call c(OP_glTexSubImage2D, 32 + n);
        c.u(g); c.u(level); c.u(x); c.u(y + j); c.u(w); c.u(k); c.u(f); c.u(t); c.data((const u8 *)px + (size_t)j * pitch, n);
    }
}
enum { MAX_TEXTURE = 8192 };
GL void glTexImage2D(GLenum g, GLint level, GLint inf, GLsizei w, GLsizei h, GLint border, GLenum f, GLenum t, const void *px)
{
    if (w < 0 || h < 0 || w > MAX_TEXTURE || h > MAX_TEXTURE) { fail(GL_INVALID_VALUE); return; }
    { Call c(OP_glTexImage2D, 32); c.u(g); c.u(level); c.u(inf); c.u(w); c.u(h); c.u(border); c.u(f); c.u(t); }
    if (px) glTexSubImage2D(g, level, 0, 0, w, h, f, t, px);
}
GL void glCompressedTexImage2D(GLenum g, GLint level, GLenum f, GLsizei w, GLsizei h, GLint b, GLsizei n, const void *p)
{ if (n < 0) { fail(GL_INVALID_VALUE); return; } Call c(OP_glCompressedTexImage2D, 28 + n); c.u(g); c.u(level); c.u(f); c.u(w); c.u(h); c.u(b); c.u(n); c.data(p, n); }
GL void glCompressedTexSubImage2D(GLenum g, GLint level, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLsizei n, const void *p)
{ if (n < 0) { fail(GL_INVALID_VALUE); return; } Call c(OP_glCompressedTexSubImage2D, 32 + n); c.u(g); c.u(level); c.u(x); c.u(y); c.u(w); c.u(h); c.u(f); c.u(n); c.data(p, n); }
GL void glReadPixels(GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum t, void *px)
{
    if (w < 0 || h < 0) { fail(GL_INVALID_VALUE); return; }
    u32 row = w * pixelSize(f, t), al = cx().pack, pitch = (row + al - 1) / al * al;
    if (!row || !h) return;
    int step = GLR_REPLY / pitch;
    for (int j = 0; j < h; j += step) {
        int k = h - j < step ? h - j : step;
        Call c(OP_glReadPixels, 24); c.u(x); c.u(y + j); c.u(w); c.u(k); c.u(f); c.u(t);
        const u8 *r = (const u8 *)c.sync();
        if (dead) return;
        for (int i = 0; i < k; ++i) memcpy((u8 *)px + (size_t)(j + i) * pitch, r + (size_t)i * pitch, row);
    }
}
GL void glShaderBinary(GLsizei, const GLuint *, GLenum, const void *, GLsizei) { fail(GL_INVALID_ENUM); }
