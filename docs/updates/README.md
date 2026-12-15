# Updates — the update chain: toolchain, stick contract, VBF payloads

This folder covers the update delivery itself: what Volvo's stock Windows
tool does, what the IHU accepts on a USB stick, and how VBF payloads are
packed and installed.

## How to use it

Read in this order — each doc answers the previous one's open cells:

1. `sensus-update-tool-analysis.md` — the entry point for any "what does
   Volvo's own tool do?" question (manifests, CDN path, `.enc` payloads,
   map/VBF install flow). The living analysis our `tools/` reimplement.
2. `ihu-usb-contract.md` — the stick the IHU actually accepts: detection
   & install matrix, labelled **proven / inferred / open** per cell. This
   is the spec `sensus_update.py` must satisfy.
3. `vbf-ihu-install.md` — how Gracenote/speech VBF files get detected and
   installed on the unit (blob chain; CRC16 over *decompressed* data).
4. `vbf-0x10-codec.md` — the `data_format_identifier=0x10` payload codec:
   **SOLVED** as Okumura LZSS EI=10/EJ=4; a verified unpacker is still
   **open**. Read last; it is the deepest layer of the VBF chain.
5. `ihu-bonjour-smb-discovery.md` — off-stick delivery: the unit scans
   Bonjour service types itself at boot (`_smb._tcp.local` included); the
   answer wire format is byte-proven, the unit's follow-through on it is
   **open**. Relevant to the WiFi deploy path in
   `docs/apps/sensus-app-sdk.md` §5.1.

Pair each doc with the tool that exercises its claims:

| Doc | Tool that uses/verifies it |
|---|---|
| `sensus-update-tool-analysis.md` | `tools/sensus_update.py`, `tools/sensus_gui.py`, `tools/sensus_dl.py`, `tools/packages.json` |
| `ihu-usb-contract.md` | `tools/sensus_update.py` (produces sticks to this contract), `tools/vbf_make.py` (payload side) |
| `vbf-ihu-install.md` | `tools/vbf_inspect.py`, `tools/sensus_update.py` |
| `vbf-0x10-codec.md` | `tools/vbf_inspect.py`, `tools/vbf_lzss.c`, `tools/vbf_make.py` — codec covered offline by `tools/tests/test_vbf_inspect.py`, `tools/tests/test_vbf_make.py` |
| `ihu-bonjour-smb-discovery.md` | `tools/mdns_responder.py` (raw Bonjour responder) — wire format covered offline by `tools/tests/test_mdns_responder.py` against the unit's captured packet bytes |

Anything labelled **open** here is a decision point for the toolchain, not
a gap in the docs — check the labels before building on a claim.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.
