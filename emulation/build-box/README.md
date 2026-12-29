# The Windows build VM

Compiles FileExport and the bench stubs for Windows CE 7 ARM. `../install-build-vm.py` creates
it; see the [setup guide](../README.md). It has no network by default and is driven through the
QEMU guest agent:

```sh
python3 emulation/build-box/guest.py up         # start it
python3 emulation/build-box/guest.py package    # build and collect the app package
python3 emulation/build-box/guest.py ps x.ps1   # run a script in it
```

| File | Purpose |
|---|---|
| `media.py` | what is downloaded, from where, with checksums |
| `autounattend.xml` | answers for Windows setup |
| `guest-setup.ps1` | the install steps inside Windows |
| `build-bench.bat`, `package-bench.ps1` | what `guest.py package` runs |
| `qt/` | the Qt build ([notes](qt/README.md)) |

The VM boots in BIOS mode without a TPM, because that works the same on every host. Windows
11's hardware checks are switched off in `autounattend.xml` for that reason. The local account
is `build`, password `build`.
