/* Exhaustive fixture test for pvr_f16 plus the fixture-driven rewriter test.
   Built alone against pvr_quant.c (which is GL-free) by test_rogue.sh.
   Fixtures: pvr_f16_fixtures.h from gen_f16_fixtures.py (Python's IEEE-half
   'e' format is the ground truth); the quant/ fixtures pin the rewriter. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pvr_f16_fixtures.h"

float pvr_f16(float v);
char *pvr_quantize_fragment(const char *src);
char *pvr_quantize_vertex(const char *src);
const char *pvrPreamble(void);

static float bit2f(unsigned x) { float f; memcpy(&f, &x, 4); return f; }
static unsigned f2bits(float f) { unsigned x; memcpy(&x, &f, 4); return x; }

static int testF16(void)
{
    int bad = 0;
    for (unsigned i = 0; i < f16_n; i++) {
        float got = pvr_f16(bit2f(f16_in[i]));
        if (f2bits(got) != f16_out[i]) {
            if (++bad <= 8)
                printf("fp16 case %u: in %08x got %08x want %08x\n", i, f16_in[i], f2bits(got), f16_out[i]);
        }
    }
    printf("%d of %u fp16 fixture cases failed\n", bad, f16_n);
    return bad;
}

static char *slurp(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f) { printf("cannot open %s\n", path); exit(2); }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    char *b = (char *)malloc((size_t)n + 1);
    if (fread(b, 1, (size_t)n, f) != (size_t)n) exit(2);
    b[n] = 0;
    fclose(f);
    return b;
}

static const struct { const char *name; int vertex; } cases[] = {
    { "f1_default", 0 }, { "f2_qualifiers", 0 }, { "f3_vertex", 1 },
    { "f4_struct_decline", 0 }, { "f5_function", 0 }, { "f6_array", 0 },
    { "f7_assign_in_call", 0 }, { "f8_pvr_name_decline", 0 },
};

static int testRewrite(void)
{
    const char *pre = pvrPreamble();
    size_t prelen = strlen(pre);
    int bad = 0;
    for (size_t c = 0; c < sizeof cases / sizeof *cases; c++) {
        char inpath[256], outpath[256];
        snprintf(inpath, sizeof inpath, "quant/%s.in", cases[c].name);
        snprintf(outpath, sizeof outpath, "quant/%s.out", cases[c].name);
        char *in = slurp(inpath), *want = slurp(outpath);
        char *got = cases[c].vertex ? pvr_quantize_vertex(in) : pvr_quantize_fragment(in);
        if (!strcmp(want, "DECLINE\n")) {
            if (got) { printf("%s: expected a decline, got a rewrite\n", cases[c].name); bad++; }
        } else if (!got) {
            printf("%s: rewriter declined unexpectedly\n", cases[c].name);
            bad++;
        } else {
            const char *at = strstr(want, "@PREAMBLE@");
            if (!at) { printf("%s: .out lacks @PREAMBLE@\n", cases[c].name); bad++; }
            else {
                size_t head = (size_t)(at - want);
                char *exp = (char *)malloc(strlen(want) + prelen + 1);
                memcpy(exp, want, head);
                memcpy(exp + head, pre, prelen);
                strcpy(exp + head + prelen, at + strlen("@PREAMBLE@"));
                if (strcmp(exp, got)) {
                    size_t d = 0;
                    while (exp[d] && exp[d] == got[d]) d++;
                    printf("%s: mismatch at byte %zu\n want[%.90s]\n got [%.90s]\n",
                           cases[c].name, d,
                           d > 40 ? exp + d - 40 : exp, d > 40 ? got + d - 40 : got);
                    bad++;
                }
                free(exp);
                free(got);
            }
        }
        free(in); free(want);
    }
    printf("%d rewriter fixture cases failed\n", bad);
    return bad;
}

int main(void)
{
    int bad = testF16();
    bad += testRewrite();
    return bad != 0;
}
