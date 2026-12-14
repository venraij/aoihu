/* vbf_lzss.c — decoder for the Volvo VBF 0x10 codec: standard Haruhiko Okumura
   LZSS, EI=10 (1024 window), EJ=4 (match len = 2..17), buffer init ' ',
   terminator flag-0 + 10 zero bits. Computes CRC-16 CCITT-FALSE (poly 0x1021,
   init 0xFFFF) over the DECOMPRESSED output and prints it.
   Build: gcc -O2 -o vbf_lzss vbf_lzss.c
   Usage: vbf_lzss <compressed-file> [decoded-out] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int bitbuf, bitnum;
static unsigned char *in;
size_t inpos, inlen;

int getbit(void) {
    if (bitnum == 8) {
        if (inpos >= inlen) { bitbuf = 0; } else bitbuf = in[inpos++];
        bitnum = 0;
    }
    return (bitbuf & (128 >> bitnum++)) ? 1 : 0;
}
int getbits(int n) {
    int x = 0;
    for (int i = 0; i < n; i++) x = (x << 1) | getbit();
    return x;
}

#define EI 10
#define EJ 4
#define N (1 << EI)

unsigned short crc_table[256];
void mk_crc(void) {
    for (int i = 0; i < 256; i++) {
        unsigned short c = (unsigned short)i << 8;
        for (int k = 0; k < 8; k++)
            c = (c & 0x8000) ? (unsigned short)((c << 1) ^ 0x1021) : (unsigned short)(c << 1);
        crc_table[i] = c;
    }
}
unsigned short crc_up(unsigned short crc, unsigned char x) {
    return (unsigned short)(((crc << 8) & 0xFFFF) ^ crc_table[((crc >> 8) ^ x) & 0xFF]);
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s comp [out]\n", argv[0]); return 2; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror("open"); return 1; }
    fseek(f, 0, SEEK_END); inlen = (size_t)ftell(f); fseek(f, 0, SEEK_SET);
    in = (unsigned char *)malloc(inlen ? inlen : 1);
    if (fread(in, 1, inlen, f) != inlen) { perror("read"); return 1; }
    fclose(f);

    FILE *out = argc > 2 ? fopen(argv[2], "wb") : NULL;
    mk_crc();

    unsigned char buf[N];
    memset(buf, ' ', N);
    int r = 0;
    unsigned short crc = 0xFFFF;
    size_t nout = 0;
    long long nmatch = 0, nlit = 0;
    unsigned long long maxback = 0;
    bitnum = 8;

    for (;;) {
        int flag = getbit();
        if (flag) {
            int c = getbits(8);
            if (inpos > inlen && bitnum == 0) break;
            buf[r] = (unsigned char)c; r = (r + 1) & (N - 1);
            if (out) putc(c, out);
            crc = crc_up(crc, (unsigned char)c);
            nout++; nlit++;
        } else {
            int p = getbits(EI);
            if (p == 0) break;
            int l = getbits(EJ);
            nmatch++;
            if ((unsigned long long)p > maxback) maxback = p;
            for (int k = 0; k <= l + 1; k++) {
                unsigned char c = buf[(p - 1 + k) & (N - 1)];
                buf[r] = c; r = (r + 1) & (N - 1);
                if (out) putc((char)c, out);
                crc = crc_up(crc, c);
                nout++;
            }
        }
        if (inpos > inlen + 8) break; /* safety: stream exhausted */
    }
    if (out) fclose(out);
    fprintf(stderr, "decoded %zu B  (literals %lld matches %lld) maxback %llu  crc16=%04X\n",
            nout, nlit, nmatch, maxback, crc);
    return 0;
}
