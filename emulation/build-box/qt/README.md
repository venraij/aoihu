# Building Qt 5.1.0 for Windows CE 7

`build-qt.bat` does this inside the build VM; `../../install-build-vm.py` runs it. It builds
the four modules the bench needs: qtbase, qtjsbackend, qtdeclarative and qtquickcontrols.

The recipe is [sls13n/qt-toradex-wince7](https://github.com/sls13n/qt-toradex-wince7). It has
no licence, so it is downloaded, not copied here.

| File | Purpose |
|---|---|
| `build-qt.bat` | unpack, configure, build, install |
| `overlay.py` | applies the recipe's patch and ours, on the host |
| `fix-ce-sdk.py` | fills gaps in the Toradex SDK headers and libraries |
| `iostream` | minimal `<iostream>`, which the SDK lacks |
| `qt-5.1.0-wec7.patch` | our fixes to 17 Qt source files |

The patch is a set of changes to Qt and stays under Qt's own licences (LGPL 2.1 / GPL 3 and the
licences of its bundled third-party code), not this repo's.

If a build stops, run `build-qt.bat` again: it skips unpacking and configuring once those have
succeeded. Delete `C:\Qt\qt-toradex-build-5.1` to start over.
