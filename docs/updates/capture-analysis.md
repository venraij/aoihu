# Capture analysis — what every past capture contains

Date: 2026-12-16 · **Lab-only** (pcap paths + artifacts are lab-only; not published).
Method: `tools/capture_inventory.py --all --json artifacts/analysis/inventory.json` (one tshark pass
per pcap; 21 captures, **830,687 packets**, totals verified), `tools/ihu_mitm.py report` for the
DNS/HTTP logs, `wc -l` + direct reads for the rest. Findings are marked **proven / inferred / open**
and cite the capture they come from. Companion: `docs/updates/ihu-inplace-access.md` (the vector
analysis this feeds) and `docs/updates/ihu-connected-services-dns.md` (the earlier DNS story).

## 1. Capture index

| File | Series / position | Packets | Span | What is in it |
|---|---|---|---|---|
| `ihu-20261213-173058.pcap` | manual join capture, our AP (island, no uplink) | 222 | 75 s | Unit's first lease + DNS on our AP; the re-attributed mDNS frame |
| `A-20261214-213006.pcap` | variant A, iPhone hotspot net | 5,527 | 197 s | Laptop-only traffic (car invisible); NTP ×58; isolation baseline |
| `C-20261214-204030.pcap` | variant C honeypot, our AP | 96 | 18 s | Lease acquisition, 2 DHCP cycles, udhcp fingerprint |
| `C-20261214-204058.pcap` | variant C honeypot | 3,282 | 854 s | First DNS storm (cnep ×1,749), seeded answers ×155, FTP SYN |
| `C-20261214-205531.pcap` | variant C | 45 | 3 s | Short probe; cnep ×7; 5 ICMP |
| `C-20261214-211649.pcap` | variant C | 334,740 | 754 s | Largest C run — cnep ×137,459 storm; root servers ×11,95x each |
| `C-20261214-213951.pcap` | variant C | 4,759 | 42 s | ELB name ×728; gTLD talkers appear; cached-NS relay ×168 |
| `C-20261214-215029.pcap` | variant C | 6,604 | 40 s | 1.cep ×1,568; gTLD talkers; cached-NS relay ×234 |
| `C-20261214-215119.pcap` | variant C | 436 | 1 s | google ×112; 1.cep ×98 |
| `E-20261215-212340.pcap` | variant E, cold boot | 53,964 | 446 s | Boot storm: 1.cep ×12,301; roots ×1,788 each; IPv6 MLD/RS; re-lease |
| `E-20261215-214313.pcap` | variant E, post-iPhone | 997 | 81 s | Cached-IP dials 52.18.243.11:443 (SYN ×3, island); cached NS ×32 |
| `E-20261215-220800.pcap` | variant E | 21 | 14 s | Laptop-only (mDNS ×4) |
| `E-20261215-222123.pcap` | variant E, TLS measurement | 3,402 | 69 s | Two-stack measurement: 97 B ×6, 517 B ×2, 307 B ×1 hellos |
| `E-20261215-224058.pcap` | variant E | 2,847 | 41 s | 97 B ×4 / 517 B ×6 hellos; 524 B legs; 7 B UNKNOWN_CA alert legs |
| `E-20261215-225703.pcap` | variant E | 11,806 | 119 s | cepdld first appears (×1,568); 97 B ×48 |
| `E-20261215-234133.pcap` | variant E | 125,676 | 1,234 s | Storm: 1.cep ×25,816; roots ×17,220; ELB ×14,700 |
| `E-20261216-084737.pcap` | variant E | 20 | 9 s | Laptop-only |
| `E-20261216-084843.pcap` | variant E | 44,160 | 931 s | gTLD talkers ×1,632 each; MQTT dials :8883 (314 B legs) |
| `E-20261216-090518.pcap` | variant E | 7,786 | 166 s | 307 B ×2, 517 ×1, 129 ×1, 97 ×12 hellos; MQTT ×2 |
| `E-20261216-091601.pcap` | variant E, TLS tap | 4,285 | 229 s | Tap run: 52.18.243.11 answers 862 B; 55 hellos |
| `E-20261216-132534.pcap` | variant E + full-range sweep + uplink | 220,012 | 4,323 s | 65,535-port sweep (all SYN-only); CSC NS direct queries; TTL split |

## 2. Findings by series

### `ihu-20261213-173058` — join capture (our AP, island)

- Unit leases **10.42.0.161** (DHCP fingerprint in §3); 200 packets from the unit.
- DNS by name (proven, inventory): 1.cep ×59, cnep ×40, `ns-1786.awsdns-31.co.uk` ×34,
  `ns-1293.awsdns-33.org` ×31, cepsig ×28, root ×8. Earlier direction-based count
  (37 queries to 10.42.0.1:53, 8 dnsmasq replies) is in `docs/updates/ihu-inplace-access.md`
  Q1 passes 4–5. The unit queried AWS authoritative NS **by name** — it walks delegations itself
  (§3, DNS behavior).
- 7 ICMP = our host's unreachable responses to the unit's off-link attempts (proven earlier).
- **mDNS attribution corrected (proven)**: the only 5353 frame (frame 85) is a 7-service query
  (`_ftp/_nfs/_afpovertcp/_smb/_sftp-ssh/_webdavs/_webdav._tcp.local`) whose `eth.src`
  `06:ac:a2:c4:8f:0e` equals the `eth.src` of every `10.42.0.1` frame in the same capture — the
  **laptop** sent it, not the unit. `docs/updates/ihu-inplace-access.md`'s "unit scans mDNS for LAN
  file servers" lever rests on this frame and is weakened accordingly: the unit's own mDNS behavior
  is unobserved corpus-wide. The same 7-service set also appears in `artifacts/network/mdns.log`
  sourced from `172.17.0.1` (docker bridge) — a laptop-side process, not attributed further (open).

### `A-20261214-213006` — iPhone-net sniff (variant A)

- 172.20.10.5 = laptop on the iPhone hotspot; **no unit packets** — the car was invisible or absent
  (the run's isolation baseline). Laptop traffic: TLS to github/beacondb/open-meteo hosts, NTP ×58
  (to 178.239.19.57, 45.139.163.87, 45.159.204.28, 94.142.246.192), `_kdeconnect._udp.local` and
  `_nfs._tcp.local` mDNS (laptop-side).

### `C-*` — variant C honeypot runs (Dec 14)

- Lease dynamics (`C-204030`): 2 full DHCP cycles in 18 s (DISCOVER ×4, REQUEST ×4, OFFER ×2, ACK ×2)
  — the unit re-leases repeatedly on our AP.
- DNS storm semantics: the unit retries unresolvable names aggressively — cnep ×137,459 in
  `C-211649` (proven). Seeded answers (`A1->10.42.0.1`, `A1->198.51.100.42` honeypot pin) drove the
  retry behavior documented in `docs/updates/ihu-inplace-access.md`.
- From `C-213951`/`C-215029` onward the unit queries **gTLD servers directly** — the `192.x.30`
  talker family is `a–k.gtld-servers.net` (proven by PTR: `192.5.6.30`=a, `192.35.51.30`=f,
  `192.31.80.30`=d, `192.52.178.30`=k) — and cached-NS relay events to/from `172.20.10.1` appear
  (×168/×234).
- `192.0.32.9:21` gets exactly one 0-byte SYN per run — a boot-time FTP placeholder
  (proven across C/E runs; destination meaning open; corrected 2026-12-21:
  `192.0.32.9` is in neither RFC 5737 TEST-NET-1 (= 192.0.2.0/24) nor RFC 1918 —
  the earlier "TEST-NET-1" range label was wrong).

### `E-*` — variant E runs (Dec 15–16)

- **Cold boot** (`E-212340`): 1.cep ×12,301, root servers ×1,788 each (193.181.246.57/58,
  202.12.27.33, 192.203.230.10), cnep ×5,700, cepsig ×1,440; DHCP re-lease; TCP: only the FTP
  placeholder SYN. IPv6: unit sends MLD reports + Router Solicitations from a link-local
  EUI-64 address (= EUI-64 of the unit MAC, proven); **no DHCPv6, no global
  IPv6 traffic**.
- **Cached-IP behavior** (`E-214313`, post-iPhone session): unit dials `52.18.243.11:443` (SYN ×3 per
  connection, 0 bytes on the island — no answer) and keeps querying `172.20.10.1` (its cached
  nameserver from the iPhone network) while on our AP (proven).
- **TLS stacks** (`E-222123`, `E-224058`, `E-225703`, `E-091601`): three hello classes from the unit —
  97 B legacy (no SNI), 517 B modern (SNI `1.cep…`), 307 B on `:8883` (no SNI) — plus one 129 B
  outlier on `:443` (`E-090518`). `:443` gates the `:8883` MQTT leg (proven earlier). Pinned trust:
  `TLSV1_ALERT_UNKNOWN_CA` alert legs against our self-signed certs (7 B legs, proven); the tap's
  own negotiation fails with `UNSUPPORTED_PROTOCOL` (`artifacts/mitm/tls443.log`) and
  `tlsv1 alert protocol version` (`tls8883.log`).
- **cepdld** first appears in `E-225703` (×1,568) — a download endpoint name, distinct from the
  `1.cep`/`cnep` telemetry chain.
- **Storm** (`E-234133`): 1.cep ×25,816, roots ×17,220, ELB ×14,700, cepsig ×4,704; cached-NS relay
  ×4,460; root IPs 198.41.0.4 / 198.97.190.53 / 170.247.170.2 (×4,460 each).
- **MQTT legs** (`E-084843`, `E-090518`, `E-132534`): `:8883` dials to 52.17.121.192, 99.81.215.160,
  46.51.166.40 (314 B legs = 307 B hello class); the unit retries MQTT endpoints across runs.
- **E-132534** (220,012 pkts, 72 min) — the corpus's densest run:
  - Full-range sweep inside the capture: **65,535 distinct dstports, laptop→unit, all SYN-only, no
    replies** — inbound silence re-proven at scale.
  - **CSC nameservers queried directly by IP**: `204.74.66.1` (= `udns1.cscdns.net`, proven by PTR)
    ×10,418 and `204.74.111.1` (= `udns2.cscdns.uk`) ×3,738 — top queried names there:
    `1.cep…` ×9,398, cepsig ×816, cnep ×120, cepdld ×84. The unit also queries the CSC names by name
    (udns1 ×6,916, udns2 ×2,790). This is the only capture where CSC-NS-by-IP appears (open: whether
    hardcoded or cached from an earlier network).
  - Uplink evidence (inferred): queries to cached NS `172.20.10.1` ×13,614 received **one-to-one
    responses** whose `eth.src` is the laptop's MAC with the original `ip.src` preserved — consistent
    with the laptop routing between the AP and a second (uplink) interface during the run. The
    sampled responses query the ELB name and carry **no A record** (`dns.a` empty — CNAME-chain or
    empty answer, open).
  - **TTL split (measured)**: unit TCP dials to `52.18.243.11:443` carry TTL **127** (×1,414); unit
    UDP/DNS carries TTL **64** (×74,236). Two stacks or per-protocol defaults (open).
  - New external talkers (identity open): 213.248.216.1/220.1, 156.154.100.3/101.3/102.3/103.3,
    43.230.48.1, 103.49.80.1 (×310 each), 54.73.182.154 (×77), 52.18.145.179 (×50).
  - DHCP: 60 packets, 10 renew cycles, identical fingerprint (§3).

## 3. Cross-cutting unit fingerprints

- **DHCP (proven; 208 packets, single chaddr `[MAC]` corpus-wide)** — every client REQUEST
  carries: option 60 vendor class **`udhcp 1.24.1`** (BusyBox DHCP-client fingerprint on a WinCE 7
  unit — inferred: BusyBox-derived network component); option 55 param-req list
  **[1, 3, 6, 12, 15, 28, 42]** (1=mask, 3=router, 6=DNS, 12=hostname, 15=domain, 42=NTP; **28
  undecoded — no standard meaning, open**); option 61 client-id `[01+MAC]` (standard
  RFC 2132 form); option 12 hostname **`ISTA-VCC[...]`** — `ISTA-` prefix plus a
  20-char string consistent with a VIN-derived unit identifier (inferred; exact split open — compare
  against the car's actual VIN).
- **NTP (proven)**: **zero NTP client traffic from the unit in any capture.** The A-run's 58 NTP
  packets are the laptop's; E-132534 has one laptop→unit packet. The unit *requests* the NTP option
  (42) via DHCP but never syncs on the captured networks (open: does it sync over its LTE path?).
- **TLS (proven)**: three hello size classes from the unit — 97 B (legacy, `:443`, **no SNI**, ×355),
  517 B (modern, `:443`, SNI `1.cep…`/`cepdld…`, ×63), 307 B (`:8883` MQTT, **no SNI**, ×13), plus
  one 129 B outlier (`:443`). The legacy class sends no SNI at all — the server side cannot tell
  which service is being addressed by name (inferred: IP-based routing/pinning on Volvo's side).
- **IP stack (measured)**: TTL 64 for UDP, TTL 127 for TCP (see E-132534). Link-local IPv6 via
  EUI-64, MLD + RS only, no DHCPv6, no global IPv6.
- **DNS behavior (proven across the corpus)**: the unit runs a **full recursive walk** — it queries
  root servers (by name and by IP), gTLD servers (the `192.x.30` family), and authoritative NS
  (`ns-*.awsdns-*`) directly, and follows CNAME chains (`cnep → cnep.prod.c3 → ELB`). It retries
  unresolvable names in storms, caches nameservers across networks (172.20.10.1; CSC NS IPs), and
  queries CSC's NS **directly by IP** when our MITM does not satisfy it (E-132534).
- **Inbound (proven)**: TCP silent across 1–65535 from both positions (re-proven at 65,535-port
  scale in E-132534). The unit **never dialed `10.42.0.1` over TCP** in any capture (zero packets) —
  outbound-to-our-AP is untested, DNS/UDP-to-10.42.0.1 is proven.
- **mDNS (corrected)**: zero mDNS queries from the unit corpus-wide; the Dec-13 scan was the laptop's
  (§2). `_kdeconnect._udp.local` traffic in C runs is the laptop's KDE Connect.

## 4. What is left to extract (prioritized)

Laptop-side, free (no car):

1. **TLS cipher-suite decode** — `tshark -x` the hello frames (or replay with `openssl s_client`) to
   name the exact stacks behind the 97/307/517 B classes.
2. **TCP option fingerprinting** — MSS/window-scale/SACK/timestamp from the SYN legs; explains the
   TTL 64/127 split.
3. **The 46,095 empty-name `A->self` DNS events** in `dns.log` — dump one with `-x` to classify.
4. **New external talkers in E-132534** — PTR/probe 213.248.x, 156.154.x.3, 43.230.48.1,
   103.49.80.1.
5. **CSC-NS-by-IP origin** — whether `204.74.66.1/111.1` are hardcoded or cached (compare a cold-boot
   capture before any iPhone session).

Car-side (checkpoints staged in `docs/updates/ihu-file-export-design.md` §6):

6. **EEL stick contents** — does the boot capture expose app files, and is its walk steerable?
7. **Boot-behaviour observation** — with the mDNS lever weakened (§2), observe what the
   unit does on a boot (fuse-free trigger; owner declines fuse pulls 2026-12-17).
8. **Protocol-specific UDP probe** — does the unit answer well-formed DNS/mDNS/NTP queries?
9. **Engineering-mode + identification session** — part number, hardware generation, SW version;
   cross-check the `ISTA-…` hostname against the car's VIN.

## 5. Delta vs existing docs

- **Correction**: the Dec-13 "unit mDNS scan" was the laptop's (frame-85 `eth.src` proof) — weakens
  the mDNS lever in `docs/updates/ihu-inplace-access.md`; the unit's mDNS behavior is unobserved.
- **New here**: the recursive-resolver model quantified corpus-wide (roots + gTLDs + authoritative NS
  + CNAME chains); CSC-NS direct-by-IP behavior (E-132534); three TLS hello classes quantified
  (incl. the `:8883` 307 B class and the no-SNI legacy class); the DHCP fingerprint
  (`udhcp 1.24.1` + param list + ISTA hostname); the TTL 64/127 split; the zero-NTP verdict;
  inbound silence re-proven at 65,535-port scale; the unit never dialing our AP over TCP; uplink
  evidence in E-132534.
