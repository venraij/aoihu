# Navigation — how HERE map data reaches the IHU

The map-delivery path end to end — containers on the wire, the manifests
that index them, the installed FAT32 volume — plus the crypto tracks
(C1–C4) against the per-file encryption of the map payload set.

## How to use it

Read in chain order — wire format → manifest → installed volume — then the
crypto probes, which assume the chain is understood:

1. `nds-container.md` — the container on the wire (8 B header + 4 KiB blocks
   + SQLite-filestore trailer). Start here when touching any `.enc` file.
2. `sha256sums-format.md` — the manifest that lists the payloads.
3. `map-image-fat32.md` — the *installed* map volume (Melco market image
   = raw FAT32 dump of the IHU's `HDD2` volume).
4. `dbinfo-me-keystream.md` — Track C3/C4: `DBINFO.ME.enc` — 57 B of
   keystream recovered by known plaintext; block-cipher probes next.
5. `bmp-key.md` — Track C1/C2: `PICTURE.BMP.enc` — two candidate XOR keys,
   both fail; **open**. Read after the keystream note — same cipher hunt,
   this one unsolved.

Pair each doc with the tool that exercises its claims:

| Doc | Tool that uses/verifies it |
|---|---|
| `nds-container.md` | `tools/nds_container.py`, `tools/map_enc.py`, `tools/sensus_dl.py` — offline: `tools/tests/test_nds_container.py` |
| `sha256sums-format.md` | `tools/sha256sums.py`, `tools/map_enc.py`, `tools/mapimg.py` — offline: `tools/tests/test_sha256sums.py` |
| `map-image-fat32.md` | `tools/mapimg.py` (FAT32 map-volume reader) — offline: `tools/tests/test_mapimg.py` |
| `dbinfo-me-keystream.md` | `tools/block_probe.py` (writes `.legacy.cnf`, see `tools/README.md`) — offline: `tools/tests/test_block_probe.py` |
| `bmp-key.md` | `tools/map_enc.py` (XOR/CBC attempts against `.enc` files) |

Status snapshot: container structure and the Europe 577-record manifest
are established; the Benelux 513-slot body is **open**, `PICTURE.BMP`
keying is **open**, `DBINFO.ME` is partially broken (57 B keystream).
Before building on any of these, check the doc's own
**proven / inferred / open** labels — this table is a map, not the evidence.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.