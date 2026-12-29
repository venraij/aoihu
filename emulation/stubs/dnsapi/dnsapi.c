/* Stand-in for dnsapi.dll, which the public CE 7 kernel image leaves out and Qt5Network
   imports. Every lookup fails, which is right for a VM without a network. Bench only. */
#include <windows.h>

LONG WINAPI DnsQuery_W(LPCWSTR name, WORD type, DWORD options, void *servers, void **results, void **reserved)
{
    if (results) *results = NULL;
    return 9002; /* DNS_ERROR_RCODE_SERVER_FAILURE */
}

void WINAPI DnsRecordListFree(void *list, int kind)
{
}
