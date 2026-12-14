#!/usr/bin/env python3
"""map_enc.py — decode Volvo Sensus (SPA) map-update `.enc` containers.

docs/updates/sensus-update-tool-analysis.md §5.6: the map payload is XOR'd with a repeating 8-byte
keystream that varies per file family. The NDS-family key is proven (zero
runs + shared 64 B container header + common trailer; verified up to the
539 MB FTS member):

    NDS / .db / .zcf / .fcf / sha256sums.txt  ->  92 1b b9 6a 64 e0 19 af

Exceptions: PICTURE.BMP (two candidate keys, no `BM` magic found) and
DBINFO.ME.enc (longer, non-8-periodic keystream; first 57 bytes recovered
via known plaintext against the stick DBINFO).

Stdlib only:
    map_enc.py keys
    map_enc.py verify FILE
    map_enc.py decrypt FILE [-o OUT]
    map_enc.py decrypt-dir DIR [-o OUTDIR]
    map_enc.py zip-member ZIP NAME [-o OUT]
    map_enc.py decrypt-zip ZIP -o OUTDIR [--verify]
    map_enc.py encrypt FILE [-o OUT]      # plaintext -> .enc (XOR is symmetric)
    map_enc.py pack-zip DIR [-o OUT.zip]  # plaintext dir -> .enc member zip
"""
import argparse
import os
import shutil
import sys
import zipfile

KEY_NDS = bytes.fromhex("921bb96a64e019af")
BMP_CANDIDATES = (
    ("921b", bytes.fromhex("921bb96a64e019af")),
    ("b4c5", bytes.fromhex("b4c5e4b2ac0d5250")),
)
NDS_MAGIC = (bytes.fromhex("fd2b1503cc064d0e") +
             bytes.fromhex("f31a61ce70bb3243"))
TRAILER = bytes.fromhex("1688cbb06ea51fe7")


def family(name):
    n = os.path.basename(name).lower()
    if n.endswith((".nds.enc", ".db.enc", ".zcf.enc")):
        return "nds", KEY_NDS, "cracked"
    if n.endswith(".fcf.enc") or n == "sha256sums.txt.enc":
        return "nds", KEY_NDS, "probable"
    if n == "picture.bmp.enc":
        return "bmp", None, "open"
    if n == "dbinfo.me.enc":
        return "dbinfo", None, "open (longer ks)"
    return "unknown", None, "?"


def xor(b, key):
    return bytes(x ^ key[i % len(key)] for i, x in enumerate(b))


def xor_stream(src, dst, key, off=0, chunk=1 << 26):
    """Stream-XOR src->dst with `key`, continuing phase from byte `off`."""
    klen = len(key)
    while True:
        buf = src.read(chunk)
        if not buf:
            return
        ks = (key * (len(buf) // klen + 2))[off % klen:][:len(buf)]
        a = int.from_bytes(buf, 'little')
        b = int.from_bytes(ks, 'little')
        dst.write((a ^ b).to_bytes(len(buf), 'little'))
        off += len(buf)


def check_struct(path, fam):
    """(trailer_ok, magic_ok) of a decrypted member."""
    with open(path, 'rb') as fh:
        head = fh.read(16)
        fh.seek(-8, os.SEEK_END)
        tail = fh.read(8)
    trailer_ok = tail == TRAILER
    magic_ok = (head == NDS_MAGIC) if fam == 'nds' and \
        path.lower().endswith(('.nds', '.db', '.zcf')) else None
    return trailer_ok, magic_ok


def zerorun(b):
    best = cur = 0
    for i in range(0, len(b) - 7, 8):
        cur = cur + 1 if b[i:i + 8] == b"\0" * 8 else 0
        if cur > best:
            best = cur
    return best * 8


def report(pt):
    print(f"  magic   {pt[:16].hex()}  {'OK' if pt[:16] == NDS_MAGIC else '--'}")
    print(f"  trailer {pt[-8:].hex()}  {'OK' if pt[-8:] == TRAILER else '--'}")
    print(f"  zerorun {zerorun(pt)} B")


def load(path, member=None):
    if member is not None:
        with zipfile.ZipFile(path) as zf:
            with zf.open(member) as fh:
                return fh.read()
    with open(path, "rb") as fh:
        return fh.read()


def find_member(zf, name):
    names = zf.namelist()
    if name in names:
        return name
    hits = [n for n in names if n.endswith("/" + name) or os.path.basename(n) == name]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"zip member not found or ambiguous: {name!r} ({len(hits)} hits)")


def out_name(name, out):
    if out:
        return out
    return name[: -len(".enc")] if name.endswith(".enc") else name


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keys")
    p = sub.add_parser("verify"); p.add_argument("file"); p.add_argument("--member")
    p = sub.add_parser("decrypt"); p.add_argument("file"); p.add_argument("-o")
    p = sub.add_parser("decrypt-dir"); p.add_argument("dir"); p.add_argument("-o")
    p = sub.add_parser("zip-member"); p.add_argument("zip"); p.add_argument("name"); p.add_argument("-o")
    p = sub.add_parser("decrypt-zip"); p.add_argument("zip"); p.add_argument("-o"); p.add_argument("--verify", action="store_true")
    p = sub.add_parser("encrypt"); p.add_argument("file"); p.add_argument("-o")
    p = sub.add_parser("pack-zip"); p.add_argument("dir"); p.add_argument("-o")
    p.add_argument("--deflate", action="store_true",
                   help="deflate the container like stock packages (member bytes unchanged)")
    args = ap.parse_args()

    if args.cmd == "pack-zip":
        dst = args.o or args.dir.rstrip(os.sep) + ".zip"
        n = 0
        comp = zipfile.ZIP_DEFLATED if args.deflate else zipfile.ZIP_STORED
        with zipfile.ZipFile(dst, "w", compression=comp) as zf:
            for f in sorted(os.listdir(args.dir)):
                src = os.path.join(args.dir, f)
                if not os.path.isfile(src):
                    continue
                if f.endswith(".enc"):
                    print(f"skipping already-encrypted {f}")
                    continue
                fam, key, status = family(f + ".enc")
                if key is None:
                    sys.exit(f"error: no key for {f} ({fam} family, {status})")
                with open(src, "rb") as inp, zf.open(f + ".enc", "w") as out:
                    xor_stream(inp, out, key)
                print(f"{f} -> {f}.enc  [{fam}, {status}]")
                n += 1
        print(f"{n} member(s) -> {dst}")
        return

    if args.cmd == "encrypt":
        fam, key, status = family(os.path.basename(args.file) + ".enc")
        if key is None:
            sys.exit(f"error: no key for {fam} family ({status}) — cannot encrypt this family yet")
        dst = args.o or args.file + ".enc"
        with open(args.file, "rb") as src, open(dst, "wb") as out:
            xor_stream(src, out, key)
        print(f"{args.file} -> {dst}  [{fam} family, {status}]")
        return

    if args.cmd == "keys":
        print(f"nds family (.NDS/.db/.zcf/.fcf/sha256sums): {KEY_NDS.hex()}")
        for label, k in BMP_CANDIDATES:
            print(f"bmp candidate {label}: {k.hex()}")
        print("dbinfo.me: longer keystream; first 57 B recovered via "
              "known plaintext (docs/updates/sensus-update-tool-analysis.md §5.6)")
        return

    if args.cmd == "verify":
        fam, key, status = family(args.file)
        print(f"{os.path.basename(args.file)}  [{fam} family — {status}]")
        b = load(args.file, args.member)
        if key is None:
            for label, k in BMP_CANDIDATES:
                print(f" candidate {label}:")
                report(xor(b, k))
        else:
            report(xor(b, key))
        return

    if args.cmd == "decrypt":
        fam, key, status = family(args.file)
        b = load(args.file)
        pt = xor(b, key) if key else b
        dst = out_name(os.path.basename(args.file), args.o)
        with open(dst, "wb") as fh:
            fh.write(pt)
        note = "" if key else " (raw copy — no key yet)"
        print(f"{args.file} -> {dst}  [{fam} family, {status}]{note}")
        return

    if args.cmd == "decrypt-dir":
        outdir = args.o or args.dir.rstrip(os.sep) + "_dec"
        os.makedirs(outdir, exist_ok=True)
        n = 0
        for f in sorted(os.listdir(args.dir)):
            if not f.endswith(".enc"):
                continue
            fam, key, status = family(f)
            with open(os.path.join(args.dir, f), "rb") as fh:
                b = fh.read()
            pt = xor(b, key) if key else b
            with open(os.path.join(outdir, f[: -len(".enc")]), "wb") as fh:
                fh.write(pt)
            print(f"{f} -> {f[: -len('.enc')]}  [{fam}, {status}]")
            n += 1
        print(f"{n} file(s) -> {outdir}")
        return

    if args.cmd == "zip-member":
        with zipfile.ZipFile(args.zip) as zf:
            member = find_member(zf, args.name)
            with zf.open(member) as fh:
                b = fh.read()
        fam, key, status = family(member)
        pt = xor(b, key) if key else b
        dst = out_name(os.path.basename(member), args.o)
        with open(dst, "wb") as fh:
            fh.write(pt)
        print(f"{member} -> {dst}  [{fam} family, {status}]")
        return

    if args.cmd == "decrypt-zip":
        outdir = args.o or args.zip.rstrip(os.sep) + "_dec"
        os.makedirs(outdir, exist_ok=True)
        n = n_raw = n_trailer = n_magic = 0
        with zipfile.ZipFile(args.zip) as zf:
            infos = [i for i in zf.infolist()
                     if i.filename.lower().endswith(".enc")]
            for info in infos:
                base = os.path.basename(info.filename)
                dst = os.path.join(outdir, base[: -len(".enc")])
                fam, key, status = family(info.filename)
                with zf.open(info) as src, open(dst, "wb") as out:
                    if key:
                        xor_stream(src, out, key)
                    else:
                        shutil.copyfileobj(src, out)
                        n_raw += 1
                line = f"{base} -> {os.path.basename(dst)}  [{fam}, {status}]"
                if args.verify:
                    trailer_ok, magic_ok = check_struct(dst, fam)
                    n_trailer += trailer_ok
                    n_magic += magic_ok is True
                    line += (f"  {info.file_size:,} B"
                             f"  trailer={'OK' if trailer_ok else '--'}"
                             f"  magic="
                             f"{ {True: 'OK', False: '--', None: 'n/a'}[magic_ok] }")
                print(line)
                n += 1
        print(f"{n} member(s) -> {outdir}"
              + (f"  [trailer OK {n_trailer}/{n}, magic OK {n_magic},"
                 f" raw copies {n_raw}]" if args.verify else ""))
        return


if __name__ == "__main__":
    main()