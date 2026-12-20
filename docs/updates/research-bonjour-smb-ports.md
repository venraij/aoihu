# Research: Bonjour/mDNS `_smb._tcp.local` discovery → SMB port 139

Written 2026-12-15 (research deleg_18960bcd was interrupted by an overnight
model stall; its saved sources under `artifacts/research_sources/bonjour/`
were complete enough to finish the job). Local measurements on 2026-12-15
supplement. Status labels: PROVEN = source or local test shown; CLAIM = source
silent or indirect.

## Q1 — Who speaks Bonjour, and why does a 2013-era Volvo query it?

- Bonjour is the Apple implementation of multicast DNS (mDNS/DNS-SD): clients
  multicast a query (`QM`/`PTR (QM)?`) to 224.0.0.251:5353; every responder on
  the link answers. Sources: `apple_bonjour_*.txt`, `apple_dns_discovery_api_intro.txt`,
  `dns_sd_web_browsers.txt` (service-type list includes `_smb._tcp` — the
  classic LAN file-sharing service). PROVEN.
- Not just Apple: the DNS-SD spec is cross-platform; Linux's avahi implements
  browsing, and on 2026-12-15 the local avahi-0.9rc2 **rejects** `_smb._tcp.local`
  ("Invalid service type") — SMB type dropped in that build. PROVEN locally.
- **Qt link:** the IHU runs Qt 5.1.1 (`sensus-sdk` docs; `QtVersionRequirement=511`).
  Qt's QQ23 Bonjour browse module (`qt_qq23_bonjour.txt`, 159 mentions) implements
  exactly this query style — including the 7-service PTR(QM) scan observed in
  `ihu-20261213-173058.pcap`. QQ23 arrived ~Qt 5.2, so a stock 5.1.1 lacks it;
  Volvo's private Qt build most likely bundles a backport. CLAIM (strong).
- Vista-era Windows SMB auto-discovery: `ms_vista_sharing_discovery.txt` /
  `ms_vista_networking_goodies2.txt` describe Vista/7 SMB sharing UIs; a Bonjour
  tie-in is often attributed to them but the saved pages do not contain the word —
  treat "Windows SMB GUI speaks Bonjour" as CLAIM, not needed for our plan.

## Q2 — How an answer resolves

- Answer records: PTR (instance name) + TXT additional fields ("text (TXT)
  record contains additional data needed to resolve or use the service"; often
  empty) — from `apple_bonjour_operations.txt`. The client then resolves the
  instance name through ordinary DNS — so a MITM DNS relay sitting between
  query and connect is squarely in the chain. PROVEN (spec) + PROVEN (our
  relay answers 1:1, see traffic-sweep doc).
- Bonjour file-share TXT convention `port=NNN`: used by avahi/dns-sd browsers
  (`dns_sd_web_browsers.txt`). We emit `port=139` + `path=/` to cover both
  TXT-port and fixed-139 client styles. PROVEN (we emit), CLAIM (client reads it).
- **ANSWER wire layout PROVEN byte-for-byte 2026-12-15** — ground truth is
  our OWN avahi's answer packet (`A-20261214-213006.pcap` pkt 2: Chrome
  `_kdeconnect.udp.local` + Passim `_cache._tcp.local`, sent `10.42.0.1.5353 >
  224.0.0.251.5353`): record = `NAME TERM TYPE(1) CLASS(2) TTL(4) RDLEN(2)
  RDATA` (TXT: type `0x0c`, class `0x0001`, ttl 4500), header flags `0x8400`
  (AA|RD), `qd=0 an=N`. `tools/mdns_responder.py` emits exactly this layout
  (PTR type `0x21`; TXT as above; ttl 120).
- **RFC1035 MESSAGE COMPRESSION PROVEN** in the car's boot QM packet
  (`ihu-20261213-173058.pcap`, decoded 2026-12-15): only `_ftp._tcp.local`
  is spelled out; `_nfs/_smb/_afpovertcp/_sftp-ssh/_webdavs/_webdav` are
  first-label + a 2-byte 0xC0 pointer (offset `0x11` = `_tcp` inside the
  first name), each record `NAME TERM TYPE(1) CLASS(2)` with CLASS=`0x0001`
  (QM). A naive full-name substring match NEVER fires on these bytes — the
  responder now walks compressed questions (unit-tested on the real bytes).
- Fedora multicast, measured 2026-12-15: kernel refuses IPv4 multicast
  JOINs (ENODEV via socket), but a plain UDP packet with destination
  224.0.0.251 traverses the LAN fine — PROVEN by that very avahi answer
  packet above (`10.42.0.1 > 224.0.0.251` from our own box). No JOIN needed.

## Q3 — The SMB channel: port 139, dialect, serving it

- SMB session service = **TCP 139** (NetBIOS-over-TCP "session services" port
  table): PROVEN in `ms_netbios_over_tcpip.txt` (`smb session: 139`).
- Legacy SMB1 client first message = 70-byte COM_NEGOTIATION request listing
  dialect candidates ("LM","Win9xNT","WinNTNT","Win2KNT","WinXPNT","Windows…","NT LM 0x02").
  WinCE-era stacks send SMB1/NTLM. CLAIM (protocol era) — **our
  `tools/smb_dialect_probe.py` settles it from the wire**: the exact
  dialect list the IHU offers will be logged on first connect.
- **Serving SMB1 from this Fedora box:** samba-4.25.3 `smbd -b` shows
  `WITH_SMB1SERVER`; samba 4.11 deprecated/disabled SMB1 by default, 4.16 removed
  only the pre-`NT LM 0x02` dialects (`samba_release_notes_4_16/4_25.html`).
  `server protocol`/`smb-port` are **unknown parameters** in 4.25.3 (testparm +
  runtime log); the knob that parses is `server min protocol = NT1`. PROVEN.
  Serving as root required (corepath under /var/log/samba) —
  `tools/tests/smb1_capability_check.sh` (sudo) runs smbd on :139 and connects
  with pysmb (venv `lab/.venv-smb1`, SMB1-era client) to prove the handshake.
  pysmb is CLIENT-only; there is no SMB1 python server on PyPI (`smbserver` absent) —
  if smbd's dialects don't match the IHU's offer, we hand-write SMB1 negotiation
  in `smb_dialect_probe.py` (+ `--reply-negotiate` stub shipped 2026-12-15, UNTESTED).

## Q4 — Lab wiring (round 2)

`scripts/variant-e-bonjour-smb.sh` (sudo, user's shell): AP + forwarding + DNAT
:53 (both proto) and :139 → our listeners, mdns_responder on :5353 answering the
7-service scan with PTR IHUShare + TXT port=139, DNS relay seeded A→us (so
`IHUShare._smb._tcp.local` resolves back to us), smb_dialect_probe on :139,
tcpdump E-*.pcap. Self-check without the car: `tools/tests/round2_readiness.sh`
— mDNS round-trip 164 B QR answer (PTR→IHUShare._smb._tcp.local, qd=7 an=3) and
probe capture — both PROVEN on 2026-12-15.

Decisive events in the pcap, in order: (1) our answer packet `* > ff02::fb:5353`
from 10.42.0.1 present, (2) DNS query for `IHUShare._smb._tcp.local`, (3) TCP
SYN from the car lease to `<us>:139`, (4) negotiation bytes in smb139.log.
The re-arm lever (fuse 36002-3 pull+refit, 30 s) stays UNVERIFIED until tried.
