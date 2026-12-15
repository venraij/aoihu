# The IHU's boot-time Bonjour scan for network file services (mDNS `_smb._tcp.local`)

**Domain:** how the unit itself asks for LAN file servers, and what a responder
must send back — the open cell `docs/apps/sensus-app-sdk.md` flags for its
WiFi deploy path ("no SMB (:139) … we do not have a car-side enablement step").

## PROVEN — the unit queries Bonjour at boot

Captured on a unit's own network (2026-12-13): the IHU multicasts **one
multicast-DNS packet** to `224.0.0.251:5353` per boot containing **seven
questions**: `_ftp`, `_nfs`, `_smb`, `sftp-ssh`, `_afpovertcp`, `_webdav`,
`_webdavs` (each `. _tcp . local`) — the classic LAN file-server discovery
scan (service types per DNS-SD: <https://dns-sd.org/docs/web-browser.pdf> §9.4,
which lists `_smb._tcp` among the file-share types).

The packet uses **RFC 1035 message compression**: only `_ftp._tcp.local` is
spelled out; every other name is its first label followed by a 2-byte
`0xC0`-prefixed pointer (16-bit byte offset into the message — `0x0011` = the
`_tcp` label of the first name). Each question record is
`NAME terminator TYPE(1 B = 0x0c) CLASS(2 B = 0x0001)` with **no TTL/RDLEN**.
A responder or analyst that substring-matches full names **never fires** on
these bytes — walk the pointers. (Format per RFC 1001/1002/1035 and the
Bonjour operations doc <https://developer.apple.com/library/archive/documentation/NetworkingInternet/Conceptual/NetworkingTopics/Articles/UsingmDNSResponder.html>.)

Why a Windows-era car speaks it: Bonjour is the cross-platform mDNS/DNS-SD
query style; the unit's Qt (5.1.1 per `docs/apps/sensus-app-sdk.md`) has a
browse module in this exact style (QQ23 arrived ~5.2 — a bundled backport is
**inferred**, the observed packet itself is proven). Vista/7-era SMB sharing
UIs are the same family; attribution to the IHU stack is **claim**, not needed.

## PROVEN — the answer wire format (byte-verified against avahi)

Ground truth: on a capture 2026-12-14, our laptop's own avahi answered the
same multicast (`10.42.0.1.5353 > 224.0.0.251.5353`) — a genuine bonjour
**ANSWER**: header = tid echo + flags **`0x8400` (AA|RD)** + `qd=0 an=N`;
record = `NAME terminator TYPE(1) CLASS(2) TTL(4) RDLEN(2) RDATA`
(TXT: type `0x0c` class `0x0001`). `tools/mdns_responder.py` emits exactly this
layout for `_smb._tcp.local`: PTR → instance name + TXT `port=139`, `path=/`
(the DNS-SD TXT `port=` convention browsers use for file shares).

Note (tooling, PROVEN on Fedora 42): the stock avahi (0.9rc2) **refuses**
`_smb._tcp.local` as a service type ("Invalid service type") — you need a
raw responder, hence the tool. IPv4 multicast **group JOINs** are refused
(ENODEV) on this kernel, but plain UDP packets with destination `224.0.0.251`
still traverse the WLAN both ways (the avahi packet above is that proof on
the wire).

## PROVEN — what "SMB" means port-wise

NetBIOS-over-TCP service ports (Microsoft docs,
<https://learn.microsoft.com/en-us/windows/win32/devnet/protocols-for-terminal-and-client-without-names-servers>
/ "NetBIOS over TCP/IP"): SMB session service = **TCP 139** (nativesession 140,
nameserver 8006). So `TXT port=139` and a fixed 139 client agree: a client
that discovered `_smb._tcp` dials `instance:139` and starts SMB1
COM_NEGOTIATION (70-byte dialect list). The IHU's exact dialect offer is
**open** — settle it from the wire by logging first bytes on :139 before
serving anything.

Responder-side reality (modern Fedora samba 4.25, PROVEN): SMB1 is compiled in
(`smbd -b` → `WITH_SMB1SERVER`) but **disabled by default since samba 4.11**
(4.16 removed only the pre-`NT LM 0x02` dialects); the knob that parses is
`server min protocol = NT1` (old `server protocol`/`smb-port` are unknown
parameters), and `smbd` needs root (corepath under `/var/log/samba`).

## The intended chain (mechanism proven, the unit's behaviour open)

1. Boot scan → our responder answers `_smb._tcp.local` PTR `IHUShare…` + TXT
   `port=139`.
2. Bonjour resolves the instance name via **wide-area DNS** (RFC 1001 §
   "Wide-area name resolution" — the client queries the instance name with
   ordinary DNS; on a network you administer, your resolver's answer decides
   where the client connects).
3. Client opens TCP 139 → SMB negotiation.

**OPEN cells:** whether this unit's bonjour implementation accepts an
off-spec-style answer and *acts* on it (mounts a share / dials 139 — never yet
exercised against the unit; answer + chain are wired, the decisive observation
is a boot run away); whether a reboot re-arms the scan (EEL fuse pull
suggestion, unverified); whether engineering mode exposes the same SMB path
via the known `192.168.10.127` telnet address (see OpenIHU deliverables list,
community-claimed only). Until closed, this is a candidate owner-side path
for §5.1 in `docs/apps/sensus-app-sdk.md`, not an approved one.

## Scope and legal stance

All measurements were made on the **owner's own vehicle**, on a wireless
network the owner administers, reading the unit's **own open-standards
behaviour** (Bonjour/mDNS is RFC 1001/1002; the scan and its answer format
are published protocol, and the tool only *answers* it). Nothing here
modifies the vehicle, bypasses any vehicle safety or technical protection
measure, touches driving systems, or redistributes Volvo/HERE content — same
stance as the **Legal** note in `tools/README.md`. This documents interoperability
the unit already performs at boot; whether to publish further tooling along
this path remains an explicit decision.

## Tooling

| Tool | Role |
|---|---|
| `tools/mdns_responder.py` | raw mDNS responder: walks compressed questions, answers `--watch`ed service types in avahi-verified layout; logs every query/answer to `artifacts/network/mdns.log` |
| `tools/tests/test_mdns_responder.py` | unit-tests the walker + answer against the unit's ACTUAL captured packet bytes (7 compressed names; answer header/records parse back EOF-exact) |

Run as root on the car's network gateway host (`--port 5353` default); the
pcap around any test is the arbiter — look for packets from your host to
`224.0.0.251:5353`, DNS queries for the instance name, then TCP SYNs to
:139.
