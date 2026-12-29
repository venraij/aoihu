// Laptop loopback test: the CE client code against a real glhost, through a RAM
// file whose pages are deliberately scattered the way CE scatters physical pages.
//   see tests/test_gl.sh
#include "gl_checks.h"
#include "pvr_f16_golden.h"
#include "../glremote/client.h"
#include <fcntl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

static const char *ramPath; static Context ctx;
void *glrAlloc(u32 bytes)
{
    int fd = open(ramPath, O_RDWR); u32 n = bytes / GLR_PAGE, slots = 64 * 256;
    u8 *b = (u8 *)mmap(0, bytes, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    for (u32 i = 0; i < n; ++i) // 7919 is coprime with the slot count: a permutation
        if (mmap(b + (size_t)i * GLR_PAGE, GLR_PAGE, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, (off_t)((i * 7919ull + 5) % slots) * GLR_PAGE) == MAP_FAILED) return 0;
    return b;
}
u32 glrTicks() { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (u32)(t.tv_sec * 1000 + t.tv_nsec / 1000000); }
void glrSleep(u32 ms) { usleep(ms * 1000); }
void glrBarrier() { __sync_synchronize(); }
void glrLock() {}
void glrUnlock() {}
Context *glrCurrent() { return ctx.id ? &ctx : 0; }

int main(int argc, char **argv)
{
    if (argc != 3 && argc != 4) return 2;
    ramPath = argv[1];
    int rogue = argc == 4 && !strcmp(argv[3], "--rogue");
    printf("profile %s\n", rogue ? "rogue" : "host-gpu");
    rogueProfile = rogue;
    if (!glrConnect()) return 1;
    { Call c(OP_CreateContext, 8); c.u(1); c.u(0); }
    ctx.id = 1; ctx.surface = 1; ctx.w = 768; ctx.h = 1024; ctx.bits = atoi(argv[2]); ctx.pack = ctx.unpack = 4;
    int bad = glChecks(stdout, 768, 1024);
    if (rogue) {
        // Golden renders: the injected pvr_f16 preamble must make these match
        // the Python half reference (pvr_f16_golden.h, from gen_f16_fixtures.py).
        static const char *band =
            "precision highp float;\nuniform float u;\n"
            "void main() { gl_FragColor = vec4(vec3(fract(pvr_f16(u) * 8.0)), 1.0); }\n";
        static const char *infsh =
            "precision highp float;\nuniform float u;\n"
            "void main() { gl_FragColor = vec4(vec3(step(70000.0, pvr_f16(u))), 1.0); }\n";
        static const char *canary =
            "precision mediump float;\nuniform float u;\n"
            "void main() {\n"
            "    mediump float x = u + 3.0 * 0.00048828125;\n"
            "    gl_FragColor = vec4(vec3(fract(x * 8.0)), 1.0);\n"
            "}\n";
        U gb = program(band), gi = program(infsh), gc = program(canary);
        int lb = glGetUniformLocation(gb, "u"), li = glGetUniformLocation(gi, "u"), lc = glGetUniformLocation(gc, "u");
        static const float quad[8] = { -1, -1, 1, -1, -1, 1, 1, 1 };
        glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, quad); glEnableVertexAttribArray(0);
        glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT);
        for (int i = 0; i < GOLDEN_N; ++i) {
            float uv; memcpy(&uv, &golden_in[i], 4);
            if (i == GOLDEN_INF) { glUseProgram(gi); glUniform1f(li, uv); }
            else if (i == GOLDEN_CANARY) { glUseProgram(gc); glUniform1f(lc, uv); }
            else { glUseProgram(gb); glUniform1f(lb, uv); }
            glViewport(i, 0, 1, 1); glDrawArrays(5, 0, 4);
        }
        glViewport(0, 0, ctx.w, ctx.h);
        unsigned char px[GOLDEN_N * 4];
        glReadPixels(0, 0, GOLDEN_N, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
        int badg = 0;
        for (int i = 0; i < GOLDEN_N; ++i) {
            int d = abs(px[i * 4] - golden_expect[i]);
            if (d > 1 && ++badg <= 5) printf("golden %d: got %d want %d\n", i, px[i * 4], golden_expect[i]);
        }
        check("rogue golden pixels match the half reference", badg == 0);
        bad += badg;
    }
    glClearColor(1, .5f, 0, 1); glClear(0x4000);
    { Call c(OP_Swap, 0); u32 p = c.sync()[768 * 1023 + 767] & 0xffffff; printf("swap pixel %06x\n", p); if (p >> 16 != 0xff || (p & 255) || (p >> 8 & 255) - 120 > 16) ++bad; }
    u32 t0 = glrTicks(); for (int i = 0; i < 200; ++i) { glClear(0x4000); Call c(OP_Swap, 0); c.sync(); }
    printf("%.2f ms per frame\n", (glrTicks() - t0) / 200.);
    glrBye();
    return bad;
}
