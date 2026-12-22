#!/usr/bin/env python3
"""sensus_update.py — runnable Linux version of Volvo's Sensus Update tool
(SPA platform), built from the reverse-engineered Reloaded "Super Node
Delivery" flow (see docs/updates/sensus-update-tool-analysis.md §5.2 in this repo).

Replicates the stock Windows/Mac tool's flow:

  list       show the known package catalog + live manifest status
  inspect    manifest details + USB-stick layout type for a package
  geofence   geofence status for the current IP (stock: geo-location gate)
  download   download a package (resume + CDN failover + per-chunk CRC + MD5)
  verify     verify an existing download against the manifest
             (stock "Check Download" button)
  usb        download straight onto a USB stick (auto-detects removable
             FAT32/exFAT/NTFS volumes) — the stick the IHU auto-installs from
  bootstrap  fetch the official Volvo bootstrap EXE/DMG for a region
             (sensusupdate.volvocars.com — provenance/reference only)

Stock flow reference (volvocars.com support pages + SensusDownloadManager):
  1. Download the selected update to an EMPTY USB stick (FAT32/exFAT/NTFS;
     Volvo recommends 128 GB for the Europe map, 64 GB NA, 32 GB other).
  2. Switch on the infotainment system, insert the stick into the USB port,
     follow the instructions on the center display.
  3. The in-car upload can take 15 minutes to several hours.
  Copy files as listed by the manifest — do NOT wrap them in an extra folder.

<package> resolves to: a region slug (benelux/europe/germany/france), a
shared package name (app-runtime/ui), a raw 24-hex package id, or a path to
a saved manifest XML.

Examples:
  sensus_update.py list
  sensus_update.py inspect benelux
  sensus_update.py download benelux -o /run/media/<user>/USBSTICK
  sensus_update.py verify benelux -o /run/media/<user>/USBSTICK
  sensus_update.py usb benelux
  sensus_update.py download europe -o /mnt/stick --include MapImageSPA.001
  sensus_update.py bootstrap benelux --os windows -o ./official

Exit codes: 0 ok, 1 failure (bad geofence, verify mismatch, no USB, ...).
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sensus_dl  # noqa: E402

CATALOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "packages.json")
GEO_URL = "http://events.analytics.reloadedtech.com/geo-location"
STICK_FSTYPES = {"vfat", "exfat", "ntfs"}  # stock: FAT32, exFAT, NTFS >= 3.1

INSTRUCTION_STICK = (
    "Stick ready. Safely remove it, switch on the infotainment system, insert\n"
    "the stick into the USB port and follow the instructions on the center\n"
    "display. The in-car upload can take 15 minutes to several hours."
)
INSTRUCTION_FOLDER = (
    "Copy the downloaded files to an empty USB with FAT32, exFAT, or NTFS\n"
    "(version 3.1 or later) format to update the vehicle. Do not copy the\n"
    "enclosing folder to the USB. When all files have been copied, verify the\n"
    "download, then safely remove the USB from the computer and insert it\n"
    "into the USB port in the vehicle."
)


def load_catalog():
    with open(CATALOG_PATH) as f:
        return json.load(f)


def resolve_package(spec):
    """Return (pkg_dict, label) for a region slug / shared name / id / xml path."""
    cat = load_catalog()
    if os.path.exists(spec):
        # local saved manifest; defusedxml preferred (see sensus_dl import note)
        try:
            import defusedxml.ElementTree as ET
        except ImportError:
            import xml.etree.ElementTree as ET
        root = ET.parse(spec).getroot()
        pkg = sensus_dl.parse_manifest(root)
        return pkg, os.path.basename(spec)
    if len(spec) == 24 and all(c in "0123456789abcdef" for c in spec.lower()):
        pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(spec))
        return pkg, spec
    for region, info in cat.get("regions", {}).items():
        if region == spec.lower() or info.get("product", "").lower() == spec.lower():
            pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            return pkg, f"{region} ({info.get('product', '?')})"
    for name, info in cat.get("shared", {}).items():
        if name == spec.lower():
            pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            return pkg, f"{name} (shared)"
    for name, info in cat.get("products", {}).items():
        if not isinstance(info, dict):
            continue
        if name == spec.lower() or info.get("product", "").lower() == spec.lower():
            pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            return pkg, f"{name} (product)"
    sys.exit(f"error: unknown package '{spec}' (try: list)")


def extract_package_ids(path):
    """Extract embedded 24-hex package/partner ids from a Sensus Update
    bootstrap (Windows EXE). The ids sit in .rdata as UTF-16 strings; the
    third one (after the two partner ids) is the region's vehicle package.
    Mac DMGs need the inner EXE extracted/mounted first (compressed)."""
    import re as _re
    data = open(path, "rb").read()
    out = []
    cur, start, i, n = [], 0, 0, len(data)
    while i + 1 < n:
        cp = data[i] | (data[i + 1] << 8)
        if 0x20 <= cp < 0x7F:
            if not cur:
                start = i
            cur.append(chr(cp))
        else:
            if len(cur) >= 6:
                s = "".join(cur)
                if _re.fullmatch(r"[0-9a-f]{24}", s):
                    out.append((start, s))
            cur = []
        i += 2
    if len(cur) >= 6:
        s = "".join(cur)
        if _re.fullmatch(r"[0-9a-f]{24}", s):
            out.append((start, s))
    return out


def layout_type(files):
    names = [f["path"] for f in files]
    if any(n.startswith("MelcoMapUpdateMain") for n in names):
        return "raw split image (Melco MUD: descriptor + CHECKSUM + N x part)"
    if any(n.endswith(".zip") for n in names):
        if any("_of_" in n for n in names):
            return "split zips (+ DBINFO)"
        return "single zip (+ DBINFO)"
    return "unknown"


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def geofence_status(pkg, timeout=15):
    """Return (allowed: bool|None, detail). None = could not determine."""
    version_policy = None
    countries = set()
    # re-parse the raw manifest for version policy/countryCodes
    try:
        import defusedxml.ElementTree as ET
    except ImportError:
        import xml.etree.ElementTree as ET
    try:
        raw = sensus_dl.http_get(f"{sensus_dl.MANIFEST_HOST}/manifests/{pkg['packageId']}/current.xml")
        for enc in ("utf-8", "utf-16"):
            try:
                root = ET.fromstring(raw.decode(enc))
                break
            except (UnicodeDecodeError, ET.ParseError):
                continue
        else:
            return None, "cannot decode manifest"
        for v in root.findall("version"):
            if v.get("isActive") == "true":
                version_policy = (v.get("policy") or "None").lower()
                countries = {c.text.strip().upper() for c in v.findall("countryCodes/countryCode") if c.text}
                break
    except Exception as e:
        return None, f"manifest fetch failed: {e}"
    if version_policy in (None, "none") or not countries:
        return True, f"policy={version_policy or 'None'}, no country restrictions"
    try:
        geo = json.loads(sensus_dl.http_get(GEO_URL, timeout=timeout))
        cc = (geo.get("country_code") or "").upper()
    except Exception as e:
        return None, f"geolocation endpoint unreachable ({e}); policy={version_policy}"
    if version_policy == "blacklist":
        allowed = cc not in countries
        return allowed, f"policy=Blacklist, you={cc}, excluded={sorted(countries)}"
    if version_policy == "whitelist":  # inferred semantics, unobserved
        allowed = cc in countries
        return allowed, f"policy=Whitelist (inferred), you={cc}, allowed={sorted(countries)}"
    return None, f"unknown policy '{version_policy}'"


def make_progress():
    state = {"file": None, "done": 0, "total": 0}

    def progress(fname, chunk_i, n_chunks, done, total):
        if fname != state["file"]:
            state["file"], state["done"], state["total"] = fname, done, total
        else:
            state["done"], state["total"] = done, total
        pct = (done / total * 100) if total else 0
        bar = "#" * int(pct // 4)
        sys.stdout.write(f"\r  [{bar:<25}] {pct:5.1f}%  {human(done)}/{human(total)}  {fname[:40]}")
        sys.stdout.flush()

    return progress


def cmd_list(args):
    cat = load_catalog()
    print("Shared packages:")
    for name, info in cat.get("shared", {}).items():
        row = f"  {name:14} {info['packageId']}  "
        try:
            pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            row += f"{pkg.get('versionName', '?'):>8}  {human(sum(f['size'] for f in pkg['files']))}"
        except Exception as e:
            row += f"ERROR: {e}"
        print(row)
    print("\nRegional vehicle (map) packages:")
    for region, info in cat.get("regions", {}).items():
        row = f"  {region:10} {info['packageId']}  {info.get('product', '?'):22} "
        try:
            pkg = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            row += f"v{pkg.get('versionName', '?'):>6}  {human(sum(f['size'] for f in pkg['files'])):>10}  {len(pkg['files']):>3} files"
        except Exception as e:
            row += f"ERROR: {e}"
        print(row)
    print("\nAdd regions by extracting the package id from their official bootstrap:")
    print("  sensus_update.py bootstrap <region>   (see packages.json for the recipe)")


def cmd_inspect(args):
    pkg, label = resolve_package(args.package)
    print(f"package : {pkg['packageId']}  ({label})")
    print(f"name    : {pkg.get('name')}")
    print(f"version : {pkg.get('versionName')} ({pkg.get('versionId')})")
    print(f"partner : {pkg['partnerId']}")
    print(f"layout  : {layout_type(pkg['files'])}")
    total = sum(f["size"] for f in pkg["files"])
    print(f"total   : {human(total)} in {len(pkg['files'])} file(s)")
    allowed, detail = geofence_status(pkg)
    mark = {True: "ALLOWED", False: "BLOCKED", None: "UNKNOWN"}[allowed]
    print(f"geofence: {mark} — {detail}")
    print("\nfiles:")
    for f in pkg["files"]:
        print(f"  {f['path']:45} {human(f['size']):>10}  chunk={human(f['chunksize'])}")


def cmd_geofence(args):
    pkg, label = resolve_package(args.package) if args.package else (None, None)
    if pkg is None:
        # check all regions
        cat = load_catalog()
        for region, info in cat.get("regions", {}).items():
            p = sensus_dl.parse_manifest(sensus_dl.fetch_manifest(info["packageId"]))
            allowed, detail = geofence_status(p)
            print(f"  {region:10} { {True: 'ALLOWED', False: 'BLOCKED', None: 'UNKNOWN'}[allowed]:8} {detail}")
        return
    allowed, detail = geofence_status(pkg)
    print(f"{label}: { {True: 'ALLOWED', False: 'BLOCKED', None: 'UNKNOWN'}[allowed] } — {detail}")
    if allowed is False and not args.force:
        sys.exit(1)


def _download(pkg, label, dest, includes, skip_geofence, force, progress_on=True):
    total = sum(f["size"] for f in pkg["files"] if not includes or any(i in f["path"] for i in includes))
    print(f"package {pkg['packageId']} ({label})  version {pkg.get('versionName')}  -> {dest}")
    print(f"to download: {human(total)}")
    if not skip_geofence:
        allowed, detail = geofence_status(pkg)
        print(f"geofence: { {True: 'ALLOWED', False: 'BLOCKED', None: 'UNKNOWN'}[allowed] } — {detail}")
        if allowed is False and not force:
            sys.exit("error: geofence blocks this package for your location (--force to override)")
    nodes = sensus_dl.fetch_nodelist(pkg["partnerId"])
    node_order = sensus_dl.pick_nodes(nodes)
    print(f"nodes: {', '.join(n['host'] for n in node_order)}")
    os.makedirs(dest, exist_ok=True)
    progress = make_progress() if progress_on else None
    n_ok = n_skip = 0
    for f in pkg["files"]:
        if includes and not any(i in f["path"] for i in includes):
            continue
        fdest = os.path.join(dest, f["path"])
        if os.path.exists(fdest) and os.path.getsize(fdest) == f["size"]:
            print(f"  SKIP {f['path']}  (already on disk, {human(f['size'])})")
            n_ok += 1
            n_skip += 1
            continue
        try:
            sensus_dl.download_file(pkg, node_order, f, dest, progress=progress)
            n_ok += 1
            if progress:
                sys.stdout.write("\n")
            print(f"  OK  {f['path']}  ({human(f['size'])}, verified)")
        except Exception as e:
            if progress:
                sys.stdout.write("\n")
            sys.exit(f"error: {f['path']}: {e}")
    print(f"done — {n_ok} file(s) ok ({n_skip} skipped).")


def cmd_download(args):
    if not args.dest:
        sys.exit("error: download requires a target directory (-o DEST)")
    pkg, label = resolve_package(args.package)
    _download(pkg, label, args.dest, args.include, args.skip_geofence, args.force)
    print("\n" + INSTRUCTION_FOLDER)


def cmd_verify(args):
    pkg, label = resolve_package(args.package)
    print(f"verifying {pkg['packageId']} ({label}) in {args.dest}")
    fails = 0
    for f in pkg["files"]:
        if args.include and not any(i in f["path"] for i in args.include):
            continue
        path = os.path.join(args.dest, f["path"])
        if not os.path.exists(path):
            part = path + ".part"
            if os.path.exists(part):
                print(f"  INCOMPLETE  {f['path']}  (.part present, {human(os.path.getsize(part))}/{human(f['size'])}) — resume with: download")
            else:
                print(f"  MISSING   {f['path']}")
            fails += 1
            continue
        ok, reason = sensus_dl.verify_file(f, path)
        print(f"  {'OK       ' if ok else 'FAIL     '} {f['path']}" + ("" if ok else f"  ({reason})"))
        if not ok:
            fails += 1
    if fails:
        sys.exit(f"error: {fails} file(s) failed verification")
    print("all files verified — stick is good to go.")


def find_usb_sticks():
    """Return list of (mountpoint, fstype, label, size) for removable USB volumes."""
    try:
        out = subprocess.run(["lsblk", "-Jb", "-o", "NAME,MOUNTPOINT,FSTYPE,LABEL,SIZE,RM,TRAN"],
                             capture_output=True, text=True, timeout=15).stdout
        data = json.loads(out)
    except Exception:
        return []
    sticks = []

    def walk(dev):
        for d in dev.get("children", []) or []:
            walk(d)
        rm = dev.get("rm")
        tran = (dev.get("tran") or "").lower()
        mp = dev.get("mountpoint")
        if mp and (rm or tran == "usb"):
            sticks.append((mp, dev.get("fstype") or "?", dev.get("label") or "", dev.get("size") or 0))

    for d in data.get("blockdevices", []) or []:
        walk(d)
    return sticks


def cmd_usb(args):
    pkg, label = resolve_package(args.package)
    dest = args.dest
    if not dest:
        sticks = find_usb_sticks()
        if not sticks:
            sys.exit("error: no removable USB stick mounted (lsblk found none).\n"
                     "       Plug the stick in, or pass an explicit target with -o DEST.")
        if len(sticks) > 1:
            print("multiple removable volumes found:")
            for mp, fst, lab, size in sticks:
                print(f"  {mp}  ({fst}, {lab or 'no label'}, {human(int(size))})")
            sys.exit("error: pass the intended one explicitly with -o MOUNTPOINT")
        dest, fstype, lab, size = sticks[0]
        print(f"USB stick: {dest}  ({fstype}, {lab or 'no label'}, {human(int(size))})")
        if fstype.lower() not in STICK_FSTYPES:
            sys.exit(f"error: filesystem '{fstype}' is not FAT32/exFAT/NTFS "
                     "(the IHU may not read it). Reformat the stick or use -o with a valid target.")
        # non-empty check (stock wants an empty stick; warn only)
        entries = [e for e in os.listdir(dest) if not e.startswith(".") and e != "lost+found"]
        if entries:
            print(f"warning: stick is not empty ({len(entries)} top-level entries: "
                  f"{', '.join(entries[:5])}{'…' if len(entries) > 5 else ''}). "
                  "Stock instructions say to use an empty stick.")
    else:
        # explicit dest: sanity-check filesystem if it's a mountpoint
        try:
            out = subprocess.run(["findmnt", "-no", "FSTYPE", "--target", os.path.abspath(dest)],
                                 capture_output=True, text=True, timeout=10).stdout.strip()
            if out and out.lower() not in STICK_FSTYPES | {"udf", "iso9660"}:
                print(f"warning: {dest} is on '{out}' (stock supports FAT32/exFAT/NTFS)")
        except Exception:
            pass
    _download(pkg, label, dest, args.include, args.skip_geofence, args.force)
    print("\n" + INSTRUCTION_STICK)


def cmd_bootstrap(args):
    cat = load_catalog()
    region = args.region.lower()
    info = cat.get("regions", {}).get(region)
    if not info:
        sys.exit(f"error: unknown region '{region}' (known: {', '.join(cat.get('regions', {}))})")
    os_name = args.os
    fname = (info.get("bootstrap") or {}).get(os_name)
    if not fname:
        sys.exit(f"error: no {os_name} bootstrap listed for {region}")
    url = f"{cat['bootstrapHost']}/{os_name}/spa/{region}"
    dest_dir = args.dest or "."
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, fname)
    print(f"fetching {url} -> {dest}")
    try:
        sensus_dl.http_get(url, dest=dest, timeout=300)
    except Exception as e:
        sys.exit(f"error: {e}")
    import hashlib
    h = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    print(f"saved {human(os.path.getsize(dest))}  sha256={h}")
    print("note: reference/provenance copy — this tool does not need it;")
    print("      the package ids live in packages.json.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("Examples:", 1)[-1] if "Examples:" in (__doc__ or "") else None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="catalog + live manifest status")

    p = sub.add_parser("inspect", help="manifest details + stick layout")
    p.add_argument("package")

    p = sub.add_parser("geofence", help="geofence status for current IP")
    p.add_argument("package", nargs="?")
    p.add_argument("--force", action="store_true")

    for name, help_text in (("download", "download a package (resume + verified)"),
                            ("usb", "download straight onto a USB stick")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("package")
        p.add_argument("-o", "--dest", default=None,
                       help="target directory (required for download; optional for usb)")
        p.add_argument("--include", action="append", default=[],
                       help="only files whose path contains this substring (repeatable)")
        p.add_argument("--skip-geofence", action="store_true")
        p.add_argument("--force", action="store_true", help="override a geofence block")

    p = sub.add_parser("verify", help="verify an existing download (stock 'Check Download')")
    p.add_argument("package")
    p.add_argument("-o", "--dest", required=True)
    p.add_argument("--include", action="append", default=[])

    p = sub.add_parser("bootstrap", help="fetch the official Volvo bootstrap for a region")
    p.add_argument("region")
    p.add_argument("--os", choices=("windows", "osx"), default="windows")
    p.add_argument("-o", "--dest", default=None)

    args = ap.parse_args()
    {"list": cmd_list, "inspect": cmd_inspect, "geofence": cmd_geofence,
     "download": cmd_download, "verify": cmd_verify, "usb": cmd_usb,
     "bootstrap": cmd_bootstrap}[args.cmd](args)


if __name__ == "__main__":
    main()
