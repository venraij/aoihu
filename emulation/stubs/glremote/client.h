// Internal interface shared by gles_client.cpp and egl_client.cpp.
#ifndef GLR_CLIENT_H
#define GLR_CLIENT_H
#include "glremote.h"
#include "../gl_names.h"
#include <string.h>
#include <stddef.h>

typedef unsigned int u32; typedef unsigned char u8; typedef unsigned short u16;
typedef u32 GLenum, GLuint, GLbitfield; typedef int GLint, GLsizei; typedef float GLfloat;
typedef u8 GLboolean; typedef ptrdiff_t GLsizeiptr; typedef void GLvoid;
#define GL extern "C"

struct Attr { bool on, norm; int size; GLenum type; int stride; const u8 *ptr; u32 buf; };
struct Context {
    u32 id, surface; int w, h, bits;
    GLenum error; u32 arrayBuf, elemBuf; int unpack, pack; Attr at[16];
};

// One marshalled call: holds the lock from construction to destruction.
struct Call {
    u32 *w;
    Call(u32 op, u32 bytes);
    ~Call();
    void u(u32 v) { if (w) *w++ = v; }
    void f(float v) { if (w) { memcpy(w, &v, 4); ++w; } }
    void data(const void *p, u32 n) { if (w && n) { memcpy(w, p, n); w += (n + 3) / 4; } }
    const u32 *sync(); // submit, wait, return the reply area
};

bool glrConnect();
void glrFlush();
void glrBye();
void glrForget(Context *c); // host binding is stale; 0 = whatever it is
const u32 *glrReply();
void glrLog(const char *a, const char *b);

// Platform layer (platform_ce.cpp on CE, tests/test_glremote.cpp on Linux)
void *glrAlloc(u32 bytes);
u32 glrTicks();
void glrSleep(u32 ms);
void glrBarrier();
void glrLock();
void glrUnlock();
Context *glrCurrent(); // calling thread's context
#endif
