// Reports the CPU surface the WinCE guest can see — the user-mode facts the
// unit's apps and kernel read: core count, processor type, timer frequency,
// OS version. Companion to gltest.cpp; log: \Temp\cputest.log
#include <windows.h>
#include <stdio.h>

static FILE *out; static int failed, total;
static void check(const char *w, bool ok, const char *extra = "")
{ ++total; if (!ok) ++failed; fprintf(out, "%s %s %s\n", ok ? "ok  " : "FAIL", w, extra); fflush(out); }

int WINAPI WinMain(HINSTANCE, HINSTANCE, LPWSTR, int)
{
    FILE *f = fopen("\\Temp\\cputest.log", "w");
    out = f;

    SYSTEM_INFO si; GetSystemInfo(&si);
    fprintf(f, "dwNumberOfProcessors: %lu\n", si.dwNumberOfProcessors);
    fprintf(f, "dwProcessorType: %lu\n", si.dwProcessorType);
    check("dwNumberOfProcessors >= 1", si.dwNumberOfProcessors >= 1);
    check("dwProcessorType is set", si.dwProcessorType != 0);

    LARGE_INTEGER qpf; BOOL qpfOk = QueryPerformanceFrequency(&qpf);
    fprintf(f, "QueryPerformanceFrequency: %I64u Hz (ok %u)\n", qpfOk ? (unsigned __int64)qpf.QuadPart : 0, qpfOk);
    check("QueryPerformanceFrequency returns a nonzero rate", qpfOk && qpf.QuadPart > 0);

    OSVERSIONINFOW vi; memset(&vi, 0, sizeof vi); vi.dwOSVersionInfoSize = sizeof vi;
    BOOL verOk = GetVersionExW(&vi);
    fprintf(f, "GetVersionEx: %u.%u build %u platform %u (ok %u)\n",
            verOk ? vi.dwMajorVersion : 0, verOk ? vi.dwMinorVersion : 0,
            verOk ? vi.dwBuildNumber : 0, verOk ? vi.dwPlatformId : 0, verOk);
    check("GetVersionEx reports WinCE", verOk && vi.dwPlatformId == VER_PLATFORM_WIN32_CE);

    fprintf(f, "%d of %d checks failed\n", failed, total); fflush(out);
    fclose(f);
    return failed;
}
