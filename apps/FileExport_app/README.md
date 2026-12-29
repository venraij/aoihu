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
| Export selected files → USB | `UsbExporter::exportFiles()` (cooperative 16 KiB chunks, progress/Cancel, collision-safe names; cancelled partial destination removed) | Can the app **write** to the stick? |
| Network file browser + HTTP status | `HttpServer` (minimal HTTP/1.0 on :8080, directory listing + file download; port/root/listening/error/client-count/last-request properties) + `FirewallManager` (`CeFirewallManager.exe`) | Does the inbound-TCP stack answer? (VM socket/status tests pass; real-car reachability remains open) |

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

1. **USB-stick visibility/write from a running app** — VM export cancel/success
   tests pass, but real-car media behavior remains open; `detectUsb()` +
   `testWrite()` probe and log it. Export is cooperative 16 KiB chunks with
   progress/Cancel, not a single uninterruptible copy.
2. **Install path** — Volvo's documented SPA app install is OTA/Download-Center only
   (TJ 30592, TJ 31543.4.3); USB app install is undocumented. Options: stick-borne
   package detection, an installer-app, or telnet/SMB sideload after enablement.
3. **Inbound TCP / firewall** — VM socket/status tests pass, but real-car
   reachability remains open. `FirewallManager` wraps `CeFirewallManager.exe`;
   the HTTP panel shows port, root, listening/error, client count and last
   request. Add the permit with
   `CeFirewallManager.exe add in tcp port 8080 name FileExportHttp`; `clear all`
   is not used. Sources: <https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/README.md>
   and <https://raw.githubusercontent.com/sls13n/sensus-ihu/main/ce-firewall-manager/src/main.c>.
