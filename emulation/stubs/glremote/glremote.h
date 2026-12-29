// Shared between the CE client DLLs and glhost: a block of guest RAM.
//
// The client commits GLR_PAGES pages and tags each one. glhost scans the VM's RAM
// for the tags and maps the scattered physical pages into one contiguous view, so
// no CE driver or fixed address is needed.
//   page 0           Control
//   GLR_CMD bytes    command stream: { u32 op, u32 payload bytes, payload }...
//   GLR_REPLY bytes  results and finished frames
#ifndef GLREMOTE_H
#define GLREMOTE_H

#define GLR_MAGIC0 0x31524C47u
#define GLR_MAGIC1 0xB07DC0DEu
#define GLR_PAGE 4096
#define GLR_CMD (8 << 20)
#define GLR_REPLY (8 << 20)
#define GLR_PAGES (1 + (GLR_CMD + GLR_REPLY) / GLR_PAGE)

typedef struct {
    unsigned magic0, magic1, nonce, index, total;
} GlrTag;

typedef struct {
    GlrTag tag;
    unsigned ack;      // host: nonce once mapped
    unsigned cmdBytes; // client: valid bytes in the command stream
    unsigned cmdSeq;   // client: bumped to submit
    unsigned doneSeq;  // host: set to cmdSeq when finished
    unsigned bye;      // client: exiting
} GlrControl;

enum {
#include "ops.inc"
    OP_CreateContext, // id, share id
    OP_DestroyContext,// id
    OP_MakeCurrent,   // context id, surface id, w, h, colour bits
    OP_DestroySurface,// id
    OP_Swap,          // -> w*h BGRA, bottom-up
    OP_DrawClient     // mode, first, count, index type (0 = arrays), index bytes, n, {attrib, data}..., indices
};

#endif
