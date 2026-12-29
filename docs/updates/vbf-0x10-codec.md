# The 0x10 payload codec — "Convert HB2 to VBF" compression, public state of the art

Task E3 · 2026-12-11 · question: **is the `data_format_identifier = 0x10`
payload codec (Volvo/Sensus "Convert HB2 to VBF") documented or reimplemented
anywhere public?**

Status: answered — **yes for the format identity, no for a verified unpacker.**
The codec is an LZSS variant with a fully published parameter set; two public
implementations of the same parameter set exist (Ford lineage); the most
maintained Volvo tooling states it records those parameters *and* that nobody
has an unpacker. Local RE (docs/updates/sensus-update-tool-analysis.md §5.5.4) had already exhausted the
generic-compression negatives; this doc reconciles the public knowledge with
our blob-2 observations and writes the test plan.

> **2026-12-13 update — answered by our own decode:** the §6 test plan
> executed successfully: the codec is exactly **Okumura LZSS EI=10/EJ=4**
> (ring init `' '`, pos-0 terminator) — `tools/vbf_inspect.py` + `tools/vbf_lzss.c`
> decoded all 11 blobs of both stock VBFs with every per-blob CRC16 OK
> (CCITT-FALSE over DECOMPRESSED data). The earlier "exhaustively ruled out"
> reading was a first-pass decoder bug (terminator/stream-exhaustion handling).
> The VBFeditor line in the table below ("**Actually decodes 0x10**") was the
> right call; Sirse's "different variant" note referred to their own
> implementation gap, not a different algorithm. See docs/updates/sensus-update-tool-analysis.md
> §5.5.5.

> Reconstruction note: the E3 background agent ran 2026-12-10/11 and died
> before writing this file (sourcegraph SSE parse error on its last call);
> findings reconstructed from its transcript (`delegation/live/
> deleg_21794e6f/task-1.log`) + sources in `artifacts/research_sources/e3/`
> (sirse/, vbfeditor/, sg_dfi.txt, walled fetches). Companion:
> `docs/updates/vbf-ihu-install.md` (E1), `docs/updates/sensus-update-tool-analysis.md` §5.5.4.

## TL;DR

1. **0x10 = Compressed (LZSS).** The enum comment is public: `0x00 =
   Uncompressed, 0x10 = Compressed, 0x80 = Delta Encoded and no compress,
   0x90 = Compressed and Delta Encoded` [2]; compression introduced in VBF
   2.4 (Ford Fusion/MK5 era) [8]; "0x10 means the block is LZSS compressed"
   [6]; "pure LZSS, sliding window 10 bit, repeat 4 bit — called
   **FordSWDL005**", optionally followed by AES-CBC [8].
2. **The exact parameters are public** — Okumura LZSS with EI=10 (window
   1024), EJ=4 (match length 2..17), P=1, one continuous bitwise flag stream;
   block layout unchanged, `len` = compressed length, **CRC covers the
   decompressed bytes** [11]. Identical constants in qvbf's `lzss.cpp` [24]
   and VBFeditor's `lzss.hpp` ("SmartGauges's modifications", the code that
   actually decodes 0x10) [9a].
3. **But: no verified unpacker.** Sirse/VolvoTools (P3 flasher, the most
   active Volvo tooling) refuses packed files — *"Volvo uses its own LZSS
   variant, not the generic one in LZSSCompressor"*; *"we do not pack, and
   there is no unpacker either"* [11]. Sourcegraph sweep of all GitHub for
   `data_format_identifier` found nothing beyond the known tools (only lcms2
   false positives) [sg_dfi].
4. **Reconciliation with our local RE** (§5.5.4): deflate/zlib/LZMA/bzip2/
   brotli all fail on blob 2; entropy 7.879; 0x7e record framing + counter
   `(17+34k) mod 256`; per-blob CRC-16 fails 511 variants over compressed
   data. Sirse's "CRC covers the decompressed bytes" independently confirms
   our leading CRC hypothesis — and "its own variant, not the generic one"
   means the Okumura code is the *parameter* reference, not necessarily a
   byte-compatible decoder. The test plan (§6) is cheap and decides it.

## 1. The format identity — convergent evidence

| Source | Claim |
|---|---|
| fl.ru 5351070, quoting a genuine `VBF CONVERT 5.2.0` Volvo header [2] | `// 0x00 = Uncompressed, 0x10 = Compressed, 0x80 = Delta Encoded and no compress, 0x90 = Compressed and Delta Encoded` — the full enum incl. the delta-encoding variants |
| EWYan/vbf-tool README [7] | "data_format_identifier: 0x00 = Uncompressed, 0x10 = Compressed"; generator emulates "VBF CONVERT ver. 5.10.0"; `config.rs` carries a `Compressed` toggle; VBB script sets `ECUaddr`, `ImageOffset`, `VerificationBlockStartAddr` |
| MicroHacker "VBF 2.4+ format" (tasicky, 2020-03-09) [8] | compression since VBF 2.4 (Ford Fusion/MK5); header comment "0x00 = Uncompressed, 0x10 = Compressed"; "it is: LZSS data compression — this is **pure LZSS**. Sliding window is 10 bit length, (10Bit/4Bit acc. Fordcompression with bit coded repeat character is 4 bits. **called FordSWDL005**). value of plain text or repeated data. Encryption may also occur: Ford compression (LZSS 10/4) followed by **AES CBC** encryption." |
| I CAN Hack ch. 16 [6] | "The data_format_identifier selects how the block data is encoded. 0x00 is raw; **0x10 means the block is LZSS compressed** (Lempel-Ziv-Storer-Szymanski, an LZ77 variant that drops back-references shorter than the break-even length)"; recommends qvbf as the tool that shows the LZSS layer; cites Storer & Szymanski, JACM 29(4), 1982 |
| cartechnology.co.uk thread 115196 (2026-02-02) [ct] | "VBF Files Decompiling" — Ford Edge instrument cluster NT4T-14C026 firmware, LZSS (fetch JS-walled; search snippet) |
| Sirse/VolvoTools commits [11] | see §2 — the parameters, and the packed-file refusal |
| docs/updates/sensus-update-tool-analysis.md §5.5.4 [16] | our headers carry `data_format_identifier = 0x10`, generator "Convert HB2 to VBF For SPA" v2.5.36/35; EWYan cited for the 0x00/0x10 semantics |

## 2. The parameter set (Sirse's commit record — the authoritative one)

Sirse/VolvoTools, commit **"vbf: record the Volvo LZSS parameters next to the
packed-file refusal"** (2026-08-16) [11], verbatim:

> We refuse packed VBFs because there is no unpacker. Note what would be
> needed so the next attempt does not start from scratch: **Volvo uses its own
> LZSS variant, not the generic one in LZSSCompressor — window 1024 (EI=10),
> match length 2..17 (EJ=4), threshold P=1, one continuous bitwise flag
> stream.** The block layout is unchanged, **len is the compressed length**,
> and the **CRC covers the decompressed bytes**, so unpacking verifies itself.
>
> No verified packed sample exists in this repo, so the refusal stands.

Commit **"vbf: parse data_format_identifier and refuse packed files"**
(2026-07-26) [11]:

> The key wasn't in the grammar at all, so any VBF carrying it failed to parse
> outright. ... **0x00 is plain data, anything else (0x10 is the compressed
> one) means the chunk payload is packed.** We have no unpacker, and writing
> that to an ECU as-is bricks it, so refuse.

Commit **"common: delete the dead compression layer"** (2026-08-22) [11]:

> CompressorFactory::create had zero callers, and on the P3-only fork packed
> VBFs are refused outright (isPackedDataFormat), so LZSSCompressor and
> BoschCompressor were unreachable — **we do not pack, and there is no
> unpacker either.**

So: the format's own compression enum (0x00/0x10/0x80/0x90 [2]), the family
(LZSS [6][8]), the parameters (EI=10/EJ=4/P=1, window 1024, match 2..17
[11]), the stream shape (continuous bitwise flag stream [11]), the length
semantics (compressed length in the block header [11]) and the CRC scope
(decompressed bytes [11]) are all **public knowledge**. What is not public is
the *exact byte-level dialect* Volvo's encoder emits ("its own variant, not
the generic one") and any code that round-trips it.

## 3. Bit-level layout (from the public implementations)

qvbf's `lzss.cpp` is Haruhiko Okumura's public-domain LZSS [24]; VBFeditor's
`lzss.hpp` is the same algorithm "with SmartGauges's modifications" — a
bit-buffered C++ port [9a]. Both:

```
EI = 10            window/buffer size N = 1 << EI = 1024 (ring buffer)
EJ = 4             length field width
P  = 1             matches of length <= P are emitted as literals
F  = (1 << EJ) + P = 20   lookahead buffer size
```

Stream encoding (MSB-first bit buffer, `mask` starts 128, shifts right per
bit; new byte pulled when mask hits 0):

| Flag bit | Then | Meaning |
|---|---|---|
| `1` | 8 bits | literal byte `c` → output; ring buffer updated |
| `0` | 10 bits + 4 bits | match: `i` = offset field, `j` = length field; `i == 0` → **end of stream**; else copy `j + 2` bytes from `buffer[(i - 1 + k) & 1023]`, k = 0..j+1 (match length 2..17) |

Encoder side: match found with length `y > P` → emit `0`, offset (`y-2`
companion field, distance stored `& (N-1)`), length `y - 2`; literals → `1` +
byte. Ring-buffer wrap is `r &= (N - 1)` — matches are **always from the
current 1024-byte window**; the decoder's `EXPECT_DEC_RATIO` constant
(`(F*8 + 13)/14 → 12`, expected `(12+1)/2 = 6`) is Okumura's stock expansion
estimate.

The full decoder is ~60 lines of C in both repos — a stdlib-Python port is an
hour of work (test plan §6).

## 4. Public implementations (the landscape)

| Project | LZSS code | Status for 0x10 |
|---|---|---|
| smartgauges/qvbf [24] | `lzss.cpp` — Okumura public domain, EI=10 EJ=4 P=1 | VBF **editor** showing/editing the LZSS layer; Ford-lineage usage; no Volvo packed sample confirmed |
| bigunclemax/VBFeditor [9a] | `VbfEditor/lib/lzss.hpp` — same constants, bit-buffered port ("SmartGauges's modifications"); `vbf.cpp`: `if (VBF_DATA_LZSS == m_data_format) section_data = lzss::decode(section_data)` | **Actually decodes 0x10** — the only public code that takes a VBF and unpacks it; Ford VBF 2.x tool; untested against Volvo packed SPA files |
| Sirse/VolvoTools [11] | had `LZSSCompressor` (generic Okumura) + `BoschCompressor` in the common layer; **deleted 2026-08-22 as dead code** (zero callers); `CompressionType { None, LZSS, Bosch }` survives only as data.yaml metadata (`ECUInfo::compressionType`) | refuses packed files; records the parameters; **states no unpacker exists** |
| EWYan/vbf-tool [7] | none (generator; `Compressed` toggle sets the identifier) | generator side only |
| autors/vbf-rs [25] | none; `crc16_ccitt_false` + `crc32_iso_hdlc` | CRC reference for the per-blob CRC question |
| consp/vbfdecode [22], gorgiaxx/vbf_extractor [21], VBFlasher [23] | none | container/header parsers |

Negative sweeps: **Sourcegraph** streaming code search across GitHub for
`data_format_identifier` (archived+forks included) → 25 C matches, all
`lcms2`'s `DATA_FORMAT_IDENTIFIER` ICC tag (cmscgats.c vendored everywhere) +
one quix-streams docs false positive [sg_dfi]. GitHub code search / grep.app
were unavailable mid-search (partial coverage; the known tools were found by
other means). Walled fetches: cartechnology 115196, pcmhacking, CSDN VBF
article (JS/CDN walls; titles+snippets only).

## 5. Local RE status (docs/updates/sensus-update-tool-analysis.md §5.5.4, 2026-12-09/10)

Recap of what the artifacts already established:

- Blob 2 of the Gracenote VBF (328,985,830 B; first 8–31 MB analyzed):
  raw deflate / zlib / LZMA (dicts 1–512 MB, props-byte-derived lc/lp/pb,
  offsets 0–32) / bzip2 / raw brotli — **all fail at byte 0**; no zlib
  substreams at any offset; no fixed-position byte fields (residue classes
  mod 8…128); no repeated 4 KiB blocks; **entropy 7.879 bits/B** (compressed,
  not encrypted); per-blob compression ratios 1.47–2.48×.
- **0x7e record framing**: speech VBF filler region — 0x7e every 15 bytes,
  each followed by counter byte `(17 + 34k) mod 256` and 0x3c/0x3d; filler
  units repeat with an exact **5877-byte period** (20+ identical periods).
  Gracenote blob2: 0x7e density 0.17% (under-random 0.39% → escaped marker);
  delta-15 stays the dominant inter-marker distance; record spans 2…1920+ B.
- Sparse-bitmap-like leading region of blob2 (single-bit bytes dominate).
- Per-blob CRC-16: CCITT-FALSE + **511** poly/init/reflect/xorout variants all
  fail on the two small blobs, over data-only / header+data / skip-offset
  (1…256) / chained-init ranges. Leading hypothesis: **CRC covers the
  decompressed data** — §2's Sirse commit confirms this independently.
- The container facts that feed the decode: `DATA_LENGTH` = compressed length
  [11] → the blob walk landing EOF-exact [16] is consistent; decode is
  per-blob, flag stream continuous within a blob.

### Reconciliation hypotheses (to test, §6)

- **H1 — byte-compatible Okumura dialect.** Volvo's variant = Okumura with
  these exact parameters; "its own variant" only means "not the generic code
  we shipped". Test: run the strict decoder on blob 2 from offset 0; if it
  decodes without hitting a bad offset and the CRC-16 (once the polynomial is
  known) verifies over the output → solved.
- **H2 — structural deviation.** The dialect differs (flag-stream sync across
  block boundaries, bit order, literal/match field order, window seeding,
  initial-buffer state). Test: decode statistics vs Okumura expectations —
  flag-1 frequency, first divergence point, reversed bit order (LSB-first),
  per-block flag reset, 0x7e treated as an escape marker.
- **H3 — the 0x7e/counter layer sits *under* the codec** (a pre-compression
  record-framing layer of the HB2 converter, or a post-compression wrapper).
  Evidence for: regular 15-byte marker spacing + arithmetic counter + exact
  5877-byte filler period reads like a *record* structure, not LZSS output
  (LZSS flag bits would not space markers so regularly). If the counter layer
  wraps compressed records, the decoder must be applied per record.
- The speech filler's exact 5877-byte period is the best oracle: if the
  filler is repeated pre-compression records, the decoded stream should show
  the period too (or the encoded filler should decode to a long constant
  run — which LZSS would compress to near-nothing, matching the 1.47–2.48×
  ratios being modest).

## 6. Test plan (cheap, artifacts in hand)

Note: `$SCRATCH/voice_control/` was pruned 2026-12-11 — re-slice with
Range-GETs (`sensus_update.py`/curl against the CDN nodelist; heads are
enough for the codec question).

1. Slice blob 2's first 1–8 MB (Gracenote) + the speech filler region +
   blob 0/1 (606 B + 72 B — small blobs may be *uncompressed* even in a 0x10
   file; check them first, they're the cheapest oracle).
2. Port the Okumura decoder to stdlib Python (bit reader, 1024 ring, 10+4
   fields, `i == 0` → EOF) — ~60 lines, TDD against qvbf/VBFeditor constants.
3. Run H1: decode blob 2 from offset 0, record first divergence. Also try
   LSB-first bit order and per-block flag resets (H2 variants).
4. If a plausible decode exists: sweep the CRC-16 family (CCITT-FALSE,
   kermit, xmodem, ... — autors' two variants first [25]) over the
   **decompressed** data against the blob CRC fields (`ae85`, `de44`, …).
   A hit confirms both the dialect and the CRC scope.
5. Check the 5877-byte filler period in the decoded speech stream (H3).
6. Whatever the outcome → `docs/updates/vbf-0x10-codec.md` update +
   `tools/vbf_inspect.py` (E2) gets a `decode` mode.

## 7. Ford relatives (the lineage)

- VBF block compression exists since **VBF 2.4** (Ford Fusion/MK5 era);
  versions V2.2 → V4.0 in the wild [8].
- Ford's implementation is named **"FordSWDL005"**: LZSS 10-bit window /
  4-bit repeat, bit-coded repeat character [8] — same 10/4 shape as Volvo's.
- Ford may layer **AES-CBC after the LZSS** ("Encryption may also occur")
  [8] — no AES observed in our blob 2 (entropy 7.879 not 8.0; no fixed-position
  fields), so the SPA path is compression-only — **inferred**.
- Ford cluster decompiling thread (NT4T-14C026, Feb 2026) [ct] — active
  community working the same format today.
- qvbf + VBFeditor are Ford-lineage tools — their Okumura decoders were
  written for Ford's 0x10, and per Sirse the *parameters* match Volvo's.

## 8. Known / unknown

| Known (public) | Unknown |
|---|---|
| Enum 0x00/0x10/0x80/0x90 (+delta variants) [2] | Whether 0x80/0x90 (delta) ever appears in SPA products |
| Family: LZSS; "pure LZSS" 10/4 = FordSWDL005 [6][8] | The exact dialect deviation ("its own variant" [11] — what differs?) |
| Parameters: window 1024, match 2..17, P=1, continuous bitwise flag stream [11] | Flag-stream sync: per-blob reset? pre-seeded window? initial-buffer state? |
| `len` = compressed length; block layout unchanged [11] | Whether the 0x7e/counter layer sits under, over, or inside the codec (H3) |
| CRC covers **decompressed** bytes [11] | The per-blob CRC-16 polynomial (verify after decode) |
| Public Okumura implementations (qvbf, VBFeditor) [24][9a] | Any verified round-trip against a Volvo packed file |
| AES-CBC possible on the Ford side [8] | Whether the IHU decoder lives in MapUpdate/OTAManager or SBL (F2.3) |
| HB2 container: 96-byte directory blocks after a zero region [15]; blob 0 = the product-info/description record (decodes to the header text + the `description = { }` file map), PROVEN on Gracenote (606 B) + the IHU 3.0 OS (606 B) / app (458 B) VBFs — not the HB2 directory | How the HB2 96-byte directory (if any) relates to the VBF blob chain |

**Verification update (2026-12-29).** The 0x10 decoder (`tools/vbf_inspect.py`)
now verifies on the IHU 3.0 OS/app reload pair too: every blob of both files
decodes CRC16-clean (CCITT-FALSE over decompressed data), and both blob chains
are EOF-exact (`payload_off + chain == filesize`; the walk `exact=` flag was
fixed to include the header offset). One codec observation: NK_Main is a
`_Comp` (pre-compressed) payload and its 0x10 blob is *larger* compressed
(67,200,850) than decompressed (66,803,036) — the LZSS layer slightly expands
incompressible input rather than forcing a shrink. blob 0 is confirmed the
product-info/description record (table above), closing the "blob 0 =
directory?" unknown.

## 9. RE entry points (when IHU artifacts land — F2)

- **Targets**: `MapUpdate.exe` / `OTAManager.exe` (IHU updater), **SBL**
  (bootloader — it writes to flash, so the unpacker may live there), the nav
  stack; OpenIHU's "complete VBF reload files for IHU and OS" + HDD image.
- **Strings to grep**: `LZSS`, `data_format_identifier`, `Convert HB2`,
  `Compressed`, `isPacked`, `unpack`, `FordSWDL005`, `SWDL`.
- **Function shapes**: a bit-reader with mask 128 / shift-right; a 1024-entry
  ring buffer (`& 0x3FF`); 10-bit offset + 4-bit length field reads; a
  per-blob loop CRC-16-ing the *output*; the 0x80/0x90 delta path if present.
- **Tools**: REA 7.0 / Hopper `--armv7` (docs/apps/sensus-app-sdk.md §7).
- **Verification**: decode a known blob (e.g. blob 0/1 of the Gracenote VBF,
  606 + 72 B) → CRC-16 over the result matches `ae85`/`de44` → decoder proven
  before touching blob 2.

## Sources

[1] (see docs/updates/vbf-ihu-install.md §2 — mk4-wiki)
[2] fl.ru project 5351070 (VBF CONVERT 5.2.0 header quote) —
    https://www.fl.ru/projects/5351070/sobrat-vbf-fayl.html
[6] I CAN Hack ch. 16 "OEM Update Files" (Ford VBF: 0x10 = LZSS) —
    https://icanhack.nl/knowledge-base/…
[7] EWYan/vbf-tool — https://github.com/EWYan/vbf-tool
[8] MicroHacker "VBF 2.4+ format" (tasicky, 2020-03-09) — LZSS 10/4,
    FordSWDL005, AES-CBC note
[9a] bigunclemax/VBFeditor — https://github.com/bigunclemax/VBFeditor
    (VbfEditor/lib/lzss.hpp; vbf.cpp VBF_DATA_LZSS decode path)
[11] Sirse/VolvoTools — https://github.com/Sirse/VolvoTools
    commits 2026-07-26 / 2026-08-16 / 2026-08-22 (verbatim quotes in §2;
    full messages in `artifacts/research_sources/e3/sirse_commits.json`)
[15] dnicotra/hb2parser — https://github.com/dnicotra/hb2parser
[16] repo: docs/updates/sensus-update-tool-analysis.md §5.5.4 (local RE negatives + 0x7e framing)
[21] gorgiaxx/vbf_extractor — https://github.com/gorgiaxx/vbf_extractor
[22] consp/vbfdecode — https://github.com/consp/vbfdecode
[23] daftracing/VBFlasher — https://github.com/daftracing/VBFlasher
[24] smartgauges/qvbf — https://github.com/smartgauges/qvbf (lzss.cpp;
    copy at `artifacts/research_sources/e1/qvbf_lzss.cpp`)
[25] autors/vbf-rs — https://github.com/autors/vbf-rs
[ct] cartechnology.co.uk thread 115196 "VBF Files Decompiling" (2026-02-02;
    JS-walled, snippet only)
[sg_dfi] Sourcegraph streaming search, `data_format_identifier`, all GitHub,
    archived+forks — `artifacts/research_sources/e3/sg_dfi.txt` (25 C
    matches, all lcms2 false positives)