# FileExport — Sensus IHU file-browser + export-to-USB tool

A **utility**, not a media surface. It is the "custom app" route from
`docs/updates/research-custom-app-vbf-file-export.md`: inject a piece of software
that browses the IHU filesystem, exports selected files to a USB stick, and (as a
stretch) serves a file browser over HTTP to a laptop.

It is deliberately built to **answer the open research questions from the log** even
when the UI or network is unavailable — every volume, mount, write and HTTP-bind is
logged to `\Temp\FileExport.log`.

## What it does

| Feature | Implementation | Research question it answers |
|---|---|---|
| Browse the IHU filesystem | `FileBrowserModel` (C++ `QDir` model; Qt 5.1 QML cannot enumerate the FS itself) | Can a running app walk the `\HDD3` tree? |
| Detect the USB stick | `UsbExporter::detectUsb()` probes candidate WinCE mount points + logs which exist/are writable | **Where does the stick mount, and is it writable?** (the crux) |
| Export selected files → USB | `UsbExporter::exportFiles()` (chunked copy, collision-safe names) | Can the app **write** to the stick? |
| Network file browser | `HttpServer` (minimal HTTP/1.0 on :8080, directory listing + file download) | Does the inbound-TCP stack answer? (currently silent 1–65535) |

## Layout

    app/                    package payload -> deployed to \HDD3\Qt\0x00000080\app
      ManifestFile.ini      shell discovery metadata (FormatVersion 4, Qt 511)
      qml/main.qml          UI: path bar, drive buttons, file list, export button
      icon.png / tile.png   shell tile art
    src/main.cpp            entry point; wires fileBrowser/usbExporter/httpServer
    src/FileBrowserModel.{h,cpp}   QDir directory model + volume probe
    src/UsbExporter.{h,cpp}        USB detection + export
    src/HttpServer.{h,cpp}         HTTP file server
    project/FileExport.pro  qmake project (Qt 5.1.1 CE7-ARM)
    data/                   writable app state -> \HDD3\Qt\0x00000080\data
    build/                  `sensus_sdk.py pack` output (0x00000080/ + package.json)

## Build (needs the Windows toolchain — not available on this Linux box)

Per `docs/apps/sensus-app-sdk.md` §4: a Windows VM with **VS2008 (vC9) + Qt 5.1.1
CE7-ARM (Toradex build)**, `SENSUS_SDK` pointing at a dir containing `spa/sensus_spa.pri`
(here: `vendor/sensus-sdk/sdk`).

    set SENSUS_SDK=<path>\sensus-sdk\sdk
    cd project
    qmake && nmake          remakes FileExport.exe into ../app/

Until the toolchain is up, the SDK's two prebuilt example EXEs are the only on-hardware
payloads; this project's EXE must be built on the Windows box before it can run.

## Pack / deploy

    # assemble build/0x00000080 + package.json (MD5 manifest)
    python3 tools/sensus_sdk.py pack apps/FileExport_app

    # USB sideload layout (writes 0x00000080/ + README to the stick)
    python3 tools/sensus_sdk.py usb apps/FileExport_app <stick>

    # WiFi sideload once inbound TCP is enabled (telnet :23 + share/FTP)
    python3 tools/sensus_sdk.py deploy apps/FileExport_app --ip <IHU_IP> --launch

## Known unknowns (car-session crux)

1. **USB-stick visibility/write from a running app** — unobserved; `detectUsb()` +
   `testWrite()` probe and log it. The export button depends on this.
2. **Install path** — Volvo's documented SPA app install is OTA/Download-Center only
   (TJ 30592, TJ 31543.4.3); USB app install is undocumented. Options: stick-borne
   package detection, an installer-app, or telnet/SMB sideload after enablement.
3. **Inbound TCP** — silent 1–65535 today, so the HTTP server binds but is not
   reachable from a laptop until an enablement step (engineering mode / VIDA) is found.