# Navigation — how HERE map data reaches the IHU

This folder holds the map-delivery path end to end: the `.enc`/NDS containers
the CDN serves, the SHA256SUMS manifests that index them, and the FAT32
volume that ends up installed on the unit.

## How to use it

Read in chain order — wire format → manifest → installed volume:

1. `nds-container.md` — the container on the wire (8 B header + 4 KiB blocks
   + SQLite-filestore trailer). Start here when touching any `.enc` file.
2. `sha256sums-format.md` — the manifest that lists the payloads; needed
   before decoding any package.
3. `map-image-fat32.md` — what the *installed* map volume looks like
   (Melco market image = raw FAT32 dump of the IHU's `HDD2` volume).

Pair each doc with the tool that exercises its claims:

| Doc | Tool that uses/verifies it |
|---|---|
| `nds-container.md` | `tools/nds_container.py`, `tools/map_enc.py`, `tools/sensus_dl.py` — covered offline by `tools/tests/test_nds_container.py` |
| `sha256sums-format.md` | `tools/sha256sums.py`, `tools/map_enc.py`, `tools/mapimg.py` — covered by `tools/tests/test_sha256sums.py` |
| `map-image-fat32.md` | `tools/mapimg.py` (FAT32 map-volume reader), `tools/tests/test_mapimg.py` |

Status snapshot: container structure and the Europe 577-record manifest
are established against real downloads; the Benelux 513-slot manifest body
is **open**. When a claim below that line matters, check the doc's own
**proven / inferred / open** labels — this table is a map, not the evidence.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.
