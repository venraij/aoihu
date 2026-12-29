// glhost: runs the WinCE bench's OpenGL ES calls on the laptop's GPU.
//
//   glhost [guest name]      attach to a libvirt VM (default "wince")
//   glhost --ram FILE [--pid QEMU]   attach to a RAM file, until that process ends
//
// The VM needs shared memfd RAM (bench.py sets this up). See glremote.h for the protocol.
// A client's pages are only written while it is waiting for that reply. If the guest
// process is killed in that moment CE may already have reused them: bench use only.
#define _GNU_SOURCE
#define GL_GLEXT_PROTOTYPES
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <GLES2/gl2ext.h>
#include <ctype.h>
#include <dirent.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include "glremote.h"
#include "pvr_caps.h"
#include "pvr_quant.h"

typedef uint32_t u32;
enum { MAX_CLIENTS = 8, MAX_IDS = 64 };
typedef struct { EGLSurface s; int w, h, bits; } Surf;
typedef struct {
    unsigned char *base; u32 nonce, seq;
    EGLContext ctx[MAX_IDS]; Surf surf[MAX_IDS]; u32 curCtx, curSurf; unsigned long frames;
} Client;

static EGLDisplay dpy;
static EGLConfig cfg32, cfg16;
static Client clients[MAX_CLIENTS];
static Client *bound;
static int trace;
static int rogue;

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }

static EGLConfig config(int r, int g, int b, int a)
{
    EGLint at[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_RED_SIZE, r, EGL_GREEN_SIZE, g,
                    EGL_BLUE_SIZE, b, EGL_ALPHA_SIZE, a, EGL_DEPTH_SIZE, 24, EGL_STENCIL_SIZE, 8, EGL_NONE };
    EGLConfig c[128]; EGLint n = 0, v;
    eglChooseConfig(dpy, at, c, 128, &n);
    for (int i = 0; i < n; i++)
        if (eglGetConfigAttrib(dpy, c[i], EGL_RED_SIZE, &v) && v == r && eglGetConfigAttrib(dpy, c[i], EGL_ALPHA_SIZE, &v) && v == a
            && eglGetConfigAttrib(dpy, c[i], EGL_SAMPLES, &v) && v == 0) return c[i];
    return 0;
}
static void initGl(void)
{
    // Mesa's surfaceless platform: no window system needed, and it picks the iGPU.
    setenv("__EGL_VENDOR_LIBRARY_FILENAMES", "/usr/share/glvnd/egl_vendor.d/50_mesa.json", 0);
    if (rogue) { // deterministic software rendering: the same pixels everywhere
        setenv("LIBGL_ALWAYS_SOFTWARE", "1", 1);
        setenv("MESA_LOADER_DRIVER_OVERRIDE", "llvmpipe", 1);
        setenv("LP_NUM_THREADS", "1", 1);
    }
    dpy = eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
    if (!eglInitialize(dpy, NULL, NULL)) { fprintf(stderr, "glhost: EGL init failed\n"); exit(1); }
    eglBindAPI(EGL_OPENGL_ES_API);
    cfg32 = config(8, 8, 8, 8); cfg16 = config(5, 6, 5, 0);
    if (!cfg32) { fprintf(stderr, "glhost: no RGBA8888 D24S8 config\n"); exit(1); }
    EGLint a[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    EGLContext c = eglCreateContext(dpy, EGL_NO_CONFIG_KHR, 0, a);
    if (!eglMakeCurrent(dpy, 0, 0, c)) { fprintf(stderr, "glhost: no usable context\n"); exit(1); }
    printf("glhost: rendering on %s%s\n", glGetString(GL_RENDERER), cfg16 ? "" : " (no RGB565 surfaces)");
    printf("glhost: profile %s\n", rogue ? "rogue" : "host-gpu");
    eglMakeCurrent(dpy, 0, 0, 0); eglDestroyContext(dpy, c);
}

// ---- executing a command stream ---------------------------------------------------
static int valid(const Client *c)
{
    const GlrControl *k = (const GlrControl *)c->base;
    return k->tag.magic0 == GLR_MAGIC0 && k->tag.magic1 == GLR_MAGIC1 && k->tag.nonce == c->nonce;
}
static void makeCurrent(Client *c, u32 ctx, u32 surf, int w, int h, int bits)
{
    c->curCtx = c->curSurf = 0;
    if (!ctx || ctx >= MAX_IDS || surf >= MAX_IDS || !c->ctx[ctx]) { eglMakeCurrent(dpy, 0, 0, 0); return; }
    Surf *s = &c->surf[surf];
    if (surf && (!s->s || s->w != w || s->h != h || s->bits != bits)) {
        EGLint a[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_NONE };
        if (s->s) { eglMakeCurrent(dpy, 0, 0, 0); eglDestroySurface(dpy, s->s); }
        s->s = eglCreatePbufferSurface(dpy, bits == 16 && cfg16 ? cfg16 : cfg32, a); s->w = w; s->h = h; s->bits = bits;
        if (trace) printf("glhost: surface %u is %dx%d, %d bpp\n", surf, w, h, bits);
    }
    EGLSurface e = surf ? s->s : EGL_NO_SURFACE;
    if (!eglMakeCurrent(dpy, e, e, c->ctx[ctx])) { printf("glhost: eglMakeCurrent failed 0x%x\n", eglGetError()); return; }
    c->curCtx = ctx; c->curSurf = surf;
}
static void rebind(Client *c)
{
    Surf *s = &c->surf[c->curSurf];
    makeCurrent(c, c->curCtx, c->curSurf, s->w, s->h, s->bits); bound = c;
}
// PowerVR Series 6 values, identical in every G62xx/G6430 report on opengles.gpuinfo.org.
static int limit(GLenum n, GLint *v)
{
    switch (n) {
    case GL_MAX_TEXTURE_SIZE: case GL_MAX_CUBE_MAP_TEXTURE_SIZE: case GL_MAX_RENDERBUFFER_SIZE: *v = 8192; return 1;
    case GL_MAX_VIEWPORT_DIMS: v[0] = v[1] = 8192; return 2;
    case GL_MAX_TEXTURE_IMAGE_UNITS: case GL_MAX_VERTEX_TEXTURE_IMAGE_UNITS: case GL_MAX_VERTEX_ATTRIBS: *v = 16; return 1;
    case GL_MAX_COMBINED_TEXTURE_IMAGE_UNITS: *v = 32; return 1;
    case GL_MAX_FRAGMENT_UNIFORM_VECTORS: *v = 224; return 1;
    case GL_MAX_VERTEX_UNIFORM_VECTORS: *v = 256; return 1;
    case GL_MAX_VARYING_VECTORS: *v = 15; return 1;
    case GL_NUM_COMPRESSED_TEXTURE_FORMATS: *v = 1; return 1;
    case GL_COMPRESSED_TEXTURE_FORMATS: *v = GL_ETC1_RGB8_OES; return 1;
    case GL_NUM_SHADER_BINARY_FORMATS: *v = 0; return 1;
    case GL_SHADER_BINARY_FORMATS: return 0;
    }
    return -1;
}
// How many values a query returns depends on its enum. Run it over two different
// fill patterns: the words that agree afterwards are the ones it wrote.
#define QUERY(T, call) do { T a_[256], b_[256]; int n_ = 0; memset(a_, 0xA5, sizeof a_); memset(b_, 0x5A, sizeof b_); \
    { T *o = a_; call; } { T *o = b_; call; } while (n_ < 255 && !memcmp(&a_[n_], &b_[n_], sizeof(T))) n_++; \
    R[0] = n_; memcpy(R + 1, a_, n_ * sizeof(T)); } while (0)

static void shaderSource(GLuint s, const char *src)
{
    const char *p = src;
    while (isspace((unsigned char)*p)) p++;
    if (!strncmp(p, "#version", 8) && strtol(p + 8, NULL, 10) != 100)
        src = "#error only GLSL ES 1.00 is available: the bench emulates an OpenGL ES 2.0 driver\n";
    if (rogue) {
        GLint t = 0; glGetShaderiv(s, GL_SHADER_TYPE, &t);
        char *q = t == GL_FRAGMENT_SHADER ? pvr_quantize_fragment(src) : pvr_quantize_vertex(src);
        if (q) { glShaderSource(s, 1, (const char **)&q, NULL); free(q); return; }
        printf("glhost: rogue rewriter declined a shader; passing through\n");
    }
    glShaderSource(s, 1, &src, NULL);
}
static void drawClient(const u32 *A)
{
    u32 mode = A[0], first = A[1], count = A[2], type = A[3], n = A[5]; const u32 *p = A + 6; GLint old;
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &old); glBindBuffer(GL_ARRAY_BUFFER, 0);
    for (u32 i = 0; i < n; i++) {
        const unsigned char *d = (const unsigned char *)(p + 6);
        glVertexAttribPointer(p[0], p[1], p[2], p[3], p[4], d - (type ? 0 : (size_t)first * p[4]));
        p += 6 + (p[5] + 3) / 4;
    }
    glBindBuffer(GL_ARRAY_BUFFER, old);
    if (!type) { glDrawArrays(mode, first, count); return; }
    glGetIntegerv(GL_ELEMENT_ARRAY_BUFFER_BINDING, &old); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0);
    glDrawElements(mode, count, type, p);
    glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, old);
}
static void swapBuffers(Client *c, u32 *R)
{
    Surf *s = &c->surf[c->curSurf]; GLint fb, pack;
    if (!c->curSurf || (size_t)s->w * s->h * 4 > GLR_REPLY) return;
    glGetIntegerv(GL_FRAMEBUFFER_BINDING, &fb); glGetIntegerv(GL_PACK_ALIGNMENT, &pack);
    glBindFramebuffer(GL_FRAMEBUFFER, 0); glPixelStorei(GL_PACK_ALIGNMENT, 4);
    glReadPixels(0, 0, s->w, s->h, GL_BGRA_EXT, GL_UNSIGNED_BYTE, R);
    glPixelStorei(GL_PACK_ALIGNMENT, pack); glBindFramebuffer(GL_FRAMEBUFFER, fb);
    c->frames++;
}
static float asFloat(u32 v) { float f; memcpy(&f, &v, 4); return f; }

static void execute(Client *c, u32 op, const u32 *A, u32 *R)
{
#define U(i) A[i]
#define F(i) asFloat(A[i])
#define FV(i) ((const GLfloat *)(A + (i)))
#define IV(i) ((const GLint *)(A + (i)))
    GLsizei n; GLint size; GLenum type;
    switch (op) {
#include "host_auto.inc"
    case OP_glGetError: R[0] = glGetError(); break;
    case OP_glFlush: glFlush(); break;
    case OP_glPixelStorei: glPixelStorei(A[0], A[1]); break;
    case OP_glBindBuffer: glBindBuffer(A[0], A[1]); break;
    case OP_glEnableVertexAttribArray: glEnableVertexAttribArray(A[0]); break;
    case OP_glDisableVertexAttribArray: glDisableVertexAttribArray(A[0]); break;
    case OP_glDrawArrays: glDrawArrays(A[0], A[1], A[2]); break;
    case OP_glDrawElements: glDrawElements(A[0], A[1], A[2], (void *)(size_t)A[3]); break;
    case OP_DrawClient: drawClient(A); break;
    case OP_glGenBuffers: glGenBuffers(A[0], R); break;
    case OP_glGenFramebuffers: glGenFramebuffers(A[0], R); break;
    case OP_glGenRenderbuffers: glGenRenderbuffers(A[0], R); break;
    case OP_glGenTextures: glGenTextures(A[0], R); break;
    case OP_glDeleteBuffers: glDeleteBuffers(A[0], A + 1); break;
    case OP_glDeleteFramebuffers: glDeleteFramebuffers(A[0], A + 1); break;
    case OP_glDeleteRenderbuffers: glDeleteRenderbuffers(A[0], A + 1); break;
    case OP_glDeleteTextures: glDeleteTextures(A[0], A + 1); break;
    case OP_glBindAttribLocation: glBindAttribLocation(A[0], A[1], (const char *)(A + 2)); break;
    case OP_glGetAttribLocation: R[0] = glGetAttribLocation(A[0], (const char *)(A + 1)); break;
    case OP_glGetUniformLocation: R[0] = glGetUniformLocation(A[0], (const char *)(A + 1)); break;
    case OP_glShaderSource: shaderSource(A[0], (const char *)(A + 1)); break;
    case OP_glGetIntegerv: {
        GLint v[4]; int k = limit(A[0], v);
        if (k >= 0) { R[0] = k; memcpy(R + 1, v, k * 4); } else QUERY(GLint, glGetIntegerv(A[0], o));
        break;
    }
    case OP_glGetFloatv: {
        GLint v[4]; int k = limit(A[0], v);
        if (k >= 0) { R[0] = k; for (int i = 0; i < k; i++) { float f = v[i]; memcpy(R + 1 + i, &f, 4); } } else QUERY(GLfloat, glGetFloatv(A[0], o));
        break;
    }
    case OP_glGetBooleanv: QUERY(GLboolean, glGetBooleanv(A[0], o)); break;
    case OP_glGetBufferParameteriv: QUERY(GLint, glGetBufferParameteriv(A[0], A[1], o)); break;
    case OP_glGetProgramiv: QUERY(GLint, glGetProgramiv(A[0], A[1], o)); break;
    case OP_glGetRenderbufferParameteriv: QUERY(GLint, glGetRenderbufferParameteriv(A[0], A[1], o)); break;
    case OP_glGetShaderiv: QUERY(GLint, glGetShaderiv(A[0], A[1], o)); break;
    case OP_glGetTexParameteriv: QUERY(GLint, glGetTexParameteriv(A[0], A[1], o)); break;
    case OP_glGetTexParameterfv: QUERY(GLfloat, glGetTexParameterfv(A[0], A[1], o)); break;
    case OP_glGetUniformiv: QUERY(GLint, glGetUniformiv(A[0], A[1], o)); break;
    case OP_glGetUniformfv: QUERY(GLfloat, glGetUniformfv(A[0], A[1], o)); break;
    case OP_glGetVertexAttribiv: QUERY(GLint, glGetVertexAttribiv(A[0], A[1], o)); break;
    case OP_glGetVertexAttribfv: QUERY(GLfloat, glGetVertexAttribfv(A[0], A[1], o)); break;
    case OP_glGetFramebufferAttachmentParameteriv: QUERY(GLint, glGetFramebufferAttachmentParameteriv(A[0], A[1], A[2], o)); break;
    case OP_glGetShaderPrecisionFormat:
        if (rogue && pvrPrecision(A[0], A[1], (GLint *)R, (GLint *)R + 2)) break;
        glGetShaderPrecisionFormat(A[0], A[1], (GLint *)R, (GLint *)R + 2); break;
    case OP_glGetShaderInfoLog: n = 0; glGetShaderInfoLog(A[0], A[1], &n, (char *)(R + 1)); R[0] = n; break;
    case OP_glGetProgramInfoLog: n = 0; glGetProgramInfoLog(A[0], A[1], &n, (char *)(R + 1)); R[0] = n; break;
    case OP_glGetShaderSource: n = 0; glGetShaderSource(A[0], A[1], &n, (char *)(R + 1)); R[0] = n; break;
    case OP_glGetActiveAttrib: n = size = 0; type = 0; glGetActiveAttrib(A[0], A[1], A[2], &n, &size, &type, (char *)(R + 3)); R[0] = n; R[1] = size; R[2] = type; break;
    case OP_glGetActiveUniform: n = size = 0; type = 0; glGetActiveUniform(A[0], A[1], A[2], &n, &size, &type, (char *)(R + 3)); R[0] = n; R[1] = size; R[2] = type; break;
    case OP_glGetAttachedShaders: n = 0; glGetAttachedShaders(A[0], A[1], &n, R + 1); R[0] = n; break;
    case OP_glUniform1fv: glUniform1fv(A[0], A[1], FV(2)); break;
    case OP_glUniform2fv: glUniform2fv(A[0], A[1], FV(2)); break;
    case OP_glUniform3fv: glUniform3fv(A[0], A[1], FV(2)); break;
    case OP_glUniform4fv: glUniform4fv(A[0], A[1], FV(2)); break;
    case OP_glUniform1iv: glUniform1iv(A[0], A[1], IV(2)); break;
    case OP_glUniform2iv: glUniform2iv(A[0], A[1], IV(2)); break;
    case OP_glUniform3iv: glUniform3iv(A[0], A[1], IV(2)); break;
    case OP_glUniform4iv: glUniform4iv(A[0], A[1], IV(2)); break;
    case OP_glUniformMatrix2fv: glUniformMatrix2fv(A[0], A[1], A[2], FV(3)); break;
    case OP_glUniformMatrix3fv: glUniformMatrix3fv(A[0], A[1], A[2], FV(3)); break;
    case OP_glUniformMatrix4fv: glUniformMatrix4fv(A[0], A[1], A[2], FV(3)); break;
    case OP_glVertexAttrib1fv: glVertexAttrib1fv(A[0], FV(1)); break;
    case OP_glVertexAttrib2fv: glVertexAttrib2fv(A[0], FV(1)); break;
    case OP_glVertexAttrib3fv: glVertexAttrib3fv(A[0], FV(1)); break;
    case OP_glVertexAttrib4fv: glVertexAttrib4fv(A[0], FV(1)); break;
    case OP_glTexParameterfv: glTexParameterfv(A[0], A[1], FV(2)); break;
    case OP_glTexParameteriv: glTexParameteriv(A[0], A[1], IV(2)); break;
    case OP_glVertexAttribPointer: glVertexAttribPointer(A[0], A[1], A[2], A[3], A[4], (void *)(size_t)A[5]); break;
    case OP_glBufferData: glBufferData(A[0], A[1], A[3] ? A + 4 : NULL, A[2]); break;
    case OP_glBufferSubData: glBufferSubData(A[0], A[1], A[2], A + 3); break;
    case OP_glTexImage2D: glTexImage2D(A[0], A[1], A[2], A[3], A[4], A[5], A[6], A[7], NULL); break;
    case OP_glTexSubImage2D: glTexSubImage2D(A[0], A[1], A[2], A[3], A[4], A[5], A[6], A[7], A + 8); break;
    case OP_glCompressedTexImage2D: glCompressedTexImage2D(A[0], A[1], A[2], A[3], A[4], A[5], A[6], A + 7); break;
    case OP_glCompressedTexSubImage2D: glCompressedTexSubImage2D(A[0], A[1], A[2], A[3], A[4], A[5], A[6], A[7], A + 8); break;
    case OP_glReadPixels: glReadPixels(A[0], A[1], A[2], A[3], A[4], A[5], R); break;
    case OP_CreateContext: {
        EGLint a[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
        if (A[0] < MAX_IDS) c->ctx[A[0]] = eglCreateContext(dpy, EGL_NO_CONFIG_KHR, A[1] < MAX_IDS ? c->ctx[A[1]] : 0, a);
        break;
    }
    case OP_DestroyContext:
        if (A[0] >= MAX_IDS || !c->ctx[A[0]]) break;
        if (c->curCtx == A[0]) makeCurrent(c, 0, 0, 0, 0, 0);
        eglDestroyContext(dpy, c->ctx[A[0]]); c->ctx[A[0]] = 0; break;
    case OP_MakeCurrent: makeCurrent(c, A[0], A[1], A[2], A[3], A[4]); break;
    case OP_DestroySurface:
        if (A[0] >= MAX_IDS || !c->surf[A[0]].s) break;
        if (c->curSurf == A[0]) makeCurrent(c, 0, 0, 0, 0, 0);
        eglDestroySurface(dpy, c->surf[A[0]].s); memset(&c->surf[A[0]], 0, sizeof(Surf)); break;
    case OP_Swap: swapBuffers(c, R); break;
    default: printf("glhost: unknown op %u\n", op);
    }
}
static int serve(Client *c)
{
    volatile GlrControl *k = (volatile GlrControl *)c->base;
    u32 seq = __atomic_load_n(&k->cmdSeq, __ATOMIC_ACQUIRE);
    if (seq == c->seq || !valid(c)) return 0;
    if (bound != c) rebind(c);
    u32 n = k->cmdBytes, off = 0; u32 *cmd = (u32 *)(c->base + GLR_PAGE), *R = (u32 *)(c->base + GLR_PAGE + GLR_CMD);
    while (off + 8 <= n && n <= GLR_CMD) {
        u32 *p = cmd + off / 4, bytes = p[1];
        if (bytes > n - off - 8) { printf("glhost: corrupt stream\n"); break; }
        if (trace > 1) printf("op %u (%u bytes)\n", p[0], bytes);
        execute(c, p[0], p + 2, R);
        off += 8 + bytes;
    }
    c->seq = seq;
    if (valid(c)) __atomic_store_n(&k->doneSeq, seq, __ATOMIC_RELEASE);
    return 1;
}

// ---- finding clients in guest RAM ---------------------------------------------------
static void drop(Client *c)
{
    printf("glhost: client %08x left after %lu frames\n", c->nonce, c->frames);
    eglMakeCurrent(dpy, 0, 0, 0); bound = NULL;
    for (int i = 0; i < MAX_IDS; i++) {
        if (c->surf[i].s) eglDestroySurface(dpy, c->surf[i].s);
        if (c->ctx[i]) eglDestroyContext(dpy, c->ctx[i]);
    }
    munmap(c->base, (size_t)GLR_PAGES * GLR_PAGE); memset(c, 0, sizeof *c);
}
static void scan(int fd, off_t size)
{
    static u32 nonces[4]; static off_t *pages[4]; static u32 have[4];
    int k = 0;
    for (off_t at = 0; at < size;) {
        off_t lo = lseek(fd, at, SEEK_DATA), hi;
        if (lo < 0) break;
        lo &= ~(off_t)(GLR_PAGE - 1); hi = lseek(fd, lo, SEEK_HOLE);
        if (hi < 0) hi = size;
        static unsigned char buf[1 << 20];
        for (; lo < hi; lo += sizeof buf) {
            ssize_t got = pread(fd, buf, hi - lo < (off_t)sizeof buf ? hi - lo : (off_t)sizeof buf, lo);
            for (ssize_t i = 0; i + (ssize_t)sizeof(GlrTag) <= got; i += GLR_PAGE) {
                const GlrTag *t = (const GlrTag *)(buf + i);
                if (t->magic0 != GLR_MAGIC0 || t->magic1 != GLR_MAGIC1 || t->total != GLR_PAGES || t->index >= GLR_PAGES) continue;
                int s, known = 0;
                for (s = 0; s < MAX_CLIENTS; s++) known |= clients[s].base && clients[s].nonce == t->nonce;
                if (known) continue;
                for (s = 0; s < k && nonces[s] != t->nonce; s++) {}
                if (s == k) {
                    if (k == 4) continue;
                    nonces[k++] = t->nonce; have[s] = 0; free(pages[s]); pages[s] = calloc(GLR_PAGES, sizeof(off_t));
                }
                if (!pages[s][t->index]) have[s]++;
                pages[s][t->index] = lo + i + 1;
            }
        }
        at = hi;
    }
    for (int s = 0; s < k; s++) {
        Client *c = clients;
        while (c < clients + MAX_CLIENTS && c->base) c++;
        if (have[s] != GLR_PAGES || c == clients + MAX_CLIENTS) continue;
        unsigned char *b = mmap(NULL, (size_t)GLR_PAGES * GLR_PAGE, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        int bad = b == MAP_FAILED;
        for (u32 i = 0; i < GLR_PAGES && !bad; i++)
            bad = mmap(b + (size_t)i * GLR_PAGE, GLR_PAGE, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, pages[s][i] - 1) == MAP_FAILED;
        if (bad) { perror("glhost: mmap"); continue; }
        // Untag everything but the control page, so a later scan cannot match stale pages.
        for (u32 i = 1; i < GLR_PAGES; i++) memset(b + (size_t)i * GLR_PAGE, 0, sizeof(GlrTag));
        memset(c, 0, sizeof *c); c->base = b; c->nonce = nonces[s];
        printf("glhost: client %08x connected\n", c->nonce);
        __atomic_store_n(&((GlrControl *)b)->ack, c->nonce, __ATOMIC_RELEASE);
    }
}
static int openGuest(const char *name, pid_t *pid)
{
    char want[128], path[600], link[256]; static char cmd[8192];
    snprintf(want, sizeof want, "guest=%s", name);
    DIR *proc = opendir("/proc"); struct dirent *e; int fd = -1;
    while (fd < 0 && (e = readdir(proc))) {
        if (!isdigit((unsigned char)e->d_name[0])) continue;
        snprintf(path, sizeof path, "/proc/%s/cmdline", e->d_name);
        int f = open(path, O_RDONLY); if (f < 0) continue;
        ssize_t n = read(f, cmd, sizeof cmd - 1); close(f); if (n <= 0) continue;
        cmd[n] = 0;
        size_t arg1 = strlen(cmd) + 1;
        if (!strstr(cmd, "qemu-system") || (ssize_t)arg1 >= n) continue;
        const char *g = cmd + arg1 + strlen(cmd + arg1) + 1; // argv[2], after "-name"
        if (g >= cmd + n || strncmp(g, want, strlen(want)) || (g[strlen(want)] && g[strlen(want)] != ',')) continue;
        snprintf(path, sizeof path, "/proc/%s/fd", e->d_name);
        DIR *fds = opendir(path); struct dirent *q;
        while (fds && fd < 0 && (q = readdir(fds))) {
            snprintf(path, sizeof path, "/proc/%s/fd/%s", e->d_name, q->d_name);
            ssize_t l = readlink(path, link, sizeof link - 1); if (l < 0) continue;
            link[l] = 0;
            struct stat st;
            if (strstr(link, "memfd:") && !stat(path, &st) && st.st_size >= 64 << 20) { fd = open(path, O_RDWR); *pid = atoi(e->d_name); }
        }
        if (fds) closedir(fds);
    }
    closedir(proc);
    return fd;
}

int main(int argc, char **argv)
{
    const char *name = "wince", *ram = NULL; pid_t vm = 0;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--ram") && i + 1 < argc) ram = argv[++i];
        else if (!strcmp(argv[i], "--pid") && i + 1 < argc) vm = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--rogue")) rogue = 1;
        else if (!strcmp(argv[i], "-v")) trace++;
        else name = argv[i];
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    initGl();
    for (int told = 0;;) {
        pid_t pid = vm; int fd = ram ? open(ram, O_RDWR) : openGuest(name, &pid);
        if (fd < 0) {
            if (!told++) printf("glhost: waiting for VM '%s' with shared memfd RAM\n", name);
            sleep(1); continue;
        }
        told = 0;
        struct stat st; fstat(fd, &st);
        printf("glhost: attached, %lld MB\n", (long long)st.st_size >> 20);
        double lastScan = 0, lastWork = now();
        for (;;) {
            int work = 0;
            for (Client *c = clients; c < clients + MAX_CLIENTS; c++) {
                if (!c->base) continue;
                work |= serve(c);
                if (!valid(c) || ((GlrControl *)c->base)->bye) drop(c);
            }
            double t = now();
            if (work) lastWork = t;
            if (t - lastScan > (t - lastWork > 1 ? 1 : 5)) { // scanning stalls rendering, so rarely while busy
                if (pid && kill(pid, 0)) break;
                scan(fd, st.st_size); lastScan = now();
            }
            if (!work) { double idle = t - lastWork; if (idle > .0003) usleep(idle > .5 ? 2000 : 50); }
        }
        for (Client *c = clients; c < clients + MAX_CLIENTS; c++) if (c->base) drop(c);
        close(fd); printf("glhost: VM stopped\n");
        if (ram) return 0;
    }
}
