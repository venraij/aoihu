# Sensus Update — map updates to USB from Linux / Windows / macOS

A runnable, shareable reimplementation of Volvo's **Sensus Update** tool for
SPA-platform cars (XC90/XC60/S90/V90/XC40/V60/V40 from ~2016, Sensus
Navigation 2016). It downloads the official HERE map updates onto a USB stick
that the car's infotainment unit (IHU) auto-detects and installs — no Windows,
no Wine, no Volvo account.

**GUI:** `sensus_gui.py` (tkinter — runs on Linux, Windows and macOS)
**CLI:** `sensus_update.py` (same engine, scriptable)

## Requirements

- Python **3.9+** with tkinter:
  - **Windows / macOS**: the [python.org](https://www.python.org/downloads/)
    installer includes tkinter. Nothing else to install.
  - **Fedora**: `sudo dnf install python3-tkinter`
  - **Debian/Ubuntu**: `sudo apt install python3-tk`
  - **Arch**: `sudo pacman -S python` (tkinter is bundled)
- Network access to Volvo's/Reloaded's delivery servers (plain HTTP, no auth).
- A USB stick: FAT32, exFAT or NTFS. Volvo recommends **128 GB** for the
  Europe-wide map, 64 GB North America, 32 GB other regions.

## Run

```
python3 sensus_gui.py          # GUI
python3 sensus_update.py list  # CLI: show regions + live status
```

## The flow (same as the stock Windows tool)

1. **Pick a package** — the catalog ships with the four known regions
   (benelux, europe, germany, france); live version/size/geofence are shown
   when you select one.
2. **Pick the target** — a removable USB stick is auto-detected (Linux/
   Windows/macOS), or choose any folder. The tool checks free space and the
   stick's filesystem before letting you start.
3. **Download** — parallel (3 files at a time), resumable (interrupted
   downloads continue where they stopped), verified per chunk (CRC32 chain
   from the manifest) plus whole-file MD5. You confirm before anything is
   written to a removable stick.
4. **Verify** — re-checks every file on the stick against the manifest
   (the stock tool's "Check Download").
5. **Eject** and put the stick in the car: switch on the infotainment system,
   insert the stick into the USB port, follow the instructions on the center
   display. The in-car upload takes 15 minutes to several hours.

Copy layout: the files exactly as listed by the manifest — **do not wrap them
in an extra folder**.

## CLI reference

```
sensus_update.py list                          # catalog + live manifest status
sensus_update.py inspect <pkg>                 # manifest details + stick layout
sensus_update.py geofence [pkg]                # geofence status for your IP
sensus_update.py download <pkg> -o DEST        # download (resume + verified)
sensus_update.py verify <pkg> -o DEST          # verify an existing download
sensus_update.py usb <pkg>                     # download straight to a stick
sensus_update.py bootstrap <region>            # fetch the official Volvo bootstrap
```

`<pkg>` = region slug (benelux/europe/germany/france), `app-runtime`/`ui`
(shared packages), a raw 24-hex package id, or a path to a saved manifest XML.

## Adding a region

The official bootstraps live at
`https://sensusupdate.volvocars.com/<windows|osx>/spa/<region>`. Each Windows
EXE embeds five 24-hex ids (two partner ids, the region's **vehicle package
id**, the UI package id, the app-runtime id) as UTF-16 strings in .rdata.
In the GUI: **Advanced → Add region from bootstrap…** (paste a slug or URL;
it scans the EXE, validates the vehicle manifest live, and saves to
`packages.json`). The same extraction is available headlessly via
`sensus_update.extract_package_ids()`.

Known regions (Dec 2026, all at map version 1560):

| region | product | package id | layout |
|---|---|---|---|
| benelux | EU_UR146_BE-LU-NL | 54d0c8ef9bafa209404b32cd | DBINFO + zip |
| europe | EU_904 | 546a1287ef91100850d3e1c3 | Melco MUD raw split image (60×1 GiB) |
| germany | EU_UR142_DE | 54d0c8b49bafa209404b32cb | DBINFO + split zips |
| france | EU_UR149_AD-FR-MC | 54d0c9839bafa209404b32d3 | DBINFO + split zips |

## Delivery scheme (how it works under the hood)

Reimplemented from the official Windows toolchain (static analysis +
proxy capture of the stock bootstrap under Wine):

```
manifest:  http://cache.manifests.reloadedtech.com/manifests/<packageId>/current.xml
nodelist:  http://cache.manifests.reloadedtech.com/nodes/<partnerId>.xml
data:      http://<node>/packages/<partnerId>/<packageId>/<versionId>/<path>
```

- Plain HTTP, no auth anywhere; data nodes are weighted CDN hosts
  (node9/10/12/15.reloadedtech.com, node14.rti-cdn.com) fetched via HTTP
  Range GETs at the manifest's per-file `chunksize`.
- The manifest's `<checksums>` field is a chain of per-chunk CRC32s
  (8 big-endian hex chars per chunk); `<md5>` is whole-file.
- Geofencing: each manifest version carries a `policy` + `countryCodes`
  list; your country comes from
  `http://events.analytics.reloadedtech.com/geo-location`.
- Enumeration is closed (S3 returns 403 on every listing guess) — package
  ids only come from the bootstraps or the IHU side.

## Safety notes

- **Geofence**: packages blocked for your location cannot be downloaded from
  the GUI (no override). The CLI has a `--force` flag — use it only if you
  know why the block exists.
- **Removable media**: the GUI confirms before the first write to a stick,
  blocks sticks too small for the package, and warns below Volvo's
  recommended sizes. It never reformats or deletes anything.
- **Interrupted downloads** resume from `.part` files; partial state lives in
  the per-OS state dir (Linux `~/.local/state/sensus-update/`, macOS
  `~/Library/Application Support/sensus-update/`, Windows
  `%LOCALAPPDATA%\sensus-update\`).
- Map payloads are **encrypted** (HERE licensing; every payload file is
  `.enc`). This tool fetches and verifies them; the container crypto was
  cracked 2026-12-10 (docs/updates/sensus-update-tool-analysis.md §5.6: per-family repeating 8-byte XOR,
  NDS-family key `921bb96a64e019af` proven) — `map_enc.py` decrypts them
  locally, the way the car's nav does internally.

## Legal

This tool contains **only original code** written from observed behavior and
public facts (URL schemes, manifest formats, checksum semantics). It does not
contain, and must not be used to redistribute, Volvo/Reloaded/HERE binaries,
UI assets, or map content. `bootstrap` fetches Volvo's own official files from
Volvo's official host, for your own reference. Not affiliated with Volvo Car
Corporation. Use at your own risk; map data licensing remains Volvo's/HERE's.
Network research tooling (`sensus_sdk.py netcheck`, `mdns_responder.py`,
`hotspot_host.py`, `ihu_sniff.py`, `ihu_mitm.py`, `smb_dialect_probe.py`,
`udp_probe.py`) only observes or answers the car's **own open-standards
protocols** (Bonjour/mDNS, SMB, DNS, port probes) on your own vehicle's
network — it does not bypass vehicle safety or technical protection measures
and publishes no Volvo/HERE binaries.

## Files

| file | role |
|---|---|
| `sensus_gui.py` | tkinter GUI (this folder is the whole app) |
| `sensus_update.py` | CLI + shared logic (catalog, geofence, layout, id extraction) |
| `sensus_dl.py` | download engine (manifest/node parsing, chunked Range GETs, resume, verify) |
| `sensus-cs/` | .NET/GTK4 port of the Sensus map-update tool — `SensusUpdate.Core` engine + GirCore GTK GUI, unit-tested; the Python tool stays as the reference implementation |
| `map_enc.py` | map `.enc` payload codec — per-family repeating 8-byte XOR keys (docs/updates/sensus-update-tool-analysis.md §5.6–5.7); `decrypt-zip` streams the whole Benelux zip (~1.3 GiB) with trailer/magic verification; `encrypt` re-encrypts plaintext -> `.enc` (symmetric XOR, byte-exact round-trip); `pack-zip [--deflate]` builds a stock-shaped `.enc` update zip from a plaintext dir (46/46 members byte-identical to stock on re-pack) |
| `mapimg.py` | FAT32 reader for the Melco market map image (`MapImageSPA.001..060` = raw dump of the IHU's `HDD2` volume): BPB parse, FAT chain walk, SFN dir listing, file extraction (docs/navigation/map-image-fat32.md) |
| `nds_container.py` | NDS-family container parser — 64 B header fields (magic/type/file-id/group), block geometry (size ≡ 8 mod 4096), trailer check; dumps every decrypted member in `map_full` (docs/navigation/nds-container.md) |
| `vbf_inspect.py` | VBF container decoder + payload unpacker: blob-chain walk (EOF-exact), `file_checksum` CRC-32 check, `decode`/`decode-all`, and `filemap` (description-block file map with L==l / A==loc / i==order cross-checks; `--verify` decodes + size-checks) — 0x10 payload is Okumura LZSS EI=10/EJ=4, per-blob CRC16 CCITT-FALSE over **decompressed** data (docs/updates/sensus-update-tool-analysis.md §5.5.5); C helper `vbf_lzss.c` compiles on first use |
| `vbf_make.py` | VBF generator: Okumura LZSS encoder + container packer — builds a self-consistent `.vbf` from any payload with correct CRC16/file_checksum; `verify` checks it with `vbf_inspect` |
| `sha256sums.py` | SHA256SUMS manifests — Europe volume format (577 records, installed-content hashes) + Benelux `.enc` slot view (docs/navigation/sha256sums-format.md) |
| `sensus_sdk.py` | **Sensus app SDK** — scaffold/package/deploy custom Qt apps over WiFi (telnet + share/FTP) or USB stick, plus `netcheck` (READ-ONLY discovery of the car's WiFi gateway + which IHU TCP services are reachable); see `docs/apps/sensus-app-sdk.md` |
| `mdns_responder.py` | raw Bonjour/mDNS responder: answers the IHU's boot-time `_smb._tcp`-style service scan (RFC1035-compressed questions) in avahi-verified answer layout; see `docs/updates/ihu-bonjour-smb-discovery.md` |
| `block_probe.py` | known-plaintext probes for the DBINFO.ME 8-byte block cipher — pair families (CFB/CBC/P-first), GF(2) affinity test, cipher sweep (DES/Blowfish/CAST5/RC2/RC5/IDEA), IV-naturality filter (docs/navigation/dbinfo-me-keystream.md) |
| `capture_inventory.py` | machine-readable inventory of every capture pcap in `artifacts/captures/` — DNS/mDNS/TCP/UDP counts per frame type (docs/updates/capture-analysis.md) |
| `hotspot_host.py` | **inverted network** — laptop hosts the AP (`nmcli device wifi hotspot`) and serves DHCP (RFC 5366 DISCOVER/OFFER/ACK codec here, NM's server otherwise) so the IHU joins *us*; probes the lease address on arrival. `plan` prints the commands without privileges; `up`/`watch`/`down` need sudo on our side, and one car-side WLAN setting (SSID + PSK) — docs/updates/ihu-inplace-access.md vector 3 |
| `ihu_sniff.py` | **passive capture** on the joined network (`tcpdump`, no tshark needed): `plan`/`capture`/`parse`, stdlib pcap reader + tcpdump dissection for names; found the IHU's `cnep`/`1.cep…c3.volvocars.com` DNS recursion, its queries to *our* `10.42.0.1:53`, and an mDNS `_smb._tcp.local` scan (docs/updates/ihu-connected-services-dns.md) |
| `ihu_mitm.py` | **DNS/HTTP interception** — `stage --apply` / `--undo` (NAT rules deleted by spec, never by index), `dns` (A records → laptop, UDP+TCP, binds `:53` by default, `--rules`/`--seed`/`refuse`, malformed rules abort with `file:line`), `http` (logs requests, serves `webroot/`, **403 on install paths** without `--allow-install`, realpath containment, truthful HEAD), `report` (TSV logs); 15 tests in `tools/tests/test_mitm_dns.py`, car-side behaviour UNTESTED (docs/updates/ihu-inplace-access.md Q1 pass 5) |
| `udp_probe.py` | protocol-specific UDP probe (DNS/mDNS/NTP shapes) against the joined unit — docs/updates/ihu-inplace-access.md |
| `smb_dialect_probe.py` | listens on TCP :139 and logs the SMB1 negotiation request the IHU sends — the dialect list answers the Bonjour-chain question without answering anything (docs/updates/ihu-bonjour-smb-discovery.md) |
| `make_cert_sha1.py` | re-sign the honey cert with SHA-1 (OpenSSL 4 refuses to sign SHA-1 certs itself); `verify_cert_sha1.py` checks the signature decodes to a structurally valid SHA-1 DigestInfo |
| `tls_tap.py` | TLS honey server for :443/:8883 — completes the IHU's handshake (real ServerHello + self-signed cert chain) and hex-logs the decrypted application data; logs the alert if the unit verifies the chain |
| `tls_tap_node.js` | version-negotiating TLS honey server on Node's OpenSSL 3.5 (real TLS1.0 records, unlike host OpenSSL 4.0 which fake-downgrades); same log schema as tls_tap.py |
| `../scripts/variant-*.sh` | the traffic-observation variants (A sniff an existing network, B AP+real uplink, C AP+own DNS answers, D USB-data port, E Bonjour/SMB) — see scripts/README.md |
| `packages.json` | region/package catalog + provenance notes |
| `README.md` | this file |