#!/usr/bin/env python3
"""
sensus_sdk.py — Sensus app SDK for SPA-platform Volvos (IHU 3.0/3.1/3.2, CE7 ARM).

Build, package and install custom Qt apps on the Sensus infotainment unit,
over WiFi (telnet + network share/FTP) or a USB stick.

Commands:
    new       Scaffold a new app project
    pack      Assemble a project into a deployable package (0xXXXXXXXX tree + manifest)
    probe     Probe an IHU: telnet banner, shell.exe, process list
    netcheck  READ-ONLY car WiFi discovery (gateway, subnet, reachable services)
    ps        List running processes on the IHU
    deploy    Kill process -> transfer files -> MD5 verify -> (re)launch
    logs      Pull \\Temp\\<App>.log from the IHU
    usb       Write a package to a USB stick (sideload layout)
    info      Show package contents + checksums

Transfer backends for deploy/logs:
    share   IHU filesystem mounted locally (smbfs/CIFS/sls13n-style Z:)
    ftp     CE FileDB FTP server (if present on the unit)
    telnet  process control always; log read best-effort

Only Python stdlib. See docs/apps/sensus-app-sdk.md for the full spec and RE evidence.
"""

import argparse
import ftplib
import hashlib
import json
import os
import re
import socket
import stat
import sys
import time

# ---------------------------------------------------------------- constants

# RFC 854 telnet command codes.
IAC = 255
DONT = 254
DO = 253
WONT = 252
WILL = 251
SB = 250
SE = 240

DEFAULT_TELNET_PORT = 23
DEFAULT_IHU_ROOT = r"\HDD3\Qt"          # where the shell discovers apps
DEFAULT_PACKAGE_ID = 0x00000080         # first "our" slot (stock apps: 0x02..0x42, examples 0x7B)
THIRDPARTY_ID_MAX = 0x000000FF

# Timing defaults: telnet reads (ms), socket timeouts (seconds).
DEFAULT_TELNET_TIMEOUT = 5.0   # seconds — telnet socket timeout
BANNER_IDLE_MS = 400           # banner read ends after this idle gap
BANNER_DEADLINE_MS = 1500      # banner read hard deadline
TELNET_IDLE_MS = 350           # command read ends after this idle gap
TELNET_DEADLINE_MS = 6000      # command read hard deadline
PUMP_POLL_S = 0.05             # socket poll slice inside TelnetClient._pump
MS_PER_SECOND = 1000           # seconds <-> milliseconds
DEFAULT_PROBE_TIMEOUT = 3.0    # seconds — tcp_probe/netcheck default
DEFAULT_FTP_TIMEOUT = 10.0     # seconds — FtpBackend default
DEFAULT_CMD_TIMEOUT = 6        # seconds — --cmd-timeout default
DEFAULT_KILL_WAIT_MS = 1500    # ms to wait after killing the app
SCAN_WORKERS = 64              # threads for the netcheck --full-scan sweep

MANIFEST_TEMPLATE = """[Common]
FormatVersion = 4
PackageID = {package_id:#010x}
PartNumber = "00000000AA"
QtVersionRequirement = 511
ApplicationCategory = 3
AudioOutputPriority = 1
ApplicationVersion = 1
UseApplicationMemory = 10240
IconPath = "icon.png"
IconPathOTA = "icon.png"
EnableMaximizedTile = 1
ViewProcessName = "{exe_name}"
ApplicationName = "{display_name}"

[ApplicationNameENG_US]
ApplicationName = "{display_name}"

[ApplicationNameENG_UK]
ApplicationName = "{display_name}"

[TTSNameENG_US]
ApplicationNameTTS = "{display_name}"

[TTSNameENG_UK]
ApplicationNameTTS = "{display_name}"

[Framework]
AppStatus = "Debug"
AppIcon = "tile.png"
EnableAnalytics = false
JenkinsBuildNumber = "0"
AppGitHash = "local"
FrameworkGitHash = "unknown"
QtBaseGitHash = "unknown"
BuildToolsGitHash = "unknown"
JenkinsBuildLauncherGitHash = "unknown"
ProjectApplicationName = "{exe_stem}"
ProjectName = "{exe_stem}"
"""

MAIN_QML_TEMPLATE = """import QtQuick 2
import QtQuick.Window 2
import QtQuick.Controls 1

// Sensus app canvas: SpaApplicationArea is a fixed 768x1024 root.
// Fullscreen: request via the shell bridge (C++ HmiShellBridge::requestFullscreenView)
// or the Viewer object exposed in QML context.

Rectangle {{
    id: root
    width: 768
    height: 1024
    color: "#141414"

    Column {{
        anchors.centerIn: parent
        spacing: 24

        Text {{
            text: "{display_name}"
            color: "#ffffff"
            font.pixelSize: 64
        }}
        Text {{
            text: "Sensus SDK — hello world"
            color: "#8a8a8a"
            font.pixelSize: 28
        }}
    }}
}}
"""

PRO_TEMPLATE = """# Sensus SDK app project — build with Qt 5.1.1 CE7-ARM qmake + VS2008 (vC9)
TEMPLATE = app
TARGET = {exe_stem}
DESTDIR = ../app

CONFIG += qt qml_release sdk_no_debug_info
CONFIG -= debug_and_release

include($$(SENSUS_SDK)/spa/sensus_spa.pri)

SOURCES += src/main.cpp
RESOURCES += resources.qrc
"""

MAIN_CPP_TEMPLATE = """#include <QGuiApplication>
#include <QQuickView>
#include <QQmlEngine>
#include <QTimer>
#include <QUrl>

#include "DeviceLog.h"
#include "HmiShellBridge.h"
#include "ShellQmlObjects.h"

// Minimal Sensus SPA app skeleton, modelled on sensus-sdk's examples.
// Build: qmake && nmake (VS2008, Qt 5.1.1 CE7-ARM). See docs/apps/sensus-app-sdk.md.

int main(int argc, char *argv[])
{{
    DeviceLog::initialize();
    DeviceLog::installQtMessageHandler();

    QGuiApplication app(argc, argv);

    QQuickView view;
    view.setResizeMode(QQuickView::SizeRootObjectToView);
    registerHmiEnumsQmlTypes();
    registerSpaApplicationViewerQmlType();

    const QString appDir = DeviceLog::appDirPath();
    if (!appDir.isEmpty()) {{
        QDir::setCurrent(appDir);
        view.engine()->addImportPath(appDir);
    }}

    HmiShellBridge shell(&view);
    shell.initialize();
    shell.exposeToQml();

    view.setSource(QUrl::fromLocalFile(DeviceLog::appFilePath("qml/main.qml")));
    view.show();

    // Ask the shell for the fullscreen surface (HMI layout state 4).
    QTimer::singleShot(300, &shell, SLOT(requestFullscreenView()));
    QTimer::singleShot(1000, &shell, SLOT(requestFullscreenView()));

    return app.exec();
}}
"""

LOCAL_SETTINGS_TEMPLATE = """[General]
; writable app state; the shell/app manager keeps data\\ alongside app\\
"""


# ---------------------------------------------------------------- helpers

def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root):
    """Relative paths (posix separators) of every file under root."""
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for name in sorted(files):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            out.append(rel)
    return sorted(out)


def ihu_path(*parts):
    out = []
    for p in parts:
        p = p.replace("/", "\\").strip("\\")
        if p:
            out.append(p)
    return "\\".join(out)


def find_project(app_path):
    """Locate a project root from any path inside it."""
    p = os.path.abspath(app_path)
    while True:
        if os.path.isfile(os.path.join(p, "app", "ManifestFile.ini")):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent


def read_manifest(project):
    ini = os.path.join(project, "app", "ManifestFile.ini")
    text = open(ini, "r", encoding="utf-8").read()
    fields = {}
    for m in re.finditer(r"^(\w+)\s*=\s*(.+?)\s*$", text, re.M):
        fields[m.group(1)] = m.group(2).strip('"')
    return fields


# ---------------------------------------------------------------- telnet

class TelnetClient:
    """Minimal RFC 854 client: refuses all option negotiation, strips IAC."""

    def __init__(self, host, port=DEFAULT_TELNET_PORT,
             timeout=DEFAULT_TELNET_TIMEOUT):
        self.host, self.port, self.timeout = host, port, timeout
        self.sock = None

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        banner = self._read(idle_ms=BANNER_IDLE_MS, deadline_ms=BANNER_DEADLINE_MS)
        return banner

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def _pump(self, buf, deadline_ms):
        """Read what's available, handling IAC sequences. Returns True if data seen."""
        assert self.sock is not None
        self.sock.settimeout(PUMP_POLL_S)
        try:
            data = self.sock.recv(4096)
        except socket.timeout:
            data = b""
        except OSError:
            data = b""
        i = 0
        while i < len(data):
            b = data[i]
            if b != IAC:
                buf.append(b)
                i += 1
                continue
            # IAC sequence
            if i + 1 >= len(data):
                i += 1
                continue
            cmd = data[i + 1]
            if cmd in (DO, DONT, WILL, WONT):
                if i + 2 < len(data):
                    opt = data[i + 2]
                    i += 3
                    if cmd in (DO, DONT):
                        # refuse: answer WONT for DO, WONT for DONT
                        self.sock.sendall(bytes([IAC, WONT, opt]))
                    # WILL/WON'T: no reply needed
                else:
                    i += 2
            elif cmd == SB:
                # skip subnegotiation until IAC SE
                j = i + 2
                while j + 1 < len(data) and not (data[j] == IAC and data[j + 1] == SE):
                    j += 1
                i = j + 2 if j + 1 < len(data) else len(data)
            else:
                i += 2
        return bool(data)

    def _read(self, idle_ms=TELNET_IDLE_MS, deadline_ms=TELNET_DEADLINE_MS):
        buf = bytearray()
        deadline = time.monotonic() * MS_PER_SECOND + deadline_ms
        last = time.monotonic() * MS_PER_SECOND
        while time.monotonic() * MS_PER_SECOND < deadline:
            saw = self._pump(buf, deadline_ms)
            now = time.monotonic() * MS_PER_SECOND
            if saw:
                last = now
            elif buf and now - last >= idle_ms:
                break
        return bytes(buf).decode("ascii", errors="replace")

    def command(self, cmd, deadline_ms=TELNET_DEADLINE_MS,
            idle_ms=TELNET_IDLE_MS):
        assert self.sock is not None
        self.sock.sendall((cmd + "\r\n").encode("ascii"))
        return self._read(idle_ms=idle_ms, deadline_ms=deadline_ms)


PROC_RE = re.compile(r"^\s*P(?P<slot>\d+):\s+(?P<name>\S+)\s+(?P<handle>[0-9a-fA-F]+)")


def parse_processes(output):
    procs = []
    for line in output.splitlines():
        m = PROC_RE.match(line)
        if m:
            procs.append({
                "slot": int(m.group("slot")),
                "name": m.group("name"),
                "handle": m.group("handle"),
                "line": line.strip(),
            })
    return procs


# ---------------------------------------------------------------- network discovery (read-only)
#
# Phase 0 helper: answer "which host on the car's WiFi is the IHU, and which
# of its services can we reach from a joined client?" — without sending the
# unit a single byte. Verdicts are calibrated against a control address so a
# silent firewall can be told apart from a live host with the port closed.

# Well-known ports on the car network (SERVICE_PORTS maps them to the
# install-path services; docs/apps/sensus-app-sdk.md §5.1).
PORT_TELNET = 23
PORT_FTP = 21
PORT_NETBIOS_SMB = 139      # SMB session service (the Z: share)
PORT_SMB_NAME = 389         # SMB name service
PORT_NETBIOS_TRANSPORT = 1139
PORT_HTTP = 80              # captive portal / FileDB

# POSIX errnos behind the tcp_probe verdicts.
ERRNO_REFUSED = 111          # ECONNREFUSED — host up, nothing bound
ERRNO_NET_UNREACHABLE = 101  # ENETUNREACH — no route to the host
ERRNO_HOST_UNREACHABLE = 113 # EHOSTUNREACH — host not answering

SERVICE_PORTS = {          # what the WiFi install path (docs/apps/sensus-app-sdk.md §5.1) needs
    PORT_TELNET:            "telnet  (shell.exe process control)",
    PORT_FTP:               "FTP     (CE FileDB server)",
    PORT_NETBIOS_SMB:       "SMB     (NetBIOS session -> the Z: share)",
    PORT_SMB_NAME:          "SMB     (name service)",
    PORT_NETBIOS_TRANSPORT: "NetBIOS layer-2 transport",
    PORT_HTTP:              "HTTP    (captive portal / FileDB)",
}


def tcp_probe(host, port, timeout=DEFAULT_PROBE_TIMEOUT):
    """One bare TCP connection attempt. Returns (verdict, banner_bytes).

    Verdicts: "open" (service answered), "refused" (host up, nothing bound),
    "unreachable" (no route/host), "timeout" (SYN dropped — firewall or dead).
    """
    try:
        s = socket.create_connection((host, port), timeout)
    except (socket.timeout, TimeoutError):
        return "timeout", b""
    except OSError as e:
        if e.errno == ERRNO_REFUSED:
            return "refused", b""
        if e.errno in (ERRNO_NET_UNREACHABLE, ERRNO_HOST_UNREACHABLE):
            return "unreachable", b""
        return f"errno{e.errno}", b""
    s.settimeout(min(timeout, 2.0))
    try:
        banner = s.recv(200)
    except OSError:
        banner = b""
    s.close()
    return "open", banner


def local_socket_of_gateway(gateway):
    """Our own IP on the car's network — free, no privileges, sends nothing."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect((gateway, 1))
        return s.getsockname()[0]
    except OSError:
        return None


def parse_dhcp_block(text):
    """Parse one `[dhcp4]` block body into a dict (skips other sections)."""
    info, in_block = {}, False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            in_block = line == "[dhcp4]"
            continue
        if in_block and "=" in line:
            k, v = line.split("=", 1)
            info[k] = v
    return info


def dhcp_info():
    """[dhcp4] block of NetworkManager's device state (world-readable on Fedora)."""
    import glob
    info = {}
    for path in sorted(glob.glob("/run/NetworkManager/devices/*")):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                block = parse_dhcp_block(fh.read())
                if block:
                    info[path.rsplit("/", 1)[-1]] = block
        except OSError:
            continue
    return info


def cmd_netcheck(args):
    """READ-ONLY: discover the car's WiFi topology and which IHU services are
    reachable. Nothing is sent to the unit beyond a bare TCP SYN."""
    print("netcheck: READ-ONLY (no commands, no uploads, nothing written to the car)\n")

    gateway = _resolve_gateway(args)

    our_ip = local_socket_of_gateway(gateway)
    print(f"our own address on that network: {our_ip or 'unknown'}")

    # Control: a subnet address we expect nobody listens on. This is what tells
    # "firewalled" from "host up, port closed" apart in the scan below.
    base = our_ip or gateway
    subnet = base.rsplit(".", 1)[0]
    control = f"{subnet}.2" if base != f"{subnet}.2" else f"{subnet}.3"
    ports = SERVICE_PORTS if args.ports is None else {p: "" for p in args.ports}
    print(f"\ncontrol {control}: " + ", ".join(
        f":{p} {tcp_probe(control, p, args.timeout)[0]}"
        for p in (PORT_TELNET, PORT_NETBIOS_SMB, PORT_HTTP)))

    verdicts = _probe_services(gateway, ports, args.timeout)
    if args.full_scan:
        _full_scan(gateway, args.full_scan, args.timeout)
    _print_verdict(verdicts)
    return 0


def _resolve_gateway(args):
    """Gateway/IHU IP from --gateway or the NetworkManager DHCP state."""
    gateway = args.gateway
    if not gateway:
        info = dhcp_info()
        for name, block in info.items():
            print(f"dhcp [{name}]:")
            for key in sorted(block):
                print(f"  {key} = {block[key]}")
            gw = block.get("dhcp4.routers") or block.get("dhcp4.dhcp_server_identifier")
            if gw and not gateway:
                gateway = gw.split()[0]
    if not gateway:
        raise SystemExit("no gateway/IHU IP known: pass --gateway <ip> "
                         "or read /run/NetworkManager/devices/*")
    print(f"gateway/IHU candidate: {gateway}")
    return gateway


def _probe_services(gateway, ports, timeout):
    """Probe each service port on the target; print verdicts; return them."""
    print(f"\ntarget {gateway}:")
    verdicts = {}
    for port, label in sorted(ports.items()):
        verdict, banner = tcp_probe(gateway, port, timeout)
        verdicts[port] = verdict
        print(f"  :{port:<5} {verdict:<12} {label}"
              + (f"  banner={banner[:80]!r}" if verdict == "open" else ""))
    return verdicts


def _full_scan(gateway, maxport, timeout):
    """Read-only SYN sweep of ports 1..maxport on the target."""
    import concurrent.futures as cf
    print(f"\nfull port scan on {gateway} (1..{maxport}):")
    found = {}
    with cf.ThreadPoolExecutor(SCAN_WORKERS) as ex:
        results = ex.map(lambda p: (p, tcp_probe(gateway, p, timeout)),
                         range(1, maxport + 1))
        for port, (verdict, banner) in results:
            if verdict != "timeout":
                found.setdefault(verdict, []).append((port, banner[:80]))
    for verdict, hits in found.items():
        print(f"  {verdict} x{len(hits)}: {[(p, b) for p, b in hits[:12]]}")
    if not found:
        print(f"  no port produced any reply or ICMP error -> target TCP is silent to us "
              f"(SYNs dropped: filtered by the car, or a host that never sends unreachables)")


def _print_verdict(verdicts):
    timeout_count = sum(v == "timeout" for v in verdicts.values())
    if timeout_count == len(verdicts):
        print("\nverdict: no TCP service reachable from here. 2026-12-13 Q1 pass 3 showed "
              "this survives the inversion (our own AP, unit joined it) -> the filtering is "
              "on the unit: either the service is unbound on this build, or engineering mode "
              "has to enable it. Re-probing from another network will not add information.")
    elif all(v == "refused" for v in verdicts.values()):
        print("\nverdict: host up and answering, but no deploy service bound "
              "-> the IHU is likely a different address on this network")


# ---------------------------------------------------------------- backends

class ShareBackend:
    """IHU filesystem mounted locally (CIFS/smbfs or sls13n-style drive)."""

    name = "share"

    def __init__(self, mount_root):
        self.root = os.path.abspath(mount_root)
        if not os.path.isdir(self.root):
            raise SystemExit(f"share: {self.root} is not a directory")

    def remote_to_local(self, ihu_path_str):
        rel = ihu_path_str.strip("\\").replace("\\", os.sep)
        return os.path.join(self.root, rel)

    def put(self, local_path, ihu_path_str):
        dest = self.remote_to_local(ihu_path_str)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(local_path, "rb") as src, open(dest, "wb") as dst:
            dst.write(src.read())

    def get(self, ihu_path_str, local_path):
        src = self.remote_to_local(ihu_path_str)
        with open(src, "rb") as f:
            data = f.read()
        with open(local_path, "wb") as f:
            f.write(data)

    def exists(self, ihu_path_str):
        return os.path.isfile(self.remote_to_local(ihu_path_str))

    def verify_md5(self, local_path, ihu_path_str):
        return md5_file(self.remote_to_local(ihu_path_str)) == md5_file(local_path)


def ce_split(ihu_path_str):
    """Split a CE-style path into (dir_parts, name)."""
    parts = [p for p in ihu_path_str.replace("/", "\\").split("\\") if p]
    return parts[:-1], (parts[-1] if parts else "")


class FtpBackend:
    """CE FileDB FTP server. Paths on the device are CE-style \\HDD3\\Qt\\..."""

    name = "ftp"

    def __init__(self, host, user="Anonymous", password="",
             port=PORT_FTP, timeout=DEFAULT_FTP_TIMEOUT):
        self.ftp = ftplib.FTP()
        self.ftp.connect(host, port, timeout)
        try:
            self.ftp.login(user, password)
        except ftplib.error_perm:
            # CE FileDB servers vary; try the canonical anonymous forms
            self.ftp.login("anonymous", "anonymous@")
        self.ftp.voidcmd("TYPE I")

    def close(self):
        try:
            self.ftp.quit()
        except Exception:
            pass

    def _goto_root(self):
        try:
            self.ftp.cwd("/")
        except ftplib.error_perm:
            for _ in range(8):
                try:
                    self.ftp.cwd("..")
                except ftplib.error_perm:
                    break

    def _chdir(self, dirs):
        """From the FTP root, cwd into each directory component (list)."""
        self._goto_root()
        for p in dirs:
            self.ftp.cwd(p)

    def _cwd(self, ihu_path_str):
        self._chdir(ce_split(ihu_path_str)[0])

    def _mkdirs(self, dirs):
        """Create (and enter) each directory component from the FTP root."""
        self._goto_root()
        for p in dirs:
            try:
                self.ftp.cwd(p)
            except ftplib.error_perm:
                self.ftp.mkd(p)
                self.ftp.cwd(p)

    def put(self, local_path, ihu_path_str):
        dirs, name = ce_split(ihu_path_str)
        self._mkdirs(dirs)
        with open(local_path, "rb") as f:
            self.ftp.storbinary(f"STOR {name}", f)

    def get(self, ihu_path_str, local_path):
        dirs, name = ce_split(ihu_path_str)
        self._chdir(dirs)
        with open(local_path, "wb") as f:
            self.ftp.retrbinary(f"RETR {name}", f.write)

    def exists(self, ihu_path_str):
        dirs, name = ce_split(ihu_path_str)
        try:
            self._chdir(dirs)
            self.ftp.size(name)
            return True
        except ftplib.error_perm:
            return False

    def verify_md5(self, local_path, ihu_path_str):
        dirs, name = ce_split(ihu_path_str)
        try:
            self._chdir(dirs)
            h = hashlib.md5()
            self.ftp.retrbinary(f"RETR {name}", lambda b: h.update(b))
            return h.hexdigest() == md5_file(local_path)
        except ftplib.error_perm:
            return False


def make_backend(args):
    method = getattr(args, "method", None) or (
        "share" if getattr(args, "share", None) else
        "ftp" if getattr(args, "ftp_host", None) else "telnet")
    if method == "share":
        return ShareBackend(args.share)
    if method == "ftp":
        return FtpBackend(args.ftp_host, getattr(args, "ftp_user", "Anonymous"),
                          getattr(args, "ftp_pass", ""), getattr(args, "ftp_port", PORT_FTP))
    return None


# ---------------------------------------------------------------- commands

def cmd_new(args):
    name = args.name
    stem = re.sub(r"[^A-Za-z0-9_]", "", name) or "SensusApp"
    project = os.path.abspath(args.dir or f"{stem}_app")
    if os.path.exists(os.path.join(project, "app")):
        raise SystemExit(f"project already exists: {project}")
    pkg_id = args.package_id if args.package_id is not None else DEFAULT_PACKAGE_ID
    if not (0 < pkg_id <= THIRDPARTY_ID_MAX):
        raise SystemExit(f"package id 0x{pkg_id:08X} out of third-party range "
                         f"(1..0x{THIRDPARTY_ID_MAX:X})")

    os.makedirs(os.path.join(project, "app", "qml"))
    os.makedirs(os.path.join(project, "app", "languages"))
    os.makedirs(os.path.join(project, "project"))
    os.makedirs(os.path.join(project, "src"))
    os.makedirs(os.path.join(project, "data"))

    manifest = MANIFEST_TEMPLATE.format(
        package_id=pkg_id, exe_name=f"{stem}.exe", exe_stem=stem,
        display_name=args.display_name or stem)
    open(os.path.join(project, "app", "ManifestFile.ini"), "w").write(manifest)
    open(os.path.join(project, "app", "qml", "main.qml"), "w").write(
        MAIN_QML_TEMPLATE.format(display_name=args.display_name or stem))
    open(os.path.join(project, "project", f"{stem}.pro"), "w").write(
        PRO_TEMPLATE.format(exe_stem=stem))
    open(os.path.join(project, "src", "main.cpp"), "w").write(MAIN_CPP_TEMPLATE)
    open(os.path.join(project, "data", "LocalSettings.ini"), "w").write(
        LOCAL_SETTINGS_TEMPLATE)

    # icon/tile: copy from an existing example app if available
    examples = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vendor",
                     "sensus-sdk", "examples", "helloworld_app", "app"),
        os.path.expanduser("~/repos/prive/aoihu/vendor/sensus-sdk/examples/helloworld_app/app"),
    ]
    for ex in examples:
        for png in ("icon.png", "tile.png"):
            src = os.path.join(ex, png)
            dst = os.path.join(project, "app", png)
            if os.path.isfile(src) and not os.path.exists(dst):
                with open(src, "rb") as a, open(dst, "wb") as b:
                    b.write(a.read())

    readme = f"""# {stem}

Sensus SDK app project.

    app/            package payload (deployed to \\HDD3\\Qt\\0x{pkg_id:08X}\\app)
      ManifestFile.ini   shell discovery metadata (FormatVersion 4)
      qml/main.qml       UI (768x1024 SpaApplicationArea canvas)
    src/main.cpp    C++ entry point (Qt 5.1.1 CE7-ARM, VS2008 build)
    project/        qmake project (needs $SENSUS_SDK -> sensus-sdk/sdk/spa)
    data/           writable state (deployed to ...\\0x{pkg_id:08X}\\data)

Build:  set SENSUS_SDK, then qmake + nmake under VS2008 (x86).
Pack:   python3 sensus_sdk.py pack {stem}_app
Deploy: python3 sensus_sdk.py deploy {stem}_app --ip <IHU_IP>
"""
    open(os.path.join(project, "README.md"), "w").write(readme)
    print(f"created {project}")
    print(f"  PackageID 0x{pkg_id:08X}  exe {stem}.exe")
    print("next: fill src/main.cpp + qml, build the EXE into app/, then pack.")


def cmd_pack(args):
    project = find_project(args.project)
    if not project:
        raise SystemExit(f"no project found at {args.project} "
                         "(expected app/ManifestFile.ini)")
    fields = read_manifest(project)
    pkg_id = int(fields.get("PackageID", f"{DEFAULT_PACKAGE_ID:#x}"), 0)
    exe_name = fields.get("ViewProcessName", "app.exe")
    stem = os.path.splitext(exe_name)[0]

    out = os.path.abspath(args.output or os.path.join(project, "build"))
    pkg_dir = os.path.join(out, f"0x{pkg_id:08X}")

    # assemble app/ + data/ trees
    if os.path.isdir(pkg_dir):
        import shutil
        shutil.rmtree(pkg_dir)
    for sub in ("app", "data"):
        src = os.path.join(project, sub)
        if os.path.isdir(src):
            import shutil
            shutil.copytree(src, os.path.join(pkg_dir, sub))
    # SpaComponents: copied framework module, shipped next to the exe
    spa = args.spa_components or os.path.join(project, "app", "SpaComponents")
    if os.path.isdir(spa):
        import shutil
        shutil.copytree(spa, os.path.join(pkg_dir, "app", "SpaComponents"))

    if not os.path.isfile(os.path.join(pkg_dir, "app", exe_name)):
        print(f"warning: app/{exe_name} not found — build it first "
              f"(or copy a prebuilt EXE in)")

    manifest = {
        "format": "sensus-package-v1",
        "name": fields.get("ApplicationName", stem),
        "package_id": f"0x{pkg_id:08X}",
        "package_dir": f"0x{pkg_id:08X}",
        "exe": exe_name,
        "target": ihu_path(DEFAULT_IHU_ROOT, f"0x{pkg_id:08X}"),
        "files": {},
    }
    for rel in walk_files(pkg_dir):
        full = os.path.join(pkg_dir, rel)
        manifest["files"][rel] = {
            "md5": md5_file(full),
            "size": os.path.getsize(full),
        }
    with open(os.path.join(out, "package.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"packed {len(manifest['files'])} files -> {pkg_dir}")
    print(f"  target: {manifest['target']}")
    print(f"  manifest: {os.path.join(out, 'package.json')}")


def cmd_probe(args):
    tc = TelnetClient(args.ip, args.port, args.timeout)
    print(f"connecting {args.ip}:{args.port} ...")
    banner = tc.connect()
    print(f"banner: {banner.strip()[:200] or '(none)'}")
    out = tc.command("shell.exe -c gi proc", deadline_ms=args.cmd_timeout * MS_PER_SECOND)
    procs = parse_processes(out)
    if procs:
        print(f"shell.exe OK — {len(procs)} processes:")
        for p in sorted(procs, key=lambda x: x["slot"]):
            print(f"  P{p['slot']:<3} {p['name']}")
    else:
        print("shell.exe produced no parsable process list; raw output:")
        print(out[:2000])
    tc.close()


def cmd_ps(args):
    tc = TelnetClient(args.ip, args.port, args.timeout)
    tc.connect()
    out = tc.command("shell.exe -c gi proc", deadline_ms=args.cmd_timeout * MS_PER_SECOND)
    tc.close()
    for p in sorted(parse_processes(out), key=lambda x: x["slot"]):
        print(f"P{p['slot']:<3} {p['name']}")


def _deploy_files(backend, pkg_dir, manifest, target_root, args):
    base = os.path.join(pkg_dir, manifest.get("package_dir") or manifest.get("package_id", ""))
    deployed = 0
    for rel, meta in manifest["files"].items():
        local = os.path.join(base, rel)
        remote = ihu_path(target_root, rel)
        backend.put(local, remote)
        deployed += 1
        print(f"  [{deployed}/{len(manifest['files'])}] {remote}")
    return deployed


def cmd_deploy(args):
    manifest, pkg_dir = _deploy_package(args)
    target_root = args.target_root or ihu_path(
        DEFAULT_IHU_ROOT, manifest["package_id"])
    backend = make_backend(args)
    print(f"deploy {manifest['name']} ({manifest['package_id']}) -> {target_root}")

    tc = None
    if args.ip:
        tc = TelnetClient(args.ip, args.port, args.timeout)
        banner = tc.connect()
        print(f"telnet: connected ({banner.strip()[:80] or 'no banner'})")

    # 1. stop the app if running
    if tc and manifest["exe"]:
        _deploy_stop_app(tc, manifest, args)

    # 2. transfer
    if backend is None:
        print("no transfer backend (--share MOUNT or --ftp-host HOST); "
              "telnet-only mode: nothing transferred")
    elif not _deploy_transfer(backend, pkg_dir, manifest, target_root, args):
        if tc:
            tc.close()
        return 1

    # 3. launch (best effort — QtArbiter restart behavior is unit-dependent)
    if tc and args.launch:
        _deploy_launch(tc, manifest, target_root, args)
    elif tc:
        print("hint: pass --launch to start the app after deploy")

    if tc:
        tc.close()
    print("deploy complete")
    return 0


def _deploy_package(args):
    """Locate the package: built build/ dir (package.json) or a project.
    Returns (manifest, pkg_dir)."""
    project = find_project(args.target)
    if not project:
        raise SystemExit(f"no project found at {args.target} "
                         "(expected app/ManifestFile.ini)")
    build_dir = os.path.join(project, "build")
    if build_dir and os.path.isfile(os.path.join(build_dir, "package.json")):
        manifest = json.load(open(os.path.join(build_dir, "package.json")))
        pkg_dir = build_dir
    else:
        # pack on the fly
        import tempfile
        manifest = {}
        tmp = tempfile.mkdtemp(prefix="sensus_pack_")
        ns = argparse.Namespace(project=project, output=tmp, spa_components=None)
        cmd_pack(ns)
        manifest = json.load(open(os.path.join(tmp, "package.json")))
        pkg_dir = tmp
    return manifest, pkg_dir


def _deploy_stop_app(tc, manifest, args):
    """Stop the app on the IHU if it is running."""
    procs = parse_processes(tc.command(
        "shell.exe -c gi proc", deadline_ms=args.cmd_timeout * MS_PER_SECOND))
    matches = [p for p in procs if p["name"].lower() == manifest["exe"].lower()]
    for p in matches:
        print(f"stopping P{p['slot']} ({p['name']})")
        tc.command(f"shell.exe -c kp {p['slot']}",
                   deadline_ms=args.cmd_timeout * MS_PER_SECOND)
        time.sleep(args.kill_wait / MS_PER_SECOND)
    if not matches:
        print(f"{manifest['exe']} not running — fresh install")


def _deploy_transfer(backend, pkg_dir, manifest, target_root, args):
    """Transfer the package and verify MD5; False on mismatch."""
    print(f"transferring via {backend.name} ...")
    _deploy_files(backend, pkg_dir, manifest, target_root, args)
    base = os.path.join(pkg_dir, manifest.get("package_dir") or manifest.get("package_id", ""))
    bad = 0
    for rel, meta in manifest["files"].items():
        remote = ihu_path(target_root, rel)
        if backend.verify_md5(os.path.join(base, rel), remote):
            pass
        else:
            bad += 1
            print(f"  MD5 MISMATCH: {remote}")
    print(f"verify: {len(manifest['files']) - bad}/{len(manifest['files'])} OK")
    if bad:
        print("ABORT: checksum mismatches — fix transfer before launching")
    return not bad


def _deploy_launch(tc, manifest, target_root, args):
    """Launch the app on the IHU (best effort)."""
    exe = ihu_path(target_root, "app", manifest["exe"])
    print(f"launching {exe}")
    out = tc.command(f'shell.exe -c start "{exe}"',
                     deadline_ms=args.cmd_timeout * MS_PER_SECOND)
    print(out.strip()[:400] or "(no output)")


def cmd_logs(args):
    name = args.app or "HelloWorld"
    remote = ihu_path(r"\Temp", f"{name}.log")
    tmp_local = os.path.join(os.path.expanduser("~"), f"{name}.log")
    backend = make_backend(args)
    if backend is not None and backend.exists(remote):
        backend.get(remote, tmp_local)
        print(open(tmp_local, errors="replace").read())
        return 0
    if args.ip:
        tc = TelnetClient(args.ip, args.port, args.timeout)
        tc.connect()
        out = tc.command(f"shell.exe -c type {remote}",
                         deadline_ms=args.cmd_timeout * MS_PER_SECOND)
        tc.close()
        if out.strip():
            print(out)
            return 0
    print(f"no log found at {remote} (tried {backend.name if backend else 'no backend'}"
          f"{', telnet type' if args.ip else ''})")
    return 1


def cmd_usb(args):
    # package: build dir or project
    project = find_project(args.target)
    if not project:
        raise SystemExit(f"no project found at {args.target} "
                         "(expected app/ManifestFile.ini)")
    build_dir = os.path.join(project, "build")
    if build_dir and os.path.isfile(os.path.join(build_dir, "package.json")):
        manifest = json.load(open(os.path.join(build_dir, "package.json")))
        pkg_dir = build_dir
    else:
        ns = argparse.Namespace(project=project or args.target,
                                output=(project or args.target) + "/build",
                                spa_components=None)
        cmd_pack(ns)
        manifest = json.load(open(os.path.join(project, "build", "package.json")))
        pkg_dir = os.path.join(project, "build")

    stick = os.path.abspath(args.stick)
    if not os.path.isdir(stick):
        raise SystemExit(f"stick dir not found: {stick}")
    dest = os.path.join(stick, "SENSUS_APP", manifest["package_id"][2:])
    if os.path.exists(dest):
        import shutil
        shutil.rmtree(dest)
    os.makedirs(dest)
    # pkg_dir may be the build dir (containing 0xXXXXXXXX/) or the package dir itself
    src_root = pkg_dir
    id_dirs = [d for d in os.listdir(pkg_dir)
               if re.fullmatch(r"0x[0-9A-Fa-f]{8}", d)]
    if id_dirs:
        src_root = os.path.join(pkg_dir, id_dirs[0])
    for sub in ("app", "data"):
        if os.path.isdir(os.path.join(src_root, sub)):
            import shutil
            shutil.copytree(os.path.join(src_root, sub), os.path.join(dest, sub))
    with open(os.path.join(stick, "SENSUS_APP", "package.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    note = os.path.join(stick, "SENSUS_APP", "README.txt")
    open(note, "w").write(
        f"Sensus sideload package: {manifest['name']} ({manifest['package_id']})\n"
        f"Target: {manifest['target']}\n"
        "Install: copy SENSUS_APP/ contents onto the IHU filesystem via\n"
        "WiFi deploy (sensus_sdk.py deploy) or, once the installer-app path\n"
        "lands, by inserting this stick. See docs/apps/sensus-app-sdk.md §Install.\n")
    print(f"stick layout written: {os.path.join(stick, 'SENSUS_APP')}")


def cmd_info(args):
    project = find_project(args.target)
    build_dir = os.path.join(project, "build") if project else None
    if not (build_dir and os.path.isfile(os.path.join(build_dir, "package.json"))):
        raise SystemExit("no build/package.json — run `pack` first")
    manifest = json.load(open(os.path.join(build_dir, "package.json")))
    print(f"{manifest['name']}  {manifest['package_id']}  -> {manifest['target']}")
    for rel, meta in sorted(manifest["files"].items()):
        print(f"  {meta['md5']}  {meta['size']:>9}  {rel}")


# ---------------------------------------------------------------- argparse

def _add_net_args(p):
    p.add_argument("--ip", help="IHU IP address")
    p.add_argument("--port", type=int, default=DEFAULT_TELNET_PORT)
    p.add_argument("--timeout", type=float, default=DEFAULT_TELNET_TIMEOUT)
    p.add_argument("--cmd-timeout", type=int, default=DEFAULT_CMD_TIMEOUT,
                   help="telnet command timeout, seconds")


def _add_backend_args(p):
    p.add_argument("--method", choices=["share", "ftp", "telnet"])
    p.add_argument("--share", help="local mount of the IHU filesystem root")
    p.add_argument("--ftp-host")
    p.add_argument("--ftp-user", default="Anonymous")
    p.add_argument("--ftp-pass", default="")
    p.add_argument("--ftp-port", type=int, default=PORT_FTP)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sensus_sdk.py", description=__doc__.splitlines()[1])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("new", help="scaffold an app project")
    p.add_argument("name")
    p.add_argument("--dir")
    p.add_argument("--display-name")
    p.add_argument("--package-id", type=lambda s: int(s, 0))
    p.set_defaults(fn=cmd_new)

    p = sub.add_parser("pack", help="assemble project -> package tree")
    p.add_argument("project")
    p.add_argument("-o", "--output")
    p.add_argument("--spa-components", help="path to SpaComponents tree")
    p.set_defaults(fn=cmd_pack)

    p = sub.add_parser("probe", help="probe IHU telnet + shell")
    _add_net_args(p)
    p.set_defaults(fn=cmd_probe)

    p = sub.add_parser("netcheck", help="READ-ONLY car WiFi discovery "
                        "(gateway, subnet, which IHU services are reachable)")
    p.add_argument("--gateway", help="gateway/IHU IP (default: read NetworkManager dhcp state)")
    p.add_argument("--timeout", type=float, default=DEFAULT_PROBE_TIMEOUT)
    p.add_argument("--ports", type=int, nargs="*", default=None,
                   help="override the default service-port set (23/21/139/389/1139/80)")
    p.add_argument("--full-scan", type=int, default=0, metavar="MAXPORT",
                   help="scan ports 1..MAXPORT on the target (read-only SYN sweep)")
    p.set_defaults(fn=cmd_netcheck)

    p = sub.add_parser("ps", help="list IHU processes")
    _add_net_args(p)
    p.set_defaults(fn=cmd_ps)

    p = sub.add_parser("deploy", help="deploy a package to the IHU")
    p.add_argument("target", help="project dir or build dir")
    _add_net_args(p)
    _add_backend_args(p)
    p.add_argument("--target-root", help=f"IHU deploy root (default {DEFAULT_IHU_ROOT}\\0xXXXXXXXX)")
    p.add_argument("--kill-wait", type=int, default=DEFAULT_KILL_WAIT_MS,
                   help="ms after kill")
    p.add_argument("--launch", action="store_true",
                   help="shell.exe -c start the app after transfer")
    p.set_defaults(fn=cmd_deploy)

    p = sub.add_parser("logs", help="pull \\Temp\\<App>.log")
    p.add_argument("--app", help="app/process base name (default HelloWorld)")
    _add_net_args(p)
    _add_backend_args(p)
    p.set_defaults(fn=cmd_logs)

    p = sub.add_parser("usb", help="write package to a USB stick")
    p.add_argument("target", help="project dir")
    p.add_argument("stick", help="stick mount point")
    p.set_defaults(fn=cmd_usb)

    p = sub.add_parser("info", help="show package manifest")
    p.add_argument("target")
    p.set_defaults(fn=cmd_info)

    args = ap.parse_args(argv)
    rc = args.fn(args)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()