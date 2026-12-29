#!/usr/bin/env python3
"""Drop `Accessible.*` bindings from deployed Qt Quick Controls QML.

The bench Qt 5.1 build is configured with QT_NO_ACCESSIBILITY, so the attached
type does not exist and every Control fails to load. Edits deployed copies only.
usage: strip_accessible.py <app dir>/QtQuick
"""
import pathlib
import re
import sys

BINDING = re.compile(r"^[ \t]*Accessible\.\w+[ \t]*:.*\n", re.M)


def strip(text):
    return BINDING.subn("", text)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    total = 0
    for path in sorted(pathlib.Path(sys.argv[1]).rglob("*.qml")):
        raw = path.read_bytes().decode("utf-8")
        new, count = strip(raw)
        if count:
            path.write_bytes(new.encode("utf-8"))
            total += count
    print("removed %d Accessible bindings" % total)
