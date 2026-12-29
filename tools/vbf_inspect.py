#!/usr/bin/env python3
"""vbf_inspect.py — Volvo VBF (Volvo Backup File, "Convert HB2 to VBF For SPA")
inspect + decode tool. Solved 2026-12-13:

- Container: text header ending ``}\\r\\n`` + 6 zero bytes, payload at that
  offset (0x246 on our SPA VBFs); then a chain of
  ``[DATA_START u32 BE][DATA_LENGTH u32 BE][DATA][CRC16 u16 BE]`` blobs
  landing exactly on EOF.
- ``file_checksum`` = CRC-32 IEEE over payload..EOF (docs/updates/sensus-update-tool-analysis.md §5.5.4).
- Per-blob CRC16 = CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflect/xorout)
  over the DECOMPRESSED blob data.
- ``data_format_identifier 0x10`` payload codec = standard Haruhiko Okumura
  LZSS, EI=10 / EJ=4 (2..17 B matches, 1 KiB window, buffer init 0x20),
  MSB-first flag bits, 1 = literal (8 bits), 0 = match (10+4 bits), pos 0 =
  stream terminator. Bulk decode via the C helper in vbf_lzss.c.

Usage:
  vbf_inspect.py walk   FILE
  vbf_inspect.py crc    FILE                 # file_checksum vs header field
  vbf_inspect.py decode FILE INDEX -o OUT    # one blob (blob0/1 are small)
  vbf_inspect.py decode-all FILE -o DIR      # all blobs; verifies CRC16 each
  vbf_inspect.py filemap FILE [--verify]     # description-block file map + cross-checks

Decoded outputs get a content-based extension (.sqlite / .ini / .txt / .bin —
content_extension); an explicit -o names the file as given.
  vbf_inspect.py decode-blob-bytes BYTES     # stdin->stdout; fixture path
"""
import argparse, os, re, struct, subprocess, sys, zlib

PAYLOAD_RE = re.compile(rb"\}(?=\x00{4})")
# header text ends at `}`; payload starts immediately after at the first 0x00
# (first blob's DATA_START=0 gives the zero run; the 6 zeros seen in §5.5.1
# were loc(4) + DATA_LENGTH high bytes(2) of a small blob0 — not guaranteed,
# so match the loc=0 4-byte zero only).

# Container / CRC / LZSS format constants (module docstring and
# docs/updates/vbf-0x10-codec.md).
CRC16_INIT = 0xFFFF         # CCITT-FALSE init value
CRC16_POLY = 0x1021         # CCITT-FALSE polynomial
CRC16_LEN = 2               # trailing per-blob CRC16 (u16 BE)
BLOB_HEADER_LEN = 8         # DATA_START u32 + DATA_LENGTH u32
SQLITE_MAGIC = b"SQLite format 3\x00"
LZSS_LITERAL_BITS = 8       # flag=1: a literal byte follows
LZSS_POS_BITS = 10          # flag=0: match position field
LZSS_LEN_BITS = 4           # flag=0: match length field
LZSS_MIN_MATCH = 2          # length field encodes 2..17 bytes

def crc16_ccitt(data, init=CRC16_INIT):
    crc = init
    for b in data:
        crc = ((crc << 8) & 0xFFFF) ^ CRC_T[(crc >> 8) ^ b]
    return crc

CRC_T = []
def _mk_table():
    for i in range(256):
        c = i << 8
        for _ in range(8):
            c = (((c << 1) ^ CRC16_POLY) & 0xFFFF if c & 0x8000
                 else (c << 1) & 0xFFFF)
        CRC_T.append(c)
_mk_table()

def lzss_decode(data):
    """Pure-Python Okumura decoder (small blobs / tests)."""
    N = 1024
    buf = bytearray(b' ' * N)
    out = bytearray()
    r = 0
    bitbuf = 0
    bitnum = 8
    i = 0
    n = len(data)

    def getbit():
        nonlocal bitbuf, bitnum, i
        if bitnum == 8:
            if i >= n:
                bitbuf = 0
            else:
                bitbuf = data[i]
                i += 1
            bitnum = 0
        b = (bitbuf >> (7 - bitnum)) & 1
        bitnum += 1
        return b

    def getbits(k):
        x = 0
        for _ in range(k):
            x = (x << 1) | getbit()
        return x

    while i <= n:
        if getbit():
            c = getbits(LZSS_LITERAL_BITS)
            out.append(c)
            buf[r] = c
            r = (r + 1) & (N - 1)
        else:
            p = getbits(LZSS_POS_BITS)
            if p == 0:
                break
            l = getbits(LZSS_LEN_BITS)
            for k in range(l + LZSS_MIN_MATCH):
                c = buf[(p - 1 + k) & (N - 1)]
                out.append(c)
                buf[r] = c
                r = (r + 1) & (N - 1)
    return bytes(out)

class VBF:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            head = f.read(4096)
        m = PAYLOAD_RE.search(head)
        if not m:
            raise ValueError(f"{path}: no VBF header terminator (}}\\r\\n + 6 zero bytes)")
        self.payload_off = m.end()
        self.header = head[:self.payload_off].decode('latin1')
        self.fields = dict(re.findall(r'(\w+)\s*=\s*([^;\r\n]+);', self.header))

    def blobs(self):
        """Yield (index, file_off, loc, size, crc16) by walking with a sparse
        range reader (works on the full file without loading it)."""
        out = []
        off = self.payload_off
        f = open(self.path, 'rb')
        i = 0
        while True:
            f.seek(off)
            h = f.read(BLOB_HEADER_LEN)
            if len(h) < BLOB_HEADER_LEN:
                break
            loc, ln = struct.unpack('>II', h)
            f.seek(off + BLOB_HEADER_LEN + ln)
            c = f.read(CRC16_LEN)
            if len(c) < CRC16_LEN:
                out.append((i, off, loc, ln, None))
                break
            out.append((i, off, loc, ln, struct.unpack('>H', c)[0]))
            off += BLOB_HEADER_LEN + ln + CRC16_LEN
            i += 1
        f.close()
        return out

    def read_region(self, idx, maxbytes=None):
        """Compressed bytes of blob idx (for small blobs)."""
        for (i, off, loc, ln, crc) in self.blobs():
            if i == idx:
                n = min(ln, maxbytes) if maxbytes else ln
                with open(self.path, 'rb') as f:
                    f.seek(off + BLOB_HEADER_LEN)
                    return f.read(n)
        raise KeyError(idx)

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vbf_lzss.c')

def ensure_helper():
    src = HELPER
    exe = os.path.join(os.environ.get('XDG_CACHE_DIR', os.path.expanduser('~/.cache')),
                       'vbf_lzss')
    if os.path.exists(exe) and os.path.getmtime(exe) > os.path.getmtime(src):
        return exe
    subprocess.run(['cc', '-O2', '-o', exe, src], check=True)
    return exe

def content_extension(data):
    """Content-based extension for decoded output: SQLite -> .sqlite, a
    [section] line -> .ini, plain text -> .txt, anything else -> .bin."""
    if data[:len(SQLITE_MAGIC)] == SQLITE_MAGIC:
        return '.sqlite'
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return '.bin'
    for line in text.splitlines()[:64]:
        if re.match(r'\s*\[[A-Za-z0-9_.-]+\]\s*$', line):
            return '.ini'
    return '.txt'

def eof_exact(vbf, file_size=None):
    """True iff the blob chain lands exactly on EOF: the text header
    (payload_off) plus every blob record equals the file size. The walk's old
    exact= compared the chain alone to the file size, so it reported False on
    every real VBF (each carries a text header)."""
    if file_size is None:
        file_size = os.path.getsize(vbf.path)
    tot = sum(ln + BLOB_HEADER_LEN + CRC16_LEN
              for (_, _, _, ln, _) in vbf.blobs())
    return vbf.payload_off + tot == file_size

def parse_description(text):
    """Parse a VBF description block. `text` is decoded blob0 (the full header
    text). Returns (product, header, blocks, files), or None if there is no
    description block. The block is comma-separated quoted chunks that split
    KEY=*** mid-token; chunks[0] is the product name, the rest concatenate
    raw into a comma-separated stream. Keys are case-significant (B/L/A/C/P/
    S/N/M/Z/W/V/F vs a/l/i)."""
    m = re.search(r'description\s*=\s*\{(.*?)\}\s*;', text, re.S)
    if not m:
        return None
    chunks = re.findall(r'"([^"]*)"', m.group(1))
    if not chunks:
        return None
    product = chunks[0].strip()
    pairs = []
    for tok in ''.join(chunks[1:]).split(','):
        k, sep, val = tok.partition('=')
        if sep:
            pairs.append((k, val))
    header, blocks, files = {}, [], []
    cur_block = cur_file = None
    pending = {}
    for k, val in pairs:
        if k == 'B':
            cur_block = {'S': pending.pop('S', ''), 'N': pending.pop('N', ''), 'B': val}
            blocks.append(cur_block)
            cur_file = None
        elif k == 'F':
            cur_file = {'F': val}
            files.append(cur_file)
        elif k in ('L', 'A', 'C', 'P') and cur_block is not None:
            cur_block[k] = val
        elif k in ('a', 'l', 'i') and cur_file is not None:
            cur_file[k] = val
        elif k in ('S', 'N'):
            pending[k] = val
        elif k in ('M', 'Z', 'W', 'V'):
            header[k] = val
    return product, header, blocks, files


def filemap_report(v, verify=False):
    """Parse blob0's description block and print the declared file map with
    cross-checks against the blob chain (L==l, A==loc, i==order; with
    verify, also l==decoded size). Returns the parsed tuple or None."""
    text = lzss_decode(v.read_region(0)).decode('latin1')
    parsed = parse_description(text)
    if parsed is None:
        print("no description block in blob0")
        return None
    product, header, blocks, files = parsed
    blobs = v.blobs()
    loc_by_idx = {bi: loc for (bi, _off, loc, _ln, _crc) in blobs}
    comp_by_idx = {bi: ln for (bi, _off, _loc, ln, _crc) in blobs}
    print(f"product: {product}")
    print("header:  " + ", ".join(f"{k}={val}" for k, val in sorted(header.items())))
    for k, f in enumerate(files):
        blk = blocks[k] if k < len(blocks) else {}
        try:
            idx = int(f.get('i', str(k)), 16) + 1   # blob0 is the description
        except ValueError:
            idx = k + 1
        loc = loc_by_idx.get(idx)
        l_hex = f.get('l', '')
        checks = []
        if blk.get('L', '').upper() == l_hex.upper():
            checks.append('L==l')
        if loc is not None:
            try:
                if int(blk.get('A', '0'), 16) == loc:
                    checks.append('A==loc')
            except ValueError:
                pass
        if idx - 1 == k:
            checks.append('i==order')
        print(f"file[{k}] {f.get('F', '?')}")
        print(f"  i={f.get('i','?')} a={f.get('a','?')} l={l_hex} "
              f"(={int(l_hex, 16) if l_hex else 0} B) -> blob#{idx} "
              f"loc={loc if loc is None else hex(loc)} comp={comp_by_idx.get(idx)}")
        print(f"  block[{k}] B={blk.get('B','?')} L={blk.get('L','?')} "
              f"A={blk.get('A','?')} C={blk.get('C','?')}")
        print(f"  checks: {' '.join(checks) if checks else '(none)'}")
    if verify:
        exe = ensure_helper()
        for k, f in enumerate(files):
            try:
                idx = int(f.get('i', str(k)), 16) + 1
            except ValueError:
                idx = k + 1
            tmp = f"{v.path}.blob{idx}.verify"
            _ln, dl, _want, _got = decode_blob_file(v, idx, tmp, exe)
            os.remove(tmp)
            l_dec = int(f.get('l', '0'), 16)
            print(f"verify blob#{idx} {f.get('F','?')}: l={l_dec} decoded={dl} "
                  f"{'OK' if l_dec == dl else 'MISMATCH'}")
    return parsed

def decode_blob_file(vbf, idx, dst, helper):
    """Stream one blob's region through the C decoder to dst; verify CRC16."""
    for (i, off, loc, ln, crc) in vbf.blobs():
        if i == idx:
            break
    else:
        raise KeyError(idx)
    tmp = dst + '.cmp'
    with open(vbf.path, 'rb') as f, open(tmp, 'wb') as g:
        f.seek(off + BLOB_HEADER_LEN)
        rem = ln
        while rem > 0:
            b = f.read(min(1 << 24, rem))
            if not b:
                break
            g.write(b)
            rem -= len(b)
    subprocess.run([helper, tmp, dst], check=True)
    os.remove(tmp)
    with open(dst, 'rb') as f:
        got = crc16_ccitt_stream(f)
    return ln, os.path.getsize(dst), crc, got

def crc16_ccitt_stream(f, chunk=1 << 20):
    crc = CRC16_INIT
    while True:
        b = f.read(chunk)
        if not b:
            return crc
        crc = crc16_ccitt(b, crc)

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('walk'); p.add_argument('file')
    p = sub.add_parser('crc'); p.add_argument('file')
    p = sub.add_parser('decode'); p.add_argument('file'); p.add_argument('index', type=int)
    p.add_argument('-o')
    p = sub.add_parser('decode-all'); p.add_argument('file'); p.add_argument('-o')
    p = sub.add_parser('filemap'); p.add_argument('file'); p.add_argument('--verify', action='store_true')
    a = ap.parse_args()
    v = VBF(a.file)
    if a.cmd == 'walk':
        print(f"payload_off={v.payload_off:#x}  fields:")
        for k, val in sorted(v.fields.items()):
            print(f"  {k} = {val}")
        tot = 0
        for (i, off, loc, ln, crc) in v.blobs():
            print(f"  [{i}] off={off:#x} loc={loc:#x} len={ln:>12} ({ln/2**20:8.2f} MiB) "
                  f"crc16={crc:04x}")
            tot += ln + BLOB_HEADER_LEN + CRC16_LEN
        print(f"  chain bytes={tot} file={os.path.getsize(a.file)} exact={eof_exact(v)}")
    elif a.cmd == 'crc':
        want = int(v.fields.get('file_checksum', '0'), 16)
        with open(a.file, 'rb') as f:
            f.seek(v.payload_off)
            got = 0
            while True:
                b = f.read(1 << 24)
                if not b:
                    break
                got = zlib.crc32(b, got)
        print(f"file_checksum: header={want:08X} computed={got & 0xFFFFFFFF:08X} "
              f"match={want == (got & 0xFFFFFFFF)}")
    elif a.cmd == 'decode':
        if os.path.getsize(a.file) < 64 * 2**20:
            data = v.read_region(a.index)
            dec = lzss_decode(data)
            dst = a.o or f"{os.path.basename(a.file)}.blob{a.index}{content_extension(dec)}"
            open(dst, 'wb').write(dec)
            print(f"blob{a.index}: {len(data)} -> {len(dec)} B -> {dst}")
        else:
            exe = ensure_helper()
            ln, dl, want, got = decode_blob_file(v, a.index, a.o, exe)
            print(f"blob{a.index}: {ln} -> {dl} B  crc16 want={want:04x} got={got:04x} "
                  f"match={want==got}")
    elif a.cmd == 'decode-all':
        os.makedirs(a.o, exist_ok=True)
        exe = ensure_helper()
        for (i, off, loc, ln, want) in v.blobs():
            tmp = os.path.join(a.o, f".blob{i}.part")
            ln2, dl, _, got = decode_blob_file(v, i, tmp, exe)
            ext = content_extension(open(tmp, 'rb').read(64 * 1024))
            dst = os.path.join(a.o, f"blob{i}{ext}")
            os.replace(tmp, dst)
            print(f"blob{i}: loc={loc:#x} {ln} -> {dl} B crc16 {'OK' if want==got else f'FAIL {want:04x}!={got:04x}'} -> {dst}")
    elif a.cmd == 'filemap':
        filemap_report(v, verify=a.verify)

if __name__ == '__main__':
    main()
