# Variant scripts — five ways to see the IHU's network traffic

Each is self-contained, needs `sudo` except the analysis step, and tears itself
down on Ctrl-C. They wrap `tools/hotspot_host.py`, `tools/ihu_mitm.py` and
`tools/ihu_sniff.py`; the reasoning and proven/inferred labels live in
docs/updates/ihu-inplace-access.md and docs/updates/ihu-connected-services-dns.md.

| Script | What it does | Needs | Status |
|---|---|---|---|
| `variant-a-sniff.sh <profile>` | Car and laptop join the **same existing** network (phone hotspot or home); laptop just listens | the phone/router must not isolate clients | **measured from the capture** — `arp -a` is the ARP *cache*, not a sensor, so the script decides after Ctrl-C from the pcap |
| `variant-b-ap-uplink.sh` | Laptop hosts the AP **and** gives the island a real uplink (wired `enp196s0f0`, or `UPDEV=<dongle>` in the car) so the unit reaches real servers | a second path off the island (cable or USB WiFi dongle) | **UNTESTED** routing combo — doubt it first if DNS stops resolving |
| `variant-c-ap-relay.sh` | Our AP + our own DNS answers (no uplink needed) | nothing extra | **read-only by default**: install-triggering paths stay blocked (no `--allow-install`) |
| `variant-d-usb-data.sh` | Car's USB data port via a fem-to-fem host-to-host cable: the laptop kernel becomes the USB **host**, so the unit's device descriptor (Manufacturer/Product/Serial) and any FAT volumes it presents appear in `journalctl -k` and `lsblk`; `--mount` ro-mounts new FAT volumes and lists them | the cable + the car presenting volumes | **UNTESTED premise** — whether this build answers on that port is measured by running it; enumeration is `ro` only (no fsck, no writes to the device) |
| `variant-e-bonjour-smb.sh` | Our AP + our own answers: the unit's boot-time `_smb._tcp.local` mDNS scan is answered by `mdns_responder.py` (PTR → IHUShare, resolved via our :53 relay) and its SMB1 negotiation is logged by `smb_dialect_probe.py` on :139 — observation, not service (no smbd) | an IHU boot to re-arm the scan (pull+refit fuse 36002-3, or ignition cycle) | **read-only** — nothing is ever written toward the car; no car-side settings, no telnet |

Common shape: bring the network up → capture to `artifacts/captures/<V>-<ts>.pcap`
→ tear down → analyse without privileges:

```
python3 tools/ihu_sniff.py parse --out artifacts/captures/C-<ts>.pcap
python3 tools/ihu_mitm.py report            # what the unit asked us for
```

Car-side settings (SSID + key) are always yours to type on the phone/car UI —
`hotspot_host.py up` prints the key once, into your own terminal, and nothing
here accepts a key as an argument.

## `sync_public.py` — one-way sync aoihu-lab → aoihu (public)

```
python3 scripts/sync_public.py --check   # report drift, change nothing (exit 1 on drift)
python3 scripts/sync_public.py --apply   # copy, run public test suite, commit (no push)
python3 scripts/sync_public.py --apply --push
```

Shared = paths tracked in **both** repos; they must stay byte-identical, and the
public CI (unittest discovery) catches references a move breaks. Deliberately
**never** synced: the curated public docs (`README.md`, `docs/README.md`,
`tools/README.md`, `docs/apps/sensus-app-sdk.md`,
`docs/updates/sensus-update-tool-analysis.md`) and the two docs-layout tests
(`tools/tests/test_doc_links.py` — each repo's copy encodes its own layout) — the
lab copies carry findings that
must not be published, so those edits are done by hand in the public repo.
Lab-only files (`tools/ihu_mitm.py`, `scripts/variant-*`, `docs/RESEARCH.md`, …)
and public-only files (`LICENSE`, most of `.github/`) are out of scope by construction.
`.github/workflows/emulation.yml` and `.gitattributes` exist in both and are shared.

