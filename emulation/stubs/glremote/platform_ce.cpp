// CE side of the remote GL driver, linked into libGLESv2.dll: memory, locking,
// per-thread contexts, and the small C bridge libEGL.dll uses.
#include <windows.h>
#include "client.h"

static CRITICAL_SECTION lock;
static DWORD tls = TLS_OUT_OF_INDEXES;

void *glrAlloc(u32 bytes) { return VirtualAlloc(0, bytes, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE); }
u32 glrTicks() { return GetTickCount(); }
void glrSleep(u32 ms) { Sleep(ms); }
void glrBarrier() { static LONG x; InterlockedExchange(&x, 1); }
void glrLock() { EnterCriticalSection(&lock); }
void glrUnlock() { LeaveCriticalSection(&lock); }
Context *glrCurrent() { return (Context *)TlsGetValue(tls); }

GL int benchConnect(void) { glrLock(); bool ok = glrConnect(); glrUnlock(); return ok; }
GL Context *benchGetCurrent(void) { return glrCurrent(); }
GL void benchSetCurrent(Context *c) { glrLock(); glrForget(c); TlsSetValue(tls, c); glrUnlock(); }
GL void benchForget(Context *c) { glrLock(); glrForget(c); glrUnlock(); }
GL void benchRpc(u32 op, const u32 *args, u32 n) { Call c(op, n * 4); c.data(args, n * 4); }
// Hands the finished frame to fn straight from the shared block, saving a copy.
GL void benchSwap(void (*fn)(void *, const void *), void *arg) { Call c(OP_Swap, 0); const u32 *r = c.sync(); if (r == glrReply()) fn(arg, r); }

BOOL WINAPI DllMain(HANDLE, DWORD why, LPVOID)
{
    if (why == DLL_PROCESS_ATTACH) { InitializeCriticalSection(&lock); tls = TlsAlloc(); return tls != TLS_OUT_OF_INDEXES; }
    if (why == DLL_PROCESS_DETACH) glrBye();
    return TRUE;
}
