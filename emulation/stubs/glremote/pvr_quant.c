/* PowerVR Rogue profile: exact fp16 reference + a conservative GLSL ES 1.00
   precision rewriter. Pure C and GL-free: test_quant.c builds this file alone.
   Design: adr/0005; precision sources: the Rogue research note.

   The rewriter instruments only what it fully parses: precision statements,
   float-family declarations (scalars, vectors, 1-D arrays), assignments and
   compound assignments to those symbols (plain, array-element and swizzle
   lvalues), declaration initialisers, returns of float-family functions,
   for-loop headers, and function definitions with float-family parameters.
   Anything else — structs, or a user definition of our pvr_f16 names — makes
   it decline the whole shader (NULL), so the caller passes the original
   through and logs. NOT wrapped (valid output, a bit higher precision than
   the chip): ++/-- on floats, for-loop conditions, chained or parenthesized
   inner assignments, and reads of uniforms and varyings — v1 quantizes
   storage, not every use. */
#include "pvr_quant.h"
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Round-to-nearest-even to IEEE half, pure fp32 arithmetic so the GLSL twin
   injected into shaders can be the same algorithm. Every quantity below is
   exact in fp32: a/ulp is a power-of-two scale of a, so its significand stays
   fp32-exact; frac = r - k is exact; and k * ulp has <= 11 significant bits.
   SEED semantics, regraded by the Rogue research note: overflow -> Inf,
   subnormals keep the 2^-24 grid. */
float pvr_f16(float v)
{
    if (v != v) return v;                      /* NaN keeps its payload */
    if (v - v != 0.0f) return v;               /* +-Inf */
    float a = fabsf(v);
    if (a == 0.0f) return v;                   /* +-0 */
    if (a >= 65536.0f) return (v < 0 ? -1.0f : 1.0f) * INFINITY;
    float ulp;
    if (a >= 6.1035156e-5f) {                  /* 2^-14: normal half binade */
        int e = (int)floorf(log2f(a));
        while (ldexpf(1.0f, e) > a) e--;       /* log2f wobble fixups */
        while (ldexpf(1.0f, e + 1) <= a) e++;
        ulp = ldexpf(1.0f, e - 10);
    } else {
        ulp = ldexpf(1.0f, -24);               /* subnormal half grid */
    }
    float r = a / ulp, k = floorf(r), frac = r - k;
    if (frac > 0.5f || (frac == 0.5f && fmodf(k, 2.0f) == 1.0f)) k += 1.0f;
    if (k >= 2048.0f) { k = 1024.0f; ulp *= 2.0f; }  /* mantissa carry renormalises */
    float out = k * ulp;
    if (out > 65504.0f) return (v < 0 ? -1.0f : 1.0f) * INFINITY;
    return v < 0 ? -out : out;
}

/* ---- the GLSL twin of pvr_f16, injected into instrumented shaders ----
   Same algorithm as pvr_f16, legal GLSL ES 1.00: no bit operations, loops with
   constant bounds, mod() not fmod(). Overflow emits Inf via a constant
   multiplication (1e30*1e30); the golden renders verify it. */
static const char PVR_F16_GLSL[] =
"highp float pvr_f16(highp float v) {\n"
"    if (v != v) return v;\n"
"    if (v - v != 0.0) return v;\n"
"    highp float s = v < 0.0 ? -1.0 : 1.0;\n"
"    highp float a = v < 0.0 ? -v : v;\n"
"    if (a == 0.0) return v;\n"
"    if (a >= 65536.0) return s * (1e30 * 1e30);\n"
"    highp float ulp;\n"
"    if (a >= 6.1035156e-5) {\n"
"        highp float e = floor(log2(a));\n"
"        for (int i = 0; i < 2; i++) {\n"
"            if (exp2(e) > a) e -= 1.0;\n"
"            if (exp2(e + 1.0) <= a) e += 1.0;\n"
"        }\n"
"        ulp = exp2(e - 10.0);\n"
"    } else {\n"
"        ulp = exp2(-24.0);\n"
"    }\n"
"    highp float r = a / ulp, k = floor(r), frac = r - k;\n"
"    if (frac > 0.5 || (frac == 0.5 && mod(k, 2.0) == 1.0)) k += 1.0;\n"
"    if (k >= 2048.0) { k = 1024.0; ulp *= 2.0; }\n"
"    highp float o = k * ulp;\n"
"    if (o > 65504.0) return s * (1e30 * 1e30);\n"
"    return s * o;\n"
"}\n"
"highp vec2 pvr_f16v2(highp vec2 v) { return vec2(pvr_f16(v.x), pvr_f16(v.y)); }\n"
"highp vec3 pvr_f16v3(highp vec3 v) { return vec3(pvr_f16(v.x), pvr_f16(v.y), pvr_f16(v.z)); }\n"
"highp vec4 pvr_f16v4(highp vec4 v) { return vec4(pvr_f16(v.x), pvr_f16(v.y), pvr_f16(v.z), pvr_f16(v.w)); }\n";

const char *pvrPreamble(void) { return PVR_F16_GLSL; }

/* ---- GLSL ES 1.00 precision rewriter ---- */

#define MAXTOK 12288
#define MAXSCOPE 24
#define MAXSYM 48

enum { P_NONE = 0, P_LOW = 1, P_MED = 2, P_HIGH = 3 };
enum { SH_OTHER = 0, SH_FLOAT = 1, SH_VEC2 = 2, SH_VEC3 = 3, SH_VEC4 = 4 };

typedef struct { int a, b; int kind; int depth; } Tok;   /* [a,b) span; kind 0 word 1 punct */

typedef struct {
    Tok t[MAXTOK];
    int n;
    const char *src;
} Lex;

typedef struct { int a, b; int shape, prec, isArray; } Sym;   /* name = src[a..b) */
typedef struct { Sym s[MAXSYM]; int n, defPrec; } Scope;

typedef struct {
    const char *src;
    char *b; size_t n, cap; int fail;   /* output builder; cp = copied-so-far cursor */
    size_t cp;
    Scope sc[MAXSCOPE];
    int d;                              /* scope depth */
    int fshape, fprec;                  /* current function return */
    int brace;
    Sym pend[MAXSYM]; int pendN;        /* params of the signature before the next '{' */
} Rx;

static void oput(Rx *R, const char *s, size_t len)
{
    if (R->fail || !len) return;
    if (R->n + len + 1 > R->cap) {
        size_t nc = R->cap * 2 + len + 4096;
        char *nb = (char *)realloc(R->b, nc);
        if (!nb) { R->fail = 1; return; }
        R->b = nb; R->cap = nc;
    }
    memcpy(R->b + R->n, s, len);
    R->n += len;
}

/* copy src[cp..to) verbatim (the inter-token text rides along); no-op if to <= cp */
static void fl(Rx *R, int to)
{
    if (to > 0 && (size_t)to > R->cp) { oput(R, R->src + R->cp, (size_t)to - R->cp); R->cp = (size_t)to; }
}

static void puts_(Rx *R, const char *s) { oput(R, s, strlen(s)); }

static void lex(Lex *L, const char *src)
{
    int i = 0, n = (int)strlen(src), paren = 0;
    L->src = src; L->n = 0;
    while (i < n) {
        char c = src[i];
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n') { i++; continue; }
        if (c == '/' && src[i + 1] == '/') { while (i < n && src[i] != '\n') i++; continue; }
        if (c == '/' && src[i + 1] == '*') {
            i += 2;
            while (i + 1 < n && !(src[i] == '*' && src[i + 1] == '/')) i++;
            i += (i + 1 < n) ? 2 : n - i;
            continue;
        }
        if (L->n >= MAXTOK) { L->n = -1; return; }
        int a = i, word = 0;
        if ((c >= '0' && c <= '9') || (c == '.' && src[i + 1] >= '0' && src[i + 1] <= '9')) {
            word = 1;
            for (;;) {
                while (i < n && (isdigit((unsigned char)src[i]) || src[i] == '.' ||
                                 isalpha((unsigned char)src[i]) || src[i] == '_')) i++;
                if (i < n && (src[i] == '+' || src[i] == '-') && i > a && (src[i - 1] == 'e' || src[i - 1] == 'E')) { i++; continue; }
                break;
            }
        } else if (isalpha((unsigned char)c) || c == '_') {
            word = 1;
            while (i < n && (isalnum((unsigned char)src[i]) || src[i] == '_')) i++;
        } else if (i + 1 < n && src[i + 1] == '=' &&
                   (c == '+' || c == '-' || c == '*' || c == '/' || c == '!' || c == '<' || c == '>' || c == '=')) {
            i += 2;
        } else if (i + 1 < n && src[i + 1] == c && (c == '&' || c == '|' || c == '+' || c == '-')) {
            i += 2;
        } else {
            i++;
        }
        L->t[L->n].a = a; L->t[L->n].b = i; L->t[L->n].kind = word ? 0 : 1;
        L->t[L->n].depth = paren;
        if (!word) {
            if (src[a] == '(') paren++;
            else if (src[a] == ')' && paren > 0) paren--;
        }
        L->n++;
    }
}

static int weq(const Lex *L, int i, const char *w)
{
    int a = L->t[i].a, b = L->t[i].b;
    return (int)strlen(w) == b - a && !memcmp(L->src + a, w, (size_t)(b - a));
}

static int isch(const Lex *L, int i, char c)
{
    return L->t[i].kind == 1 && L->t[i].b - L->t[i].a == 1 && L->src[L->t[i].a] == c;
}

static int precWord(const Lex *L, int i)
{
    if (weq(L, i, "lowp")) return P_LOW;
    if (weq(L, i, "mediump")) return P_MED;
    if (weq(L, i, "highp")) return P_HIGH;
    return P_NONE;
}

static int isQualWord(const Lex *L, int i)
{
    static const char *q[] = { "attribute", "uniform", "varying", "const", "invariant", "in", "out", "inout", 0 };
    if (precWord(L, i)) return 1;
    for (int k = 0; q[k]; k++) if (weq(L, i, q[k])) return 1;
    return 0;
}

static int shapeOf(const Lex *L, int i)
{
    static const char *sh[] = { 0, "float", "vec2", "vec3", "vec4", 0 };
    for (int s = SH_FLOAT; s <= SH_VEC4; s++) if (weq(L, i, sh[s])) return s;
    return SH_OTHER;
}

static int isTypeWord(const Lex *L, int i)
{
    static const char *ty[] = { "void", "float", "int", "bool", "vec2", "vec3", "vec4",
                                "ivec2", "ivec3", "ivec4", "bvec2", "bvec3", "bvec4",
                                "mat2", "mat3", "mat4", "sampler2D", "samplerCube", 0 };
    if (shapeOf(L, i)) return 1;
    for (int k = 0; ty[k]; k++) if (weq(L, i, ty[k])) return 1;
    return 0;
}

static const char *wrapName(int shape)
{
    static const char *w[] = { 0, "pvr_f16", "pvr_f16v2", "pvr_f16v3", "pvr_f16v4" };
    return w[shape];
}

static int quantizable(const Sym *s) { return s->shape >= SH_FLOAT && s->shape <= SH_VEC4 && (s->prec == P_LOW || s->prec == P_MED); }

static Sym *findSym(Rx *R, int a, int b)
{
    for (int d = R->d; d >= 0; d--)
        for (int k = R->sc[d].n - 1; k >= 0; k--) {
            Sym *s = &R->sc[d].s[k];
            if (s->b - s->a == b - a && !memcmp(R->src + s->a, R->src + a, (size_t)(b - a))) return s;
        }
    return 0;
}

static int addSym(Rx *R, int a, int b, int shape, int prec, int isArray)
{
    Scope *sc = &R->sc[R->d];
    if (sc->n >= MAXSYM) return -1;
    sc->s[sc->n].a = a; sc->s[sc->n].b = b;
    sc->s[sc->n].shape = shape; sc->s[sc->n].prec = prec; sc->s[sc->n].isArray = isArray;
    sc->n++;
    return 0;
}

/* index of the ')' matching the '(' at open; -1 if unbalanced */
static int matchParen(const Lex *L, int open)
{
    int d = 0;
    for (int k = open; k < L->n; k++) {
        if (isch(L, k, '(')) d++;
        else if (isch(L, k, ')') && --d == 0) return k;
    }
    return -1;
}

static int matchBracket(const Lex *L, int open)
{
    int d = 0;
    for (int k = open; k < L->n; k++) {
        if (isch(L, k, '[')) d++;
        else if (isch(L, k, ']') && --d == 0) return k;
    }
    return -1;
}

/* first token at or after j that terminates an expression at depth sd:
   ';' ',' ')' '{' '}' */
static int findExprEnd(const Lex *L, int j, int sd)
{
    for (; j < L->n; j++)
        if (L->t[j].kind == 1 && L->t[j].depth == sd) {
            char c = L->src[L->t[j].a];
            if (c == ';' || c == ',' || c == ')' || c == '{' || c == '}') return j;
        }
    return L->n;
}

static int step(Rx *R, const Lex *L, int i);

/* i: a word token. Returns 0 (not an assignment we handle), -1 (decline), or
   the token index of the assignment operator; *lvEnd = token after the lvalue,
   *kind = 1 plain, 2 array element, 3 swizzle (*count = components). */
static int findAssign(const Lex *L, int i, int *lvEnd, int *kind, int *count)
{
    int j = i + 1;
    *lvEnd = i + 1;                          /* plain lvalue unless a postfix part extends it */
    *kind = 1; *count = 0;
    if (j >= L->n) return 0;
    while (j < L->n) {                       /* postfix parts: [expr] and .swizzle */
        if (isch(L, j, '[')) {
            int close = matchBracket(L, j);
            if (close < 0) return -1;
            *lvEnd = close + 1;
            *kind = 2;
            j = close + 1;
        } else if (isch(L, j, '.')) {
            if (j + 1 >= L->n || L->t[j + 1].kind != 0) return -1;
            int sa = L->t[j + 1].a, sb = L->t[j + 1].b, n = 0, ok = 1;
            for (int p = sa; p < sb; p++) {
                char c = L->src[p];
                if (c == 'x' || c == 'y' || c == 'z' || c == 'w' || c == 'r' || c == 'g' || c == 'b' || c == 'a') n++;
                else { ok = 0; break; }
            }
            if (!ok || n < 1 || n > 4) return -1;
            *lvEnd = j + 2;
            *kind = 3; *count = n;
            j = j + 2;
        } else {
            break;
        }
    }
    if (j >= L->n) return 0;
    if (isch(L, j, '=')) return j;
    if (L->t[j].kind == 1 && L->t[j].b - L->t[j].a == 2) {
        char c = L->src[L->t[j].a];
        if ((c == '+' || c == '-' || c == '*' || c == '/') && L->src[L->t[j].a + 1] == '=') return j;
    }
    return 0;
}

static int wrapAssign(Rx *R, const Lex *L, int i, int eq, int lvEnd, int kind, int count)
{
    Sym *sy = findSym(R, L->t[i].a, L->t[i].b);
    if (!sy || !quantizable(sy) || lvEnd <= i) { fl(R, L->t[i].b); return i + 1; }
    int shape = kind == 3 ? count : sy->shape;
    /* the expression ends at the assignment operator's own paren level, so an
       assignment inside a call argument stops at that call's ',' or ')' */
    int sd = L->t[eq].depth;
    int exprStart = eq + 1, exprEnd = findExprEnd(L, exprStart, sd);
    if (exprEnd <= exprStart || exprEnd >= L->n) { fl(R, L->t[i].b); return i + 1; }
    int plain = isch(L, eq, '=');
    fl(R, L->t[lvEnd - 1].b);                    /* the whole lvalue, verbatim */
    puts_(R, " = "); puts_(R, wrapName(shape)); puts_(R, "(");
    if (!plain) {                                /* x op= E  ->  x = pvr_qN(x op E) */
        char op[2] = { L->src[L->t[eq].a], 0 };
        oput(R, R->src + L->t[i].a, (size_t)(L->t[lvEnd - 1].b - L->t[i].a));
        puts_(R, " "); oput(R, op, 1); puts_(R, " ");
    }
    R->cp = (size_t)L->t[exprStart].a;           /* skip the original operator text */
    oput(R, R->src + L->t[exprStart].a, (size_t)(L->t[exprEnd].a - L->t[exprStart].a));
    puts_(R, ")");
    R->cp = (size_t)L->t[exprEnd].a;
    return exprEnd;
}

static int precisionStmt(Rx *R, const Lex *L, int i)
{
    if (i + 2 < L->n && L->t[i + 1].kind == 0 && L->t[i + 2].kind == 0) {
        int p = precWord(L, i + 1);
        if (p && weq(L, i + 2, "float")) R->sc[R->d].defPrec = p;
    }
    int j = i;
    while (j < L->n && !isch(L, j, ';')) j++;
    if (j >= L->n) return -1;
    fl(R, L->t[j].b);
    return j + 1;
}

static int returnStmt(Rx *R, const Lex *L, int i)
{
    int sd = L->t[i].depth;
    if (!(R->fshape >= SH_FLOAT && R->fshape <= SH_VEC4) || (R->fprec != P_LOW && R->fprec != P_MED)) {
        fl(R, L->t[i].b);
        return i + 1;
    }
    int exprStart = i + 1;
    if (exprStart >= L->n || isch(L, exprStart, ';')) { fl(R, L->t[i].b); return i + 1; }
    int exprEnd = findExprEnd(L, exprStart, sd);
    if (exprEnd <= exprStart || exprEnd >= L->n) { fl(R, L->t[i].b); return i + 1; }
    fl(R, L->t[i].b);
    puts_(R, " "); puts_(R, wrapName(R->fshape)); puts_(R, "(");
    R->cp = (size_t)L->t[exprStart].a;
    oput(R, R->src + L->t[exprStart].a, (size_t)(L->t[exprEnd].a - L->t[exprStart].a));
    puts_(R, ")");
    R->cp = (size_t)L->t[exprEnd].a;
    return exprEnd;
}

static int declOrFunc(Rx *R, const Lex *L, int i);

static int forStmt(Rx *R, const Lex *L, int i)
{
    if (!(i + 1 < L->n && isch(L, i + 1, '('))) { fl(R, L->t[i].b); return i + 1; }
    fl(R, L->t[i + 1].b);
    int j = i + 2;
    if (j < L->n && isch(L, j, ';')) { fl(R, L->t[j].b); j++; }
    else if (j < L->n && L->t[j].kind == 0 && (isQualWord(L, j) || isTypeWord(L, j))) {
        j = declOrFunc(R, L, j);
        if (j < 0) return -1;
    } else {
        int lv, kind, count, r = findAssign(L, j, &lv, &kind, &count);
        if (r < 0) return -1;
        if (r > 0) j = wrapAssign(R, L, j, r, lv, kind, count);
        else while (j < L->n && !isch(L, j, ';')) { fl(R, L->t[j].b); j++; }
        if (j < L->n && isch(L, j, ';')) { fl(R, L->t[j].b); j++; } else return -1;
    }
    while (j < L->n && !isch(L, j, ';')) { fl(R, L->t[j].b); j++; }
    if (j < L->n && isch(L, j, ';')) { fl(R, L->t[j].b); j++; } else return -1;
    while (j < L->n && !isch(L, j, ')')) {
        if (L->t[j].kind == 0) {
            int lv, kind, count, r = findAssign(L, j, &lv, &kind, &count);
            if (r < 0) return -1;
            if (r > 0) { j = wrapAssign(R, L, j, r, lv, kind, count); continue; }
        }
        fl(R, L->t[j].b); j++;
    }
    if (j < L->n && isch(L, j, ')')) { fl(R, L->t[j].b); return j + 1; }
    return -1;
}

static int declOrFunc(Rx *R, const Lex *L, int i)
{
    int j = i, prec = P_NONE;
    while (j < L->n && L->t[j].kind == 0 && isQualWord(L, j)) {
        int p = precWord(L, j);
        if (p) prec = p;
        j++;
    }
    if (j >= L->n || L->t[j].kind != 0 || !isTypeWord(L, j)) { fl(R, L->t[i].b); return i + 1; }
    int shape = shapeOf(L, j);
    j++;
    if (j >= L->n || L->t[j].kind != 0 || isQualWord(L, j) || isTypeWord(L, j)) { fl(R, L->t[i].b); return i + 1; }
    int nameTok = j;                             /* the name */
    j++;
    if (weq(L, nameTok, "pvr_f16") || weq(L, nameTok, "pvr_f16v2") ||
        weq(L, nameTok, "pvr_f16v3") || weq(L, nameTok, "pvr_f16v4"))
        return -1;                               /* a user definition of our helpers would collide */
    if (j < L->n && isch(L, j, '(')) {           /* function definition or prototype */
        int close = matchParen(L, j);
        if (close < 0) return -1;
        R->pendN = 0;
        int k = j + 1;
        while (k < close) {
            int pprec = P_NONE;
            while (k < close && L->t[k].kind == 0 && isQualWord(L, k)) {
                int p = precWord(L, k);
                if (p) pprec = p;
                k++;
            }
            if (k >= close || L->t[k].kind != 0 || !isTypeWord(L, k)) return -1;
            int pshape = shapeOf(L, k); k++;
            int hasName = 0, pa = 0, pb = 0;
            if (k < close && L->t[k].kind == 0 && !isQualWord(L, k) && !isTypeWord(L, k)) {
                pa = L->t[k].a; pb = L->t[k].b; hasName = 1; k++;
            }
            if (hasName && k < close && isch(L, k, '[')) {
                k = matchBracket(L, k);
                if (k < 0) return -1;
            }
            if (pshape >= SH_FLOAT && pshape <= SH_VEC4 && hasName) {
                if (pprec == P_NONE) pprec = R->sc[R->d].defPrec;
                if (R->pendN >= MAXSYM) return -1;
                R->pend[R->pendN].a = pa; R->pend[R->pendN].b = pb;
                R->pend[R->pendN].shape = pshape; R->pend[R->pendN].prec = pprec; R->pend[R->pendN].isArray = 0;
                R->pendN++;
            }
            if (k < close && isch(L, k, ',')) k++;
            else if (k < close) return -1;
        }
        R->fshape = shape;
        R->fprec = (shape >= SH_FLOAT && shape <= SH_VEC4) ? (prec ? prec : R->sc[R->d].defPrec) : P_NONE;
        if (close + 1 < L->n && isch(L, close + 1, '{')) { fl(R, L->t[close].b); return close + 1; }
        if (close + 1 < L->n && isch(L, close + 1, ';')) { fl(R, L->t[close + 1].b); R->pendN = 0; return close + 2; }
        return -1;
    }
    /* variable declarators: the first name is already in hand */
    int k = nameTok;
    for (;;) {
        if (k >= L->n || L->t[k].kind != 0 || isQualWord(L, k) || isTypeWord(L, k)) return -1;
        int va = L->t[k].a, vb = L->t[k].b; k++;
        int arr = 0;
        if (k < L->n && isch(L, k, '[')) {
            k = matchBracket(L, k);
            if (k < 0) return -1;
            arr = 1; k++;
        }
        int hasInit = 0, initStart = 0, initEnd = 0;
        if (k < L->n && isch(L, k, '=')) {
            hasInit = 1; initStart = k + 1;
            initEnd = findExprEnd(L, initStart, L->t[k].depth);
            if (initEnd <= initStart || initEnd >= L->n) return -1;
        }
        int eff = (shape >= SH_FLOAT && shape <= SH_VEC4) ? (prec ? prec : R->sc[R->d].defPrec) : P_NONE;
        if (addSym(R, va, vb, shape, eff, arr)) return -1;
        if (hasInit && (eff == P_LOW || eff == P_MED)) {
            fl(R, L->t[k].b);                    /* through '=' */
            puts_(R, " "); puts_(R, wrapName(shape)); puts_(R, "(");
            R->cp = (size_t)L->t[initStart].a;
            oput(R, R->src + L->t[initStart].a, (size_t)(L->t[initEnd].a - L->t[initStart].a));
            puts_(R, ")");
            R->cp = (size_t)L->t[initEnd].a;
        }
        k = hasInit ? initEnd : k;
        if (k < L->n && isch(L, k, ',')) { k++; continue; }
        if (k < L->n && isch(L, k, ';')) { fl(R, L->t[k].b); return k + 1; }
        return -1;
    }
}

static int step(Rx *R, const Lex *L, int i)
{
    if (L->t[i].kind == 1) {
        char c = L->src[L->t[i].a];
        if (c == '{') {
            if (R->d + 1 >= MAXSCOPE) return -1;
            R->d++;
            memset(&R->sc[R->d], 0, sizeof(Scope));
            R->sc[R->d].defPrec = R->sc[R->d - 1].defPrec;
            for (int p = 0; p < R->pendN; p++)
                if (addSym(R, R->pend[p].a, R->pend[p].b, R->pend[p].shape, R->pend[p].prec, R->pend[p].isArray)) return -1;
            R->pendN = 0;
            R->brace++;
            fl(R, L->t[i].b);
            return i + 1;
        }
        if (c == '}') {
            if (R->d > 0) R->d--;
            R->brace--;
            if (R->brace <= 0) R->fshape = SH_OTHER;
            fl(R, L->t[i].b);
            return i + 1;
        }
        fl(R, L->t[i].b);
        return i + 1;
    }
    if (weq(L, i, "struct")) return -1;   /* structs are outside the v1 subset */
    if (weq(L, i, "precision")) return precisionStmt(R, L, i);
    if (weq(L, i, "return")) return returnStmt(R, L, i);
    if (weq(L, i, "for")) return forStmt(R, L, i);
    if (isQualWord(L, i) || isTypeWord(L, i)) return declOrFunc(R, L, i);
    int lv, kind, count, r = findAssign(L, i, &lv, &kind, &count);
    if (r < 0) return -1;
    if (r > 0) return wrapAssign(R, L, i, r, lv, kind, count);
    fl(R, L->t[i].b);
    return i + 1;
}

/* Byte offset of the first real token: after leading blank lines, comments and
   preprocessor lines, so #version/#extension stay ahead of the preamble. */
static int firstToken(const char *s)
{
    int i = 0;
    for (;;) {
        while (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n') i++;
        if (s[i] == '/') {
            if (s[i + 1] == '/') { while (s[i] && s[i] != '\n') i++; continue; }
            if (s[i + 1] == '*') {
                i += 2;
                while (s[i] && !(s[i] == '*' && s[i + 1] == '/')) i++;
                i += s[i] ? 2 : 1;
                continue;
            }
        }
        if (s[i] == '#') { while (s[i] && s[i] != '\n') i++; continue; }
        return i;
    }
}

static char *rewrite(const char *src, int vertex)
{
    Lex L;
    lex(&L, src);
    if (L.n <= 0) return 0;
    Rx R;
    memset(&R, 0, sizeof R);
    R.src = src;
    R.cap = strlen(src) + strlen(PVR_F16_GLSL) + 256;
    R.b = (char *)malloc(R.cap);
    if (!R.b) return 0;
    int at = firstToken(src);
    oput(&R, src, (size_t)at);
    oput(&R, PVR_F16_GLSL, strlen(PVR_F16_GLSL));
    R.cp = (size_t)at;
    R.sc[0].defPrec = vertex ? P_HIGH : P_NONE;
    for (int i = 0; i < L.n;) {
        i = step(&R, &L, i);
        if (i < 0) { free(R.b); return 0; }
    }
    fl(&R, (int)strlen(src));
    if (R.fail) { free(R.b); return 0; }
    R.b[R.n] = 0;
    return R.b;
}

char *pvr_quantize_fragment(const char *src) { return rewrite(src, 0); }
char *pvr_quantize_vertex(const char *src) { return rewrite(src, 1); }
