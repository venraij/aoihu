#!/usr/bin/env python3
"""Make the zip of patched Qt source files that build-qt.bat unpacks over the stock source.

Applies the recipe's patch (sls13n/qt-toradex-wince7) and then ours. Done here, in plain
Python, because neither Windows nor every host has a patch tool.
"""
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OURS = os.path.join(HERE, "qt-5.1.0-wec7.patch")
TOP = "qt-everywhere-opensource-src-5.1.0/"


def apply(patch, read, files):
    """Apply a unified diff to files ({name: bytes}, filled through read()). Contexts must match
    exactly, apart from line endings; each file keeps its own."""
    lines, i, name, shift = patch.split(b"\n"), 0, None, 0
    while i < len(lines):
        if lines[i].startswith(b"+++ "):
            name = re.match(rb"\+\+\+ [^/\s]+/([^\t\r]+)", lines[i]).group(1).decode().strip()
            if name not in files:
                files[name] = read(name)
            shift = 0
        m = re.match(rb"@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@", lines[i])
        i += 1
        if not m:
            continue
        old, new = [], []
        want_old, want_new = int(m.group(2) or 1), int(m.group(3) or 1)
        while len(old) < want_old or len(new) < want_new:
            tag, text = lines[i][:1], lines[i][1:].rstrip(b"\r")
            i += 1
            if tag != b"+":
                old.append(text)
            if tag != b"-":
                new.append(text)
        eol = b"\r\n" if b"\r\n" in files[name] else b"\n"
        body = files[name].replace(b"\r\n", b"\n").split(b"\n")
        at = int(m.group(1)) - 1 + shift
        if body[at:at + len(old)] != old:
            raise SystemExit("%s: patch does not fit at line %d" % (name, at + 1))
        body[at:at + len(old)] = new
        shift += len(new) - len(old)
        files[name] = eol.join(body)


def make(qt_zip, recipe_zip, out):
    files = {}
    with zipfile.ZipFile(qt_zip) as qt, zipfile.ZipFile(recipe_zip) as recipe:
        patches = [recipe.read(n) for n in recipe.namelist() if n.endswith(".patch")]
        with open(OURS, "rb") as f:
            patches.append(f.read())
        for patch in patches:
            apply(patch, lambda name: qt.read(TOP + name), files)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            z.writestr(TOP + name, files[name])
    return len(files)
