# In-place IHU access — getting file copies out WITHOUT removing the IHU

Date: 2026-12-12 · Target: our Volvo SPA car (Sensus Connect, WinCE 7 / Qt 5.1.1,
process set per docs/apps/sensus-app-sdk.md §1.1). Companion to `docs/updates/ihu-usb-contract.md` (planned), docs/apps/sensus-app-sdk.md §5, docs/PLAN.md
Phase 0. Two background research delegations were interrupted (model switch); finished in-session
from local caches + NHTSA/openihu/d5t5/GitHub sources.

## TL;DR — known vs unknown

| # | Claim | Status | Strongest source |
|---|---|---|---|
| 1 | Third parties reached a production SPA IHU over an IP network: telnet port 23 + SMB share on `192.168.10.127` | **PROVEN (used)** | `artifacts/recovered/Invoke-CeAppDeploy.ps1`; github.com/sls13n/sensus-sdk |
| 2 | How the IHU got that IP address (which radio, which network) | **UNKNOWN** | not documented in sensus-sdk (repo cloned, grepped — nothing) |
| 3 | Volvo's own procedure writes files FROM the IHU ONTO a FAT32/exFAT USB stick (EEL log capture, TJ 32044) | **PROVEN (procedure documented)** | NHTSA TSDB MC-10167888: `static.nhtsa.gov/odi/tsbs/2017/MC-10167888-9999.pdf` (TJ 32044.4.1, 2017-02-13, SPA models 2016-17) |
| 4 | The stick is mounted read-write by the IHU | **PROVEN** (at least for EEL capture) | same TJ procedure: output dir `ScreenShots_log` appears on the stick |
| 5 | Engineering Mode exists and exposes a settings/system-reset menu on P3-era Sensus Connect | **PROVEN (P3)** | d5t5.com wiki article (cached `scratch/ihu_research/2a9de335.html`) |
| 6 | Engineering-mode activation method for OUR SPA vintage | **UNKNOWN** (OpenIHU states they have the docs) | openihu.com "Our story" section |
| 7 | `WLAN.exe` runs on the IHU; the vehicle offers a "Wifi hotspot connection" function | **PROVEN** | docs/apps/sensus-app-sdk.md §1.1 AMI dump (`artifacts/ihu_ami_process_dump.png`); TJ 32044 symptom code "Wifi hotspot connection/Does not work" |
| 8 | Port-23 telnet daemon is present/enabled on production SPA units | **PROVEN by use** for at least one production unit (sensus-sdk/PS1); enablement path unknown | as #1 |
| 9 | A public write-up of dumping SPA IHU files in place exists (outside sensus-sdk/PS1) | **NOT FOUND** | volvoforums.org.uk thread 319217 asks exactly this, no answers; V40 thread is P3 RTI-era hardware removal |
| 10 | OpenIHU had SBL, VBF reloads, HDD image, EXEs, security codes ("generic"), eng-mode docs | **PROVEN (public statement)** | openihu.com |
| 11 | SBL = dealer/service tool for software download (not a DIY path) | SUPPORTED | TJ 32044 refers to "Total Upgrade as per TJ 31543" via VIDA; openihu.com lists SBL as start kit |
| 12 | VIDA "security codes" for the IHU | **UNKNOWN what they mean** | openihu.com sentence quoted verbatim |
| 13 | Our car broadcasts a WiFi we can join without any enablement step | **PROVEN (used, 2026-12-13)** | `ip addr` on `wlp195s0`: lease `192.168.55.11/28`, mask `255.255.255.240`, DHCP server identifier + router `192.168.55.1`, lease 864000 s |
| 14 | Only the DHCP router (`192.168.55.1`) answers ICMP echo on the joined network | **PROVEN (for echo-answering hosts only, 2026-12-13)** | ICMP echo to `192.168.55.1` replies (ttl 64, 1.4–31 ms); `192.168.55.2/.12/.16/.200` no ICMP reply; `.15` = ENETUNREACH. A host that ignores echo would be invisible — so this does not exclude a second host on the /28 |
| 15 | No TCP service answers on that host: telnet :23, FTP :21, SMB :139/:389, HTTP :80 all silent; ports 1–1100 + service set (1145 total) = zero banners, zero refusals | **PROVEN (negative, bounded)** | `sensus_sdk.py netcheck --full-scan 1100`; `smbclient --port=139 //192.168.55.1/share` → `NT_STATUS_IO_TIMEOUT` |
| 16 | The silence is not "ICMP blocked on this network": an unused address in the same /28 does return ICMP host-unreachable (`192.168.55.2`: 576/1100 ports → unreachable) | **PROVEN (control, 2026-12-13)** | same `netcheck --full-scan 1100` run against `192.168.55.2` |
| 17 | UDP to `192.168.55.1` works at least for DHCP (we got the lease) while UDP probes on :1/21/23/53/139/4242 stay silent | **PROVEN** | `/run/NetworkManager/devices/3` `[dhcp4]` block; connected-UDP probes |
| 18 | The car will join an AP we host ourselves (`nmcli device wifi hotspot` → SSID + WPA PSK it accepts) | **PROVEN (2026-12-13)** | laptop became AP `10.42.0.1/24`; ARP shows exactly one client `10.42.0.161 at [MAC]` — corrected 2026-12-21: first octet `0xC4` has the U/L bit (0x02) = 0 → globally unique (OUI-form), NOT locally administered (earlier "randomized" label wrong); the EUI-64 form `[EUI-64]` is the U/L-flipped copy, confirming U/L=0; the MAC is byte-identical across 19/21 captures, so "hides its real WLAN MAC" is re-graded OPEN |
| 19 | From that joined position the unit is still TCP-silent: :21/:23/:80/:139/:389/:1139 plus ports 1–300 → zero replies; `smbclient //10.42.0.161/share` IO timeout | **PROVEN (2026-12-13)** | `sensus_sdk.py netcheck --gateway 10.42.0.161 --full-scan 300`; same smbclient call |
| 20 | The subnet is not silent: empty `10.42.0.2` returns ICMP host-unreachable on 172/300 ports while `10.42.0.161` answers ICMP echo (ttl 64) | **PROVEN (control, 2026-12-13)** | same netcheck runs — the silence is the unit's own TCP behaviour, not our position or a laptop-side filter |
| 21 | From our AP the unit is silent across the **full** TCP range (1–65535) and to generic UDP on the key service ports — no RST, no reply, no ICMP port-unreachable; the inbound filter is protocol-agnostic (or the stack never emits error replies) | **PROVEN (negative, bounded, 2026-12-16)** | `netcheck --gateway 10.42.0.161 --full-scan 65535`; connected-UDP probe on :53/:67/:68/:111/:123/:137/:138/:161/:5353/:1900/:2049; protocol-specific mDNS/DNS/NTP probe still pending (car left the island before it ran) |

## Q1 Network reachability

Two independent operators used **`192.168.10.127`** — the PS1 recovered script (`net use %IP_ADDRESS%
share /USER:admin /TYPE:ALL`, then `type Z:\HDD3\Qt\0x00000017\data\Version.log`) and sls13n's
sensus-sdk default. Same address ⇒ likely copied from the same third-party write-up (probably
OpenIHU's — Discord-gated). `192.168.x.y` is a link-local/APIPA address: typical of a device with no
working DHCP, i.e. the IHU self-assigning on its own network — so the operators were **on the IHU's
LAN side**, most plausibly as a client of the vehicle's WiFi hotspot (WLAN.exe runs; Volvo lists
"Wifi hotspot connection" as a supported function per TJ 32044's symptom-code table). Ethernet/RNDIS
into the IHU is not documented anywhere; treat the WiFi-hotspot join as the **primary hypothesis**,
unproven. sensus-sdk clone (vendor/sensus-sdk, 172 files, grepped) documents the app contract but
NOT how they joined the network. **Open**: which frequency/SSID/security (hotspot may require a
subscribe — many Volvo hotspots are feature-enabled), whether the hotspot is on the IHU's WLAN or a
separate 4G router, address stability across boot.

### Q1 pass 2026-12-13 — we joined our car's WiFi; the network is reachable, its TCP silent

[SUPERSEDED in part by the measurements below: the join half of the hypothesis is
**confirmed reachable**, the service half is **negative on our unit**.]

Measured on the live link (`tools/sensus_sdk.py netcheck --full-scan 1100`, read-only —
nothing was sent to the car beyond bare SYNs):

```
wlp195s0  192.168.55.11/28   mask 255.255.255.240   lease 864000 s
dhcp_server_identifier = 192.168.55.1     routers = 192.168.55.1
ping 192.168.55.1            -> replies, ttl 64 (1.4–31 ms)
ports 1–1100 + {21,23,80,139,389,443,1139,161,3389,8080,10000,16080,19000} on .1
                         -> 1145/1145 TIMEOUT, 0 banners, 0 refusals
smbclient --port=139 //192.168.55.1/share -U admin% -> NT_STATUS_IO_TIMEOUT
control sweep on unused 192.168.55.2 -> 576/1100 ICMP host-unreachable
UDP .1:{1,21,23,53,139,4242}         -> silent (yet DHCP-over-UDP gave us the lease)
```

Keeping the layers apart:

- **Observed:** only the DHCP router at `.1` answers ICMP echo on the joined /28 (a host that
  ignores echo would be invisible, so a second host is not excluded); it is ICMP-alive and
  TCP-silent on every port tried. ICMP errors from this network do reach the PC (the
  unused-address control), so the silence is specific to `.1`, not a laptop-side artefact.
- **Inference:** either (a) this is the car's hotspot/router rather than the IHU's own app
  network, or (b) the IHU with inbound TCP DROPped until an enablement step (engineering mode /
  the "Wifi hotspot connection" function per TJ 32044's symptom table). `192.168.55.0/28`
  (16 slots) is a different addressing habit than sls13n's `192.168.10.127`; their `/24`-style
  `.127` smells like a different DHCP pool, which supports reading (a).
- **Unknown:** whether this software version runs telnetd/smbd/FTP at all, and what turns it
  on. Not resolvable from the PC side — needs a car-side step (engineering mode /
  "Wifi hotspot connection") or OpenIHU's eng-mode doc.

- **Hotspot fingerprint (2026-12-13, incidental):** the car's lease carried `dhcp_lease_time=864000`
  (10 days) and **no** `host_name`/`domain_name`; the home router on the same interface later
  showed `192.168.1.1`, `/24`, lease 86400, `host_name=<laptop>`, `domain_name=home`. So
  `netcheck` can tell the two networks apart by those absent fields, and the car link ends
  on its own (no explicit disconnect was done). Address stability across car boot: untested.

### Q1 pass 3 (2026-12-13) — inverted network: readings (a)/(b) split, (a) is out

We hosted the AP and the unit joined it (`tools/hotspot_host.py up` → `nmcli device
wifi hotspot`, laptop at `10.42.0.1/24`, one DHCP client at `10.42.0.161`, ARP MAC
`[MAC]` = locally administered, so the unit randomizes its client MAC).

```
netcheck --gateway 10.42.0.161 --full-scan 300
  -> :21/:23/:80/:139/:389/:1139 + ports 1..300: 0 replies, 0 refusals
smbclient --port=139 //10.42.0.161/share  -> NT_STATUS_IO_TIMEOUT
ping 10.42.0.161                              -> answers, ttl 64
control 10.42.0.2 (empty address in OUR pool)  -> 172/300 ICMP host-unreachable
```

So the unit's TCP silence survives the inversion: from a network **we** control, with
the subnet demonstrably answering on other addresses, the unit still drops every inbound
SYN. Reading (a) — "the IHU is on a different pool than the hotspot we joined" — is
**eliminated**: the IHU *is* the DHCP-capable WLAN host and it joins our AP fine.
Reading (b) — inbound TCP DROPped (or no listener bound at all) **on the unit itself** —
is what's left, and it is now the working assumption.

What this does *not* settle: whether the port is simply unbound on this build, or bound
behind a firewall that engineering mode flips. Both remain reachable from the EEL
path; nothing more can be learned by probing.

### Q1 pass 4 (2026-12-13) — the same inverted network leaks the app stack

Capture on the joined network (`tools/ihu_sniff.py`, `artifacts/captures/ihu-20261213-173058.pcap`):
208 UDP / 7 ICMP / **0 TCP**. The unit recursed its own DNS (`cnep.volvocars.com`,
`1.cep.eu.prod.c3.volvocars.com`, `cepsig.eu.prod.c3.volvocars.com`, AWS zones, 19
root servers) and got `unreachable` **from our host** — a hotspot island has no
uplink, so it died in DNS before any TCP. Detail in docs/updates/ihu-connected-services-dns.md:
it does not change the (b) conclusion for deploy services (nothing was ever tried
at TCP), but it proves the unit will application-network over a handed network, and
gives the next lever: forward the island (NAT + DNS relay) and re-capture.

### Q1 pass 5 (2026-12-13) — DNS interception: `tools/ihu_mitm.py` (built, not yet run against the car)

Why it should work, from pass 4's own data: the unit's packets are **sourced
from our island** (`10.42.0.161` -> `198.41.0.4` etc.), the `unreachable` came
**from our host** — and 37 of the unit's DNS queries went to `10.42.0.1:53`
with **8 answers coming back from that same address** (docs/updates/ihu-connected-services-dns.md
rows 5 + 7). So we sit on the path, we already receive at `:53`, and this
resolver build consumes replies sent from our address.

1. `sudo python3 tools/ihu_mitm.py stage --apply` — sets
   `net.ipv4.conf.all.forwarding=1` and adds two NAT `PREROUTING` rules
   (`-s 10.42.0.0/24 -p udp/tcp --dport 53` -> `10.42.0.1:53`). Filter is
   `-s`, not `-d`: the car's packets *depart* our subnet. `--undo` prints
   the matching deletes **by spec**, never by rule index (NM owns that chain).
2. `sudo python3 tools/ihu_mitm.py dns --seed` — answers every query with an
   **A record pointing at the laptop** (UDP + TCP, TC-truncated at 512 B);
   binds `:53` by default, `--rules FILE` overrides per name, `refuse` ->
   NXDOMAIN. Malformed rules abort with `file:line` instead of dying later.
3. `sudo python3 tools/ihu_mitm.py http` — logs every request (path + UA)
   and serves `artifacts/mitm/webroot/`. Install-triggering paths
   (`/nodes/`, `/manifests/`, `/packages/`, `*.enc|.vbf|.7z|.exe`) get **403**
   unless `--allow-install` is passed; `..` traversal is refused by realpath
   containment; `HEAD` mirrors existence instead of always saying 200.
4. `python3 tools/ihu_mitm.py report` — per-name / per-path counts from the TSV logs.

**Port clash found 2026-12-14 (first live attempt):** NM 1.58.1 hotspots use
`ipv4.method=shared`, and NM then spawns **dnsmasq** as the connection's
DHCP/DNS server (`/run/nm-dnsmasq-<iface>.pid`), which binds UDP+TCP `:53`
and TCP `:80` **on our own AP address** — `ihu_mitm`'s listeners cannot bind
(EADDRINUSE), and the "8 answers from `10.42.0.1:53`" in passes 4/5 were
**dnsmasq's** (forward to unreachable upstream → NXDOMAIN on the island),
not ours. Countermeasure: `hotspot_host.py up` writes `port=0` into
`/etc/NetworkManager/dnsmasq-shared.d/` (the conf-dir NM's own manpage
documents; DNS+web server off, DHCP intact so clients still get leases),
`down` removes it.

### Q1 pass 6 (2026-12-16) — full-range TCP sweep + first UDP probe from our AP

The car rejoined our AP (`10.42.0.161`, ARP MAC `[MAC]` as in
pass 3). Two read-only measurements against the joined unit:

```
netcheck --gateway 10.42.0.161 --full-scan 65535 --timeout 1
  -> ports 1..65535: no port produced any reply or ICMP error (TCP silent)
control 10.42.0.2 @ --timeout 1 -> timeout, NOT unreachable
  (an unused address needs ~3-5 s of ARP retries to report unreachable, so a
   1 s timeout shows timeout; path liveness is proven instead by ICMP ping to
   the car — it answers, ttl 64, ~9-14 ms)
connected-UDP probe (null-byte datagram) on
  :53 :67 :68 :111 :123 :137 :138 :161 :5353 :1900 :2049
  -> all timeout: no service response AND no ICMP port-unreachable
```

Keeping the layers apart:

- **Observed:** across the FULL TCP range the unit sends no RST and no reply —
  stronger than pass 3's 1–300: there is no "closed port answers RST" behaviour
  anywhere, so inbound TCP is DROPped unit-wide (or no listener bound AND no
  RST emitted). Generic UDP is likewise silent — no service response and, unlike
  a standard non-filtering stack, no ICMP port-unreachable for the closed ports.
- **Inference:** the inbound filter is protocol-agnostic (TCP + UDP) or the
  embedded stack simply never emits RST / ICMP-error replies. Either way there
  is no visible inbound attack surface; pass 3's reading (b) stands, now
  full-range.
- **Open / bounded:** (i) a generic UDP payload does NOT rule out services that
  answer only well-formed queries (mDNS :5353, DNS :53, NTP :123) — a
  protocol-specific probe was prepared but the car left the island before it
  ran; pending. (ii) "unbound vs firewalled-by-eng-mode" remains
  indistinguishable from the wire (pass 3). (iii) everything here is bounded to
  our-AP position + this measurement window.

### Second lever from the same pcap: the unit scans mDNS for LAN file servers

One IPv6 multicast packet (`fe80::… > ff02::fb:5353`) asked for
`_smb._tcp.local`, `_webdav._tcp.local`, `_ftp._tcp.local` — the Bonjour
service tags a Windows client uses to auto-discover a file server, which is
plausibly how the sls13n `net use 192.168.10.127` recipe needed no typing. An
mDNS responder on our AP answering `_smb._tcp.local -> <our address>` is a
candidate way to make the unit mount **our** share with no car-side settings.

| What | Status |
|---|---|
| DNS codec (parse, QR/TC/RCODE bits, count order, reply to the sender's own port) | **PROVEN by test** — `tools/tests/test_mitm_dns.py`, 15 tests incl. a live UDP round-trip |
| Webroot containment, 403 gate on install paths, truthful HEAD | **PROVEN by test** |
| Answers must come from `10.42.0.1:53` | **PROVEN (needed)** — that is where the unit already sends queries |
| Resolver accepts a reply from an address it did not query | **SUPPORTED** — 8 such replies were consumed; not proof it never checks |
| The unit opens TCP once DNS resolves | **UNTESTED** — needs the car back on our AP |
| mDNS `_smb._tcp.local` responder makes the unit mount us | **UNTESTED** — hypothesis from the multicast packet |

Read-only by default: steps 1-3 only *receive* and *answer*; the car changes
nothing on itself unless a manifest tells it to, and that path is off.

### In-car constraint (2026-12-13): no cable, only the phone

Pass 5 assumed the laptop's wired uplink (`enp196s0f0` → `192.168.1.1`) for the
"let the car reach real servers" variant. In the car there is no cable, and one
802.11 interface carries exactly one configuration, so the choices are:

| Option | What it costs | Status |
|---|---|---|
| Car + laptop both join the **phone** hotspot | nothing to us; the phone must not isolate clients | **check with the capture, not `arp -a`**: `arp -a` shows the ARP *cache*, which on this box holds stale entries for interfaces we are not on — it reports "flat network" with no car present. Verdict comes from `tcpdump -i wlp195s0 -nn -e` then filtering the pcap for packets whose source is not our own address |
| Laptop AP + uplink through a **second radio** (USB WiFi dongle on the phone network, `SNAT --to-source <dongle>`) | a dongle; island routing rules | **UNTESTED candidate**, see `ihu_mitm.py uplink` |
| Laptop AP + our own DNS answers (pass 5 proper) | nothing extra | works without any uplink — the in-car default |

No dongle on this machine right now (`lsusb` shows hubs only, `/sys/class/net` has
one `wlp*`), so today the car-side path is pass 5 (C) or option A-if-not-isolated.

Inventory of this machine (2026-12-13, from `nmcli con show` +
`/etc/NetworkManager/system-connections/`): saved profiles exist for an **iPhone
hotspot** (`iPhone hotspot.nmconnection`, root-owned, PSK `<hidden>` — so joining
an iPhone network from this laptop is already done routinely here), for the
car-side hotspots we created (`ihu-hotspot`, `[profile]`), and for home
(`NPHome_Buiten`, gateway `192.168.1.1`, subnet `/24`, lease 86400). NM is
1.58.1, which has the `802-11-wireless.ap-isolation` property — relevant when
WE are the AP, but an iPhone is Apple's stack: no NM rules to read, so its
client-isolation behaviour must be measured in the car, not inferred.

## Q2 Telnet

`telnet <ip> 23` as process control (start/kill/list via `shell.exe -c`) is proven-used by both
operators (PS1 sends `shell.exe -c start VolvoID.exe` + newline, expects `accept connect from
client`; docs/apps/sensus-app-sdk.md §5.1). Enablement path unknown: no report of production units needing anything
beyond having the IP. Our unit: probed 2026-12-13 — no listener on port 23 on the joined
network's DHCP router (see Q1 pass), so port-23 access on our unit is **not available passively**.

## Q3 Engineering Mode (SPA, 2016–2021)

P3-era procedure (d5t5 wiki, P3 only, via the paid VDASH diagnostic tool): connect VDASH → open
the IHU control unit ("IHU button") → "Start Engineering Mode" → ~10 s the CCD shows a text menu
navigated with clima-console buttons (2/6/8/4, OK/EXIT); menus: 7 HW settings → 7.3 Market/DVD,
region code change, 3.26 "install a map of a different data region", 9 System reset → reboot, lock
car 5 min. Nothing in this describes a file browser or shell — do not assume one.
For SPA: OpenIHU's "Our story" lists "Documentation - Including how to activate engineering mode"
as starting material, i.e. SPA units have it too and OpenIHU wrote it up (Discord). **Our
our car: probably yes, method unknown** → probe + OpenIHU docs. Diagnostic-network alternative:
Volvo VIDA dealer tool can talk to the IHU (TJ 32044's remedy = "Total Upgrade per TJ 31543") but
that's write-only software flash, not file exfil.

## Q4 In-situ dump precedents

- **volvoforums.org.uk 319217** ("Sensus post-2014 HDD backup and replacement", Dec 2022): asks
  our exact question ("make an image that I could later restore from") — **no method given by
  anyone**; best evidence that no public SPA in-place dump write-up existed at the time.
- **volvov40club 22873** ("Volvo V40 Harddrive Removal and Backup (RTI HDD Location)", 2016-2024):
  P3 RTI-era: HDD is **ATA-locked**, needs vendor password to unlock before any backup ("the HDD
  is protected by ATA-security... while locked there's no way to create a backup"), and access
  means **physically removing the unit** (gear-gaiter → screws → slide unit out, unscrew drive
  cradle). Contradicts our constraint; also notes our-era SPA units differ ("my image ...
  Sensus Connect ... not for Sensus U4"). SPA storage media for OUR unit: not yet settled (TJ
  36745-era SPA uses internal drive; OpenIHU image calls it the "HDD image", 121 GiB BPB volume
  per Track A — the `HDD2` volume is the *map* volume; Qt runtime lives on `HDD3`).
- **sls13n/PS1 route (best precedent)**: not a dump, but it is in-place file **transfer** both
  directions: mount share → `copy` over `Z:` → MD5 verify. Exfil = same channel, reversed.

## Q5 TJ 32044 (SPA, 2017): Volvo's OWN write-to-stick procedure

Attachment "TJ_Instruction_32044_SPA_IHU_Log" (verbatim procedure): (1) format a USB stick
FAT32 or exFAT on your PC; (2) make a folder **`EEL_EXPORT`** on its root; (3) plug into the
vehicle's USB port — **the one WITHOUT the white rectangle** if two ports (port data-marking!);
(4) with the IHU recovered (pull+refit **fuse 36002-3** = CD 53 / fuse ref, wait 30 s) the CCD
pops up "log being written", ~45 s later second pop-up done; (5) stick now contains
**`ScreenShots_log/019_<YYYYMMDDhhmmss>/…`**. Reads: the stick is mounted read-write; the log
capture runs at IHU boot when `EEL_EXPORT` is present; the folder name embeds capture timestamp.
This is the single most directly transferable **documented** in-place file-output primitive
Volvo itself ships for SPA. What `EEL`'s capture collects (screenshots + per-app logs at least)
is the next RE question — if it walks app dirs (`\Temp\<App>.log` family, docs/apps/sensus-app-sdk.md §3), the same
code path may copy arbitrary files: candidate lever for our extraction tool.

## Q6 USB stick direction

Read side proven (map/VBF/DBINFO parsing). Write side now **proven by Volvo's own procedure**
(EEL log → `ScreenShots_log` on stick, Q5). bwesterb's `stick.go` (local `$SCRATCH/bw_maps/`)
writes FAT32 only — matches. Port marking (white rectangle) = data port selector: note for our
setup. NTFS/exFAT accepted by the TJ's stick-prep step; sensus SDK installs work on FAT32.

## Q7 OpenIHU (openihu.com, fetched 2026-12-12)

Public statements: started as "the most complete source of information" — starting kit:
**"the IHU security codes (they're generic)", "SBL, so we could load software and make changes",
"VBF reload files for the IHU and OS", "A copy of the HDD image: mapping, applications, etc",
"the EXEs - includes android auto and carplay", "Documentation - Including how to activate
engineering mode"**. Project active: full-screen CarPlay + maps, phone maps on DIM; separate
commercial projects exist (ihudeployment.com, noise-fx "My Android Launcher") — do not
conflate. Artifacts + eng-mode docs gated on their Discord (docs/PLAN.md "Blocked on" #1).
"Security codes (they're generic)" likely VIDA/IHU unlock keys — unknown; ask in Discord when we
get access.

## Q8 WinCE dev-access tricks (candidate levers, unproven on IHU)

- `udevice.exe` in the AMI dump = WinCE universal device/mounter — the mounter for network
  shares + stick; presence of `servicesd.exe` suggests admin services. None probed yet.
- CE autostart: registry `HK...Run` keys unknown on IHU (docs/apps/sensus-app-sdk.md §9 open); sensus-sdk installs
  apps by directory placement + QtArbiter pickup, no autostart needed for one-shot EXE.
- One-shot EXE launch over telnet: `shell.exe -c start "<exe>"` (docs/apps/sensus-app-sdk.md §5.1) — this is the
  extraction-payload launcher; Phase 3's CE7 ARM toolchain (or a hand-written ARM EXE + our
  own ELF→CE trick) provides the payload.
- ActiveSync/RAPI: not found anywhere in our artifacts (docs/apps/sensus-app-sdk.md §2 negative), don't chase.

## Viable vectors ranked (for OUR car, no removal)

| Rank | Vector | What it needs | Evidence strength |
|---|---|---|---|
| 1 | **Hotspot join → telnet `shell.exe -c` + SMB `share` mount → copy over `Z:`** | car with WiFi hotspot enabled, admin/any creds accepted, telnetd on | **PROVEN (join works on our unit)** / **BLOCKED by the unit itself**: :23/:139/:21 silent on the DHCP router from its own network (Q1 pass) *and* from our AP (Q1 pass 3) — the enablement step, not the address, is what's missing; exact recipe recovered |
| 2 | **Hotspot-adjacent but no SMB**: telnet + `shell.exe -c start <our EXE>` + EXE copies to stick, MD5 list back over telnet | same join + a CE7 ARM EXE (Phase 3 or Phase 5 pkg) | components all proven individually; combination untried; **same blocked join as #1** |
| 3 | **Inverted network: laptop hosts the AP, the IHU joins us** (`tools/hotspot_host.py`) | root on the laptop (nmcli hotspot + our DHCP server or NM's), one car-side WLAN settings change (SSID + PSK) | **DONE (2026-12-13): the unit joined our AP at `10.42.0.161` and is still TCP-silent — now the full 1–65535 TCP range + generic UDP (Q1 pass 6, 2026-12-16)** — the discriminator ran, reading (a) eliminated, reading (b) (filter/absent listener on the unit) stands; it does not unblock access, so rank 1's enablement step is now the only way in |
| 4 | **EEL lever**: `EEL_EXPORT` stick at boot → study what the log-capture path copies; extend by RE of the capture code (`Diag.exe`/`servicesd`/`WLAN`-adjacent; F2.1) | stick + fuse-cycle boot; then IHU-binary RE | procedure documented (Volvo's own); code path unREd |
| 5 | Engineering-mode menu (if SPA has a file/diagnostic submenu) | activation method (OpenIHU doc or trial) | P3 proven, SPA claimed, submenu contents unknown |
| 6 | VIDA/SBL "Total Upgrade" read-back | dealer tool, subscription | documented capability, DIY-irrelevant, keep as last resort |

## Immediate probes on the car (Phase 0)

**Status 2026-12-13 (read-only pass, results in Q1 pass above):** items 1–3 done —
the car's WiFi joins cleanly (`192.168.55.0/28`, router `192.168.55.1`), but **no TCP
service is reachable** on that router: `:23` silent, `smbclient --port=139
//192.168.55.1/share` IO timeout, and a 1100-port SYN sweep on it returns zero
listeners/zero ICMP errors (control address `192.168.55.2` does error, so the network
talks back). Rerun `tools/sensus_sdk.py netcheck` / `probe` after any car-side
enablement step. Item 4 (EEL stick) is now the **top unblocked vector**, and
`tools/hotspot_host.py` inverts the network (we host the AP, the car joins us) to
settle the (a)/(b) split in Q1 — both need one car-side change, neither tried yet.

1. Hotspot: does our car broadcast a WiFi (check settings/"Wifi hotspot" menu, nRFi from
   passenger window, look for 192.168.x:23 with `nmap -sn`)? Creds behavior on `net use`.
2. If joined: `telnet <ip> 23` → `gi proc` (compare to docs/apps/sensus-app-sdk.md §1.1 list); `netstat`-ish checks.
3. SMB: `net use <ip> share /USER:admin /TYPE:ALL` — does `Z:\HDD3\Qt\…` appear (that share name
   + admin creds are straight from the recovered script; try `guest`/blank if refused).
4. EEL procedure end-to-end on a spare stick → inventory `ScreenShots_log/` contents (this alone
   gives us screenshots + whatever file walk the capture does — possibly already enough for
   Phase 2's EXEs? — check whether app binaries themselves appear).
5. Only then consider payload EXE (Phase 3 build or Phase 5 installer path).

## Round-2 stack prepared 2026-12-15 (Bonjour/SMB honeypot, no phone, no wire)

- avahi on this box **cannot publish `_smb._tcp.local`** ("Invalid service type",
  avahi-0.9rc2) → `tools/mdns_responder.py` answers the unit's boot-time 7-service
  scan itself: PTR `IHUShare._smb._tcp.local` + TXT `port=139 path=/`.
  Wire layout PROVEN 2026-12-15 three ways: (1) the car's ACTUAL QM bytes
  decoded — RFC1035 message compression (only `_ftp` spelled out, rest 0xC0
  pointers; naive matching never fires — responder now walks them, unit-tested
  on the real bytes); (2) our OWN avahi's answer packet in `A-20261214-213006.pcap`
  (`10.42.0.1.5353 > 224.0.0.251.5353`, record = NAME TERM TYPE(1) CLASS(2)
  TTL(4) RDLEN(2) RDATA, header flags 0x8400) — the responder emits exactly
  this; (3) loopback self-test on the real compressed query (`round2_readiness.sh`).
  Fedora kernel refuses multicast JOINs (ENODEV) but plain dst-224.0.0.251
  packets cross the wifi LAN both ways — PROVEN by that avahi packet itself.
- `tools/smb_dialect_probe.py` (:139, logs first bytes of any negotiation request)
  decides the SMB1-dialect question from the wire before we serve anything.
  Probe capture self-test PROVEN (`tools/tests/round2_readiness.sh`, no root).
- Serving SMB1 later: Fedora smbd 4.25.3 has `WITH_SMB1SERVER` but SMB1 is off by
  default (since 4.11); `server protocol`/`smb-port`/`null session` are unknown
  params there — `server min protocol = NT1` parses; needs root (corepath).
  `tools/tests/smb1_capability_check.sh` + pysmb client venv `lab/.venv-smb1`
  close that gap (UNRUN: needs sudo, run in your own shell).
- Chain script: `scripts/variant-e-bonjour-smb.sh` (sudo; :53/:139 DNAT + all
  loggers + E-*.pcap). Decisive events in order: our `> ff02::fb:5353` answer,
  DNS query for `IHUShare._smb._tcp.local`, car TCP SYN → `:139`, dialect bytes.
  Re-arm lever (fuse 36002-3 pull+refit 30 s) still UNVERIFIED.
- Research deliverables: `docs/updates/research-bonjour-smb-ports.md`,
  `docs/updates/research-openihu-engmode.md` (children interrupted by an
  overnight model stall; finished from their saved `artifacts/research_sources/`).
