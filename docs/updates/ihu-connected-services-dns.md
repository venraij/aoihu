# The IHU's connected-services endpoints (DNS capture, 2026-12-13)

Date: 2026-12-13 · Target: our Volvo SPA car, joined to the laptop's own AP
(`10.42.0.1/24`, unit at `10.42.0.161`) · Method: `tools/ihu_sniff.py capture`
(tcpdump on `wlp195s0`) while the owner used the Software Center.
Capture kept at `artifacts/captures/ihu-20261213-173058.pcap` (23,893 B).

## TL;DR

| # | Claim | Status | Source |
|---|---|---|---|
| 1 | The unit resolves Volvo's connected-services hosts by name | **PROVEN (used)** | 223-packet capture: `cnep.volvocars.com` (40 q), `1.cep.eu.prod.c3.volvocars.com` (59 q), `cepsig.eu.prod.c3.volvocars.com` (28 q) |
| 2 | The naming scheme is `<service>.<region>.prod.c3.volvocars.com` | **PROVEN for the observed names, pattern is inference** | the two `c3` names above; "c3" = platform/gen token is an **inference**, unconfirmed |
| 3 | The resolver recurses itself: it queried AWS zone names `ns-1293.awsdns-33.org`, `ns-1786.awsdns-31.co.uk` and 19 root/authoritative servers (`192.33.4.12`, `198.41.0.4`, `192.5.5.241`, …) | **PROVEN** | same capture, `netcheck`-style host list |
| 4 | Nothing beyond DNS happened: **209 UDP, 7 ICMP, 0 TCP** | **PROVEN (bounded to this session)** | `ihu_sniff.py parse` proto counts (223 packets incl. 6 ARP + 1 IPv6 mDNS) |
| 5 | The unit also queried a DNS server **on our own network**, and 8 answers came back from `10.42.0.1:53` | **PROVEN (used)** | 37 queries `10.42.0.161:* > 10.42.0.1:53`, 8 replies `10.42.0.1:53 > 10.42.0.161:*` |
| 6 | The unit runs an mDNS/SSDP scan for LAN file servers (`_smb._tcp.local`, `_webdav._tcp.local`, `_ftp._tcp.local` …) | **PROVEN (used)** | IPv6 multicast packet `fe80::… > ff02::fb:5353 PTR (QM)? …` |
| 7 | Our AP, not the car, cut it off: ICMP `10.42.0.1 > 10.42.0.161: net <resolver> unreachable` | **PROVEN** | capture lines; the hotspot network has no route to the internet |
| 8 | That DNS is a **connectivity gate**, not app traffic: same 3 hostnames polled at ~1 s intervals, each query from a fresh source port, never promoted to TCP | **PROVEN (pattern), interpretation is inference** | per-name timing/source-port table below |

The 37/8 pair matters more than it looks: the unit already asks a DNS server
we own and consumes replies sent **from our address** — so this resolver build
does not fatally reject a reply whose source is not the server it queried. That
is the empirical basis for the interception plan in
docs/updates/ihu-inplace-access.md (and it means our DNS relay must answer
from `10.42.0.1:53`, which is exactly what `ihu_mitm.py dns` binds).

Split of the 209 UDP: 163 to external root servers, 37 to our host. The 6 ARP
lines are `who-has` in both directions (`10.42.0.161 is-at [MAC]`).

### The DNS traffic is a connectivity gate, not app traffic (2026-12-13)

Reading the pcap per name (from the same file):

| Queried name | Queries | Distinct source ports | Cadence |
|---|---|---|---|
| `1.cep.eu.prod.c3.volvocars.com` | 59 | **59** | median 1 s, span 69 s |
| `cnep.volvocars.com` | 40 | **40** | median 1 s, span 75 s |
| `ns-1786.awsdns-31.co.uk` | 34 | 34 | median 1 s |
| `ns-1293.awsdns-33.org` | 31 | 31 | median 1 s |
| `cepsig.eu.prod.c3.volvocars.com` | 28 | 28 | median 0 s, span 14 s (tight burst) |

Every query arrives from a **fresh ephemeral source port** — one resolver socket
per attempt — and the same three hostnames repeat at ~1 s intervals for 75 s.
That is a retry/poll loop, not service discovery: an app resolving its back-end
would ask once and cache. So the unit is asking *"is there an internet route
here?"*, gets `unreachable`, and never promotes to TCP. 0 TCP is the
*consequence* of a failed connectivity check, not a separate mystery.

Consequence for the interception plan (docs/updates/ihu-inplace-access.md pass 5):
answering the poll is the key that unlocks the app layer, and the poller only
needs **resolution to succeed** — it does not appear to validate that the answer
is Volvo's real server. An A record pointing at the laptop satisfies that.
Expect TCP to appear within ~1 s of the first good answer; if it doesn't, the
check is validating the answer content and the plan needs a real-IP answer
instead — that's the next branch to test, not a guess to assume.

## Reading

The Software Center path is: connectivity check (recursive DNS, UDP) → application
HTTPS/TCP. It died in step one because a `nmcli device wifi hotspot` network is
**islanded** — no uplink, so every resolver query came back from *our* host as
`unreachable`. The traffic pattern (see above) says step one is a *gate*: the
unit polls the same three hostnames at ~1 s intervals and never promotes to
TCP. So this session tells us nothing for or against telnet/SMB being bound on
the unit, and it does **not** yet prove the unit will do application networking
through a handed network — it only proves the gate is DNS-shaped and answerable.

## Use as a lever — now a tool: `tools/ihu_mitm.py`

The car's packets **depart** our island for external resolvers and we answer
`unreachable`; rewriting that answer instead of refusing it is DNS interception
(recipe in docs/updates/ihu-inplace-access.md pass 5: `stage --apply` →
`dns --seed` → `http` → `report`). Caveats:

1. the poller may validate *what* it resolves to, not just that it resolved —
   if a laptop A record doesn't unlock TCP, retry with `--rules` pinning the
   real public IPs, or forward the island to the real gateway instead;
2. `cepsig` (signature/update?) and `cnep`/`cep` are probably TLS — a plain
   HTTP listener on 443 will not satisfy a ClientHello; `cache.manifests.reloadedtech.com`
   is documented `http://` (docs/updates/sensus-update-tool-analysis.md §4), so manifests are the better first target;
3. after a good answer, re-capture with `tools/ihu_sniff.py capture` and look for
   TCP plus the SNI names — that is what proves the gate opened.

## Open

- What `cnep` / `cep` / `cepsig` serve, and whether any of it is unauthenticated
  (unproven; nothing beyond DNS was observed).
- Whether `c3` maps to IHU generation (inference only).
- Whether the unit's own LTE link carries the same queries (untested — capture
  the car's own network next time and compare).
- Whether the connectivity gate validates the *answer* (real IP vs any answer)
  or only that resolution succeeded — decides whether a laptop A record is
  enough, or `--rules` with real public IPs is required (docs/updates/
  ihu-inplace-access.md pass 5 experiment).
- Whether the gate is global or per-service: `cepsig` retried in a tight
  14 s burst while `cnep` kept polling — possibly separate checkers with
  their own success state (unproven).

## Traffic sweep 2026-12-14 — nine captures (`C-*`, `A-*`) + dns.log (173k rows)

New measurements, unit = `10.42.0.161` on our AP network:

- **The unit's cached nameserver survives across networks.** In the 21:39/21:50
  runs the car fired 168–234 UDP DNS queries at `172.20.10.1:53` — the *iPhone
  hotspot gateway from the earlier variant-A session* — while sitting on our
  `10.42.0.0/24`. The WinCE WLAN stack remembers DHCP's dnsmasq gateway; the
  `--dport 53 -s <island>` DNAT catches those queries anyway (answers 1:1).
  ⇒ **we never need the car to point at us — DNAT covers every resolver target.**
  Retro-proves the car WAS joined on the iPhone net during variant A ⇒
  iPhone client-isolation confirmed, not merely suspected.
- **Gate validation question now answered:** the retry storm (~350/s on
  `cnep.volvocars.com`, A→10.42.0.1 answers consumed 1:1) is an **answer-content
  rejection** — private/link-local A records are filtered (RFC stop rules) — not
  a transport failure. A public pinned IP (rules-honeypot flow) is required.
- **Resolver anatomy** (tcpdump DNS dissection): per name it asks `A?` AND
  `AAAA?` in parallel (IPv6-capable stack!), plus root `NS? .` probes; 10+
  concurrent UDP sockets per burst, fresh ephemeral source port per query
  (dnsmasq-style parallelism). `www.google.com` A+AAAA = captive-portal style
  connectivity check.
- **Only TCP event ever seen:** exactly one SYN per unit boot
  `10.42.0.161.482xx > 192.0.32.9:21 Flags [S]` — on the FTP port ⇒ a
  hardcoded placeholder inside the stack (corrected 2026-12-21: `192.0.32.0/20`
  is neither RFC 1918 nor RFC 5737 TEST-NET-1 = 192.0.2.0/24; the earlier
  range label was wrong).
  Never answered (net-unreachable; port ≠ 53 so our DNATs don't route it).
  Same source port every run ⇒ deterministic socket. The TCP path itself works.
- **mDNS/Bonjour scan is boot-time:** the Dec-13 capture caught the car's IPv6
  multicast asking `PTR (QM)?` for `_smb._tcp.local`, `_ftp._tcp.local`,
  `_webdav(s)._tcp.local`, `_nfs._tcp.local`, `_afpovertcp._tcp.local`,
  `_sftp-ssh._tcp.local` — Windows LAN file-server discovery (the plausibly
  automatic enabler of the sls13n `net use` recipe). Not seen in later runs
  (no IHU re-boot). Our AP's avahi ALREADY answers mDNS on the island (its own
  `<laptop>` SRV/_cache records went to 224.0.0.251 in every C capture) —
  a responder is already in place.
- **CNAME chain reaches Volvo's real backend:** `cnep.prod.c3.volvocars.com`
  and live AWS ELB alias `eu-west-1a.k8s-vehiclee-vehiclee-<hash>.elb.eu-west-1
  .amazonaws.com` now appear as queried names (connected-services backend = a
  "vehiclee" k8s cluster in eu-west-1) — add to the seed list.
- `http.log` still zero car events; its 4 rows are our Dec-13 localhost
  traversal self-test. The honeypot rules run has NOT executed yet (live
  listener still lacks `--rules`).

**Ranked leads from the sweep**

| # | Lead | How to test |
|---|---|---|
| 1 | mDNS `_smb._tcp.local` ⇒ unit auto-mounts OUR share (no telnet, no car-side typing) | `avahi-publish-service` an `_smb._tcp.local` record on the AP; its A record points at us ⇒ TCP hits `:139` directly; run an SMB server there (`smbd`/impacket); watch pcap for `:139`/`:389` SYNs (needs an IHU boot to re-arm the scan) |
| 2 | Honeypot breaks the content-filter loop, finally promotes to TCP | run with `rules-honeypot.txt` (default now in variant-c): watch dns.log verdict `A1->198.51.100.42`, SYNs to `.42` via the new TCP DNAT rules, http.log rows |
| 3 | The `192.0.32.9:21` placeholder ⇒ an update/diag client runs at boot | extend DNAT to `--dport 21` (or the whole `-d 192.0.32.9`) → TCP DNS answer from our `:53`; if it then sends a TCP payload, the resolver's TCP protocol is proven |
| 4 | IPv6 path exists (AAAA queries + car's fe80 mDNS) | answer `AAAA` records too (qtype 28 in rules file); watch for post-boot `fe80::` scans |
| 5 | Nameserver cache persists ⇒ the iPhone network is interceptable if we own its gateway | future inverted-network runs; also means a stale iPhone session leaks our AP's DNS answers to it |

