#!/usr/bin/env python3
"""sensus_gui.py — cross-platform GUI (tkinter) for the Sensus Update tool.

Download Volvo Sensus map updates (SPA platform) onto a USB stick from
Linux, Windows or macOS. Pure stdlib + tkinter; the download/verify engine
is the tested CLI backend (sensus_dl.py / sensus_update.py) in this folder.

Run:  python3 sensus_gui.py        (Python 3.9+; see README.md for per-OS
                                    tkinter install notes)

Flow (mirrors the stock Windows tool):
  1. Pick a region/package (catalog; live version + size + geofence shown).
  2. Pick the target: an auto-detected USB stick or any folder.
  3. Download — parallel (capped), resumable, verified per chunk CRC + MD5.
  4. Verify, then eject and put the stick in the car.

Safety rails: geofence-blocked packages cannot be downloaded from the GUI
(no override); size validation blocks sticks that are too small and warns
below Volvo's recommendations; an explicit confirm precedes every write to
removable media.

State (resume) lives in the per-OS state dir:
  Linux   ~/.local/state/sensus-update/transfers.json
  macOS   ~/Library/Application Support/sensus-update/transfers.json
  Windows %LOCALAPPDATA%\\sensus-update\\transfers.json

Visual design lives in PALETTE / FONT_* / _apply_style / _build_card at the
bottom of the constants block — the widget code only references those.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox, filedialog

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sensus_dl  # noqa: E402
import sensus_update as su  # noqa: E402

APP_NAME = "sensus-update"
MAX_PARALLEL = 3
# Volvo's recommended stick sizes (GB) — warn (not block) below these.
RECOMMENDED_GB_EUROPE = 128
RECOMMENDED_GB_DEFAULT = 32
RECOMMENDED_GB = {"europe": RECOMMENDED_GB_EUROPE,
                 "default": RECOMMENDED_GB_DEFAULT}
# Filesystems the Volvo IHU can read off a stick.
IHU_COMPATIBLE_FS = {"vfat", "ms-dos fat32", "fat32", "exfat", "ntfs"}

# Platform probe / command timeouts (seconds).
LSBLK_TIMEOUT = 15            # Linux lsblk enumeration
DISKUTIL_INFO_TIMEOUT = 10    # macOS diskutil info
STICK_CMD_TIMEOUT = 30        # udisksctl/eject/diskutil/powershell stick ops

# Progress reporting: percentages run 0..PCT_SCALE; the overall bar holds
# at PCT_UNTIL_DONE until every file verifies.
PCT_SCALE = 100
PCT_UNTIL_DONE = 99
GB_SHIFT = 30                 # 2**30 bytes per GB (1024**3)
BYTE_UNIT = 1024              # bytes per step in human()'s B/KB/MB/GB/TB

# GUI timing (milliseconds).
POLL_INTERVAL_MS = 100        # queue poll cadence
INITIAL_SCAN_DELAY_MS = 300   # startup delay before the first scan

# Misc domain values.
BOOTSTRAP_HTTP_TIMEOUT = 300  # official bootstrap .exe download (seconds)
WINDOW_MIN_WIDTH = 880        # minimum window size
WINDOW_MIN_HEIGHT = 620

# --------------------------------------------------------------------------
# visual design
# --------------------------------------------------------------------------

PALETTE = {
    "window":    "#eef0f4",   # app background
    "card":      "#ffffff",   # card surface
    "border":    "#d8dce3",   # card hairline
    "text":      "#22272e",
    "muted":     "#6a7280",
    "accent":    "#1f6feb",   # primary action / active states
    "accent_fg": "#ffffff",
    "accent_dn": "#1a5fd0",   # pressed accent
    "sel":       "#dbe7ff",   # tree selection
    "ok":        "#1a7f37",
    "ok_bg":     "#e2f3e6",
    "warn":      "#9a6700",
    "warn_bg":   "#fbf0d9",
    "danger":    "#cf222e",
    "danger_bg": "#fbe4e4",
    "chip":      "#e4e7ec",   # neutral badge background
    "log_bg":    "#21252c",   # dark log/output panels
    "log_fg":    "#c9d1d9",
}

# Concrete font families preferred for UI text. X11's TkDefaultFont can be
# the monospace 'fixed' family, and specs anchored to that named font lose
# their size/weight on some Tk builds — so pin explicit families when the
# system offers one (apply_ui_fonts, called from App.__init__).
UI_FONT_CANDIDATES = ("DejaVu Sans", "Liberation Sans", "Cantarell",
                      "Noto Sans", "Helvetica", "Segoe UI", "Arial")
MONO_FONT_CANDIDATES = ("DejaVu Sans Mono", "Liberation Mono", "Consolas",
                        "Menlo", "Courier New")

# UI type scale (points) — one constant per role so the FONT_* tuples and
# apply_ui_fonts() stay in sync.
FONT_SIZE_TITLE = 16
FONT_SIZE_SUBTITLE = 10
FONT_SIZE_HEADING = 11
FONT_SIZE_UI = 10
FONT_SIZE_SMALL = 9
FONT_SIZE_CAPTION = 9
FONT_SIZE_CHIP = 10
FONT_SIZE_MONO = 9

FONT_TITLE = ("TkDefaultFont", FONT_SIZE_TITLE, "bold")
FONT_SUBTITLE = ("TkDefaultFont", FONT_SIZE_SUBTITLE)
FONT_HEADING = ("TkDefaultFont", FONT_SIZE_HEADING, "bold")
FONT_UI = ("TkDefaultFont", FONT_SIZE_UI)
FONT_SMALL = ("TkDefaultFont", FONT_SIZE_SMALL)
FONT_CAPTION = ("TkDefaultFont", FONT_SIZE_CAPTION, "bold")   # field captions (PACKAGE, …)
FONT_CHIP = ("TkDefaultFont", FONT_SIZE_CHIP, "bold")
FONT_MONO = ("TkFixedFont", FONT_SIZE_MONO)


def _first_available_family(candidates):
    families = {f.lower(): f for f in tkfont.families()}
    for cand in candidates:
        found = families.get(cand.lower())
        if found:
            return found
    return None


def apply_ui_fonts():
    """Pin FONT_* to concrete proportional/mono families when available."""
    global FONT_TITLE, FONT_SUBTITLE, FONT_HEADING, FONT_UI, FONT_SMALL
    global FONT_CAPTION, FONT_CHIP, FONT_MONO
    fam = _first_available_family(UI_FONT_CANDIDATES)
    if fam:
        FONT_TITLE = (fam, FONT_SIZE_TITLE, "bold")
        FONT_SUBTITLE = (fam, FONT_SIZE_SUBTITLE)
        FONT_HEADING = (fam, FONT_SIZE_HEADING, "bold")
        FONT_UI = (fam, FONT_SIZE_UI)
        FONT_SMALL = (fam, FONT_SIZE_SMALL)
        FONT_CAPTION = (fam, FONT_SIZE_CAPTION, "bold")
        FONT_CHIP = (fam, FONT_SIZE_CHIP, "bold")
    mono = _first_available_family(MONO_FONT_CANDIDATES)
    if mono:
        FONT_MONO = (mono, FONT_SIZE_MONO)

# Geofence badge per status: (text, fg, bg). Keyed True / False / None.
GEOFENCE_BADGES = {
    True: ("ALLOWED", PALETTE["ok"], PALETTE["ok_bg"]),
    False: ("BLOCKED", PALETTE["danger"], PALETTE["danger_bg"]),
    None: ("UNKNOWN", PALETTE["muted"], PALETTE["chip"]),
}

# Treeview status column: foreground per lowercased status value.
STATUS_COLORS = {
    "waiting": PALETTE["muted"],
    "downloading": PALETTE["accent"],
    "ok": PALETTE["ok"],
    "fail": PALETTE["danger"],
    "failed": PALETTE["danger"],
    "missing": PALETTE["warn"],
}

# Package-info card rows: (payload key, caption).
INFO_ROWS = (
    ("package", "PACKAGE"),
    ("product", "PRODUCT"),
    ("version", "VERSION"),
    ("payload", "PAYLOAD"),
)


# --------------------------------------------------------------------------
# platform layer
# --------------------------------------------------------------------------

def state_dir():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_STATE_HOME") or os.path.join(
            os.path.expanduser("~"), ".local", "state")
    d = os.path.join(base, APP_NAME)
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = tempfile.gettempdir()
    return d


STATE_PATH = os.path.join(state_dir(), "transfers.json")


def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    try:
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f, indent=1)
        os.replace(tmp, STATE_PATH)
    except OSError:
        pass


def list_removable():
    """Best-effort removable-USB detection per OS.
    Returns [{mount, dev, fstype, label, size}] — may be empty; the GUI
    always offers a manual folder picker as fallback."""
    sticks = []
    try:
        if sys.platform.startswith("linux"):
            out = subprocess.run(
                ["lsblk", "-Jb", "-o", "NAME,MOUNTPOINT,FSTYPE,LABEL,SIZE,RM,TRAN"],
                capture_output=True, text=True, timeout=LSBLK_TIMEOUT).stdout
            data = json.loads(out)

            def walk(dev):
                for d in dev.get("children") or []:
                    walk(d)
                mp = dev.get("mountpoint")
                if mp and (dev.get("rm") or (dev.get("tran") or "").lower() == "usb"):
                    sticks.append({
                        "mount": mp, "dev": "/dev/" + dev.get("name", ""),
                        "fstype": dev.get("fstype") or "?",
                        "label": dev.get("label") or "", "size": int(dev.get("size") or 0)})
            for d in data.get("blockdevices") or []:
                walk(d)
        elif sys.platform == "darwin":
            import plistlib
            for name in os.listdir("/Volumes"):
                mp = "/Volumes/" + name
                if name in ("Macintosh HD",):
                    continue
                try:
                    info = plistlib.loads(subprocess.run(
                        ["diskutil", "info", "-plist", mp],
                        capture_output=True, timeout=DISKUTIL_INFO_TIMEOUT).stdout)
                    if info.get("Internal", True):
                        continue
                    sticks.append({
                        "mount": mp, "dev": str(info.get("WholeDisk", "")),
                        "fstype": info.get("FilesystemType") or "?",
                        "label": info.get("VolumeName") or name,
                        "size": int(info.get("TotalSize") or 0)})
                except Exception:
                    sticks.append({"mount": mp, "dev": "", "fstype": "?",
                                   "label": name, "size": 0})
        elif sys.platform == "win32":
            ps = ("Get-CimInstance -ClassName Win32_LogicalDisk "
                  "| Where-Object DriveType -eq 2 "
                  "| Select-Object DeviceID,VolumeName,FileSystem,Size "
                  "| ConvertTo-Json")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                                 capture_output=True, text=True, timeout=STICK_CMD_TIMEOUT).stdout
            data = json.loads(out) if out.strip() else []
            if isinstance(data, dict):
                data = [data]
            for d in data:
                sticks.append({
                    "mount": d.get("DeviceID", ""), "dev": d.get("DeviceID", ""),
                    "fstype": d.get("FileSystem") or "?",
                    "label": d.get("VolumeName") or "",
                    "size": int(d.get("Size") or 0)})
    except Exception:
        pass
    return sticks


def eject_stick(stick):
    """Best-effort eject; returns (ok, message)."""
    mp, dev = stick.get("mount"), stick.get("dev")
    try:
        if sys.platform.startswith("linux"):
            if dev:
                subprocess.run(["udisksctl", "unmount", "-b", dev],
                               capture_output=True, timeout=STICK_CMD_TIMEOUT)
                r = subprocess.run(["udisksctl", "power-off", "-b", dev],
                                   capture_output=True, text=True,
                                   timeout=STICK_CMD_TIMEOUT)
                if r.returncode == 0:
                    return True, "stick powered off — safe to remove"
            r = subprocess.run(["eject", mp], capture_output=True, text=True,
                           timeout=STICK_CMD_TIMEOUT)
            return (r.returncode == 0, (r.stdout + r.stderr).strip() or "eject issued")
        if sys.platform == "darwin":
            r = subprocess.run(["diskutil", "eject", mp],
                               capture_output=True, text=True,
                               timeout=STICK_CMD_TIMEOUT)
            return (r.returncode == 0, (r.stdout + r.stderr).strip())
        return False, ("Windows: use 'Safely Remove Hardware' in the taskbar, "
                       "then unplug the stick.")
    except Exception as e:
        return False, str(e)


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < BYTE_UNIT or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= BYTE_UNIT


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sensus Update — map updates to USB (Linux / Windows / macOS)")
        self.geometry("1000x740")
        self.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.q = queue.Queue()
        self.pkg = None            # resolved manifest dict for current selection
        self.pkg_label = ""
        self.geo_allowed = None
        self.sticks = []
        self.state = load_state()
        self.downloading = False
        self._last_pct = {}

        apply_ui_fonts()
        self._apply_style()
        self._build_header()

        self.nbook = ttk.Notebook(self)
        self.tab_update = ttk.Frame(self.nbook)
        self.tab_advanced = ttk.Frame(self.nbook)
        self.nbook.add(self.tab_update, text=" Map update ")
        self.nbook.add(self.tab_advanced, text=" Advanced ")

        self._build_update_tab()
        self._build_advanced_tab()

        # status bar: pack before the notebook so its expand cannot eat it
        self.status = tk.StringVar(value="ready")
        bar = tk.Frame(self, bg=PALETTE["border"])
        bar.pack(fill="x", side="bottom")
        tk.Label(bar, textvariable=self.status, anchor="w", bg=PALETTE["card"],
                 fg=PALETTE["muted"], font=FONT_SMALL,
                 padx=10, pady=4).pack(fill="x")
        self.nbook.pack(fill="both", expand=True)

        self.after(POLL_INTERVAL_MS, self._poll)
        self.after(INITIAL_SCAN_DELAY_MS, self._initial_scan)

    # ---------------- style ----------------

    def _apply_style(self):
        p = PALETTE
        self.configure(bg=p["window"])
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=FONT_UI, background=p["window"],
                        foreground=p["text"])
        style.configure("TFrame", background=p["window"])
        style.configure("TLabel", background=p["window"], foreground=p["text"])

        style.configure("TNotebook", background=p["window"], borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20, 8), font=FONT_HEADING,
                        background="#dfe3ea", foreground=p["muted"],
                        borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", p["card"])],
                  foreground=[("selected", p["accent"])])

        style.configure("TButton", padding=(12, 6), background=p["card"],
                        foreground=p["text"], borderwidth=1)
        style.map("TButton",
                  background=[("pressed", p["sel"]), ("active", "#f0f3f8")])

        style.configure("Accent.TButton", background=p["accent"],
                        foreground=p["accent_fg"], borderwidth=0)
        style.map("Accent.TButton",
                  background=[("pressed", p["accent_dn"]),
                              ("active", "#3579ec"),
                              ("disabled", "#a9c3f2")],
                  foreground=[("disabled", "#eef2f9")])

        style.configure("TCombobox", fieldbackground=p["card"],
                        background=p["card"], foreground=p["text"],
                        arrowcolor=p["text"], padding=6)
        style.map("TCombobox",
                  fieldbackground=[("readonly", p["card"])],
                  bordercolor=[("focus", p["accent"])])

        style.configure("Treeview", background=p["card"], fieldbackground=p["card"],
                        foreground=p["text"], rowheight=26, borderwidth=0,
                        font=FONT_UI)
        style.configure("Treeview.Heading", background="#e8ebf0",
                        foreground=p["muted"], font=FONT_CAPTION,
                        padding=(6, 5), relief="flat")
        style.map("Treeview",
                  background=[("selected", p["sel"])],
                  foreground=[("selected", p["text"])])
        for status, color in STATUS_COLORS.items():
            style.configure(f"Status.{status}.Treeview", foreground=color)

        style.configure("Horizontal.TProgressbar", background=p["accent"],
                        troughcolor="#dfe3ea", borderwidth=0,
                        lightcolor=p["accent"], darkcolor=p["accent"])

    # ---------------- chrome ----------------

    def _build_header(self):
        head = tk.Frame(self, bg=PALETTE["window"], padx=16)
        head.pack(fill="x", side="top", pady=(12, 8))
        tk.Label(head, text="Sensus Update", bg=PALETTE["window"],
                 fg=PALETTE["text"], font=FONT_TITLE).pack(side="left")
        tk.Label(head, text="Volvo map updates → USB stick   ·   Linux / Windows / macOS",
                 bg=PALETTE["window"], fg=PALETTE["muted"],
                 font=FONT_SUBTITLE).pack(side="left", padx=(14, 0), pady=(6, 0))

    def _build_card(self, parent, step, title, row, expand=False):
        """Card with a 1px hairline border, optional numbered step chip.
        Returns the inner content frame (grid rows inside it)."""
        border = tk.Frame(parent, bg=PALETTE["border"])
        border.grid(row=row, column=0, sticky="nsew" if expand else "ew",
                    padx=14, pady=(0, 10))
        card = tk.Frame(border, bg=PALETTE["card"], padx=18, pady=14)
        card.pack(fill="both", expand=True, padx=1, pady=1)
        if step:
            head = tk.Frame(card, bg=PALETTE["card"])
            head.pack(fill="x", pady=(0, 12))
            tk.Label(head, text=step, bg=PALETTE["accent"], fg="#ffffff",
                     font=FONT_CHIP, width=2).pack(side="left")
            tk.Label(head, text=title, bg=PALETTE["card"], fg=PALETTE["text"],
                     font=FONT_HEADING).pack(side="left", padx=(10, 0))
        return card

    # ---------------- update tab ----------------

    def _build_update_tab(self):
        f = self.tab_update
        f.columnconfigure(0, weight=1)
        f.rowconfigure(2, weight=1)
        self._build_package_card(f)
        self._build_target_card(f)
        self._build_download_card(f)

    def _build_package_card(self, f):
        card = self._build_card(f, "1", "Package", row=0)
        row = tk.Frame(card, bg=PALETTE["card"])
        row.pack(fill="x")
        row.columnconfigure(0, weight=1)
        self.pkg_var = tk.StringVar()
        cat = su.load_catalog()
        entries = []
        for region, info in cat.get("regions", {}).items():
            entries.append(f"{region} — {info.get('product', '?')}")
        for name in cat.get("shared", {}):
            entries.append(f"{name} (shared)")
        self.pkg_combo = ttk.Combobox(row, textvariable=self.pkg_var,
                                      values=entries, state="readonly")
        self.pkg_combo.grid(row=0, column=0, sticky="ew")
        self.pkg_combo.bind("<<ComboboxSelected>>", lambda e: self._on_pkg_selected())
        ttk.Button(row, text="Refresh", command=self._initial_scan).grid(
            row=0, column=1, padx=(8, 0))
        self._build_info_area(card)

    def _build_target_card(self, f):
        card = self._build_card(f, "2", "Target", row=1)
        row = tk.Frame(card, bg=PALETTE["card"])
        row.pack(fill="x")
        row.columnconfigure(0, weight=1)
        self.target_var = tk.StringVar()
        self.target_combo = ttk.Combobox(row, textvariable=self.target_var,
                                         state="readonly")
        self.target_combo.grid(row=0, column=0, sticky="ew")
        self.target_combo.bind("<<ComboboxSelected>>", lambda e: self._on_target_selected())
        ttk.Button(row, text="Browse…", command=self._browse_folder).grid(
            row=0, column=1, padx=(8, 0))
        ttk.Button(row, text="Rescan", command=self._rescan_sticks).grid(
            row=0, column=2, padx=(6, 0))
        self.cap_label = tk.Label(card, text="", anchor="w", bg=PALETTE["card"],
                                  fg=PALETTE["muted"], font=FONT_SMALL)
        self.cap_label.pack(fill="x", pady=(10, 0))

    def _build_download_card(self, f):
        card = self._build_card(f, "3", "Download & verify", row=2, expand=True)
        body = tk.Frame(card, bg=PALETTE["card"])
        body.pack(fill="both", expand=True)
        body.rowconfigure(2, weight=1)
        body.columnconfigure(0, weight=1)

        actions = tk.Frame(body, bg=PALETTE["card"])
        actions.grid(row=0, column=0, sticky="ew")
        self.btn_download = ttk.Button(actions, text="Download",
                                       style="Accent.TButton",
                                       command=self._start_download, state="disabled")
        self.btn_download.pack(side="left")
        self.btn_verify = ttk.Button(actions, text="Verify", command=self._start_verify)
        self.btn_verify.pack(side="left", padx=(8, 0))
        self.btn_eject = ttk.Button(actions, text="Eject stick", command=self._do_eject)
        self.btn_eject.pack(side="left", padx=(8, 0))

        progress_row = tk.Frame(body, bg=PALETTE["card"])
        progress_row.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        progress_row.columnconfigure(0, weight=1)
        self.overall = ttk.Progressbar(progress_row, maximum=PCT_SCALE)
        self.overall.grid(row=0, column=0, sticky="ew")
        self.pct_label = tk.Label(progress_row, text="0%", bg=PALETTE["card"],
                                  fg=PALETTE["muted"], font=FONT_HEADING)
        self.pct_label.grid(row=0, column=1, padx=(10, 0))

        self.tree = ttk.Treeview(body, columns=("file", "size", "status", "pct"),
                                 show="headings", height=8)
        for col, text, w, anchor in (("file", "File", 420, "w"),
                                     ("size", "Size", 90, "e"),
                                     ("status", "Status", 110, "center"),
                                     ("pct", "Progress", 100, "center")):
            self.tree.heading(col, text=text, anchor=anchor)
            self.tree.column(col, width=w, anchor=anchor,
                             stretch=(col == "file"))
        self.tree.grid(row=2, column=0, sticky="nsew", pady=(12, 0))

        log_border = tk.Frame(body, bg=PALETTE["border"])
        log_border.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.log = tk.Text(log_border, height=6, wrap="word", state="disabled",
                           bg=PALETTE["log_bg"], fg=PALETTE["log_fg"],
                           insertbackground=PALETTE["log_fg"], font=FONT_MONO,
                           relief="flat", borderwidth=0, highlightthickness=0)
        self.log.pack(fill="both", padx=1, pady=1)

    def _build_info_area(self, card):
        """Structured package info: caption/value rows + geofence badge."""
        grid = tk.Frame(card, bg=PALETTE["card"])
        grid.pack(fill="x", pady=(14, 0))
        grid.columnconfigure(1, weight=1)
        self.info_values = {}
        for r, (key, caption) in enumerate(INFO_ROWS):
            tk.Label(grid, text=caption, bg=PALETTE["card"], fg=PALETTE["muted"],
                     font=FONT_CAPTION, anchor="w").grid(
                row=r, column=0, sticky="w", pady=(0 if r == 0 else 4, 0))
            value = tk.Label(grid, text="…", bg=PALETTE["card"], fg=PALETTE["text"],
                             font=FONT_UI, anchor="w")
            value.grid(row=r, column=1, sticky="w", padx=(24, 0),
                       pady=(0 if r == 0 else 4, 0))
            self.info_values[key] = value

        geo_row = tk.Frame(card, bg=PALETTE["card"])
        geo_row.pack(fill="x", pady=(10, 0))
        tk.Label(geo_row, text="GEOFENCE", bg=PALETTE["card"], fg=PALETTE["muted"],
                 font=FONT_CAPTION).pack(side="left")
        self.geo_badge = tk.Label(geo_row, text="UNKNOWN", bg=PALETTE["chip"],
                                  fg=PALETTE["muted"], font=FONT_CAPTION,
                                  padx=8, pady=2)
        self.geo_badge.pack(side="left", padx=(24, 0))
        self.geo_detail = tk.Label(geo_row, text="", bg=PALETTE["card"],
                                   fg=PALETTE["muted"], font=FONT_SMALL,
                                   anchor="w")
        self.geo_detail.pack(side="left", padx=(10, 0))

    # ---------------- advanced tab ----------------

    def _build_advanced_tab(self):
        f = self.tab_advanced
        f.rowconfigure(1, weight=1)
        f.columnconfigure(0, weight=1)
        row = ttk.Frame(f)
        row.grid(row=0, column=0, sticky="ew", padx=14, pady=10)
        btns = (
            ("All regions (live)", self._adv_list),
            ("Geofence (all)", self._adv_geofence),
            ("Inspect package", self._adv_inspect),
            ("Verify folder…", self._adv_verify_folder),
            ("Fetch official bootstrap…", self._adv_bootstrap),
            ("Add region from bootstrap…", self._adv_add_region),
        )
        for text, cmd in btns:
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=(0, 6))
        border = tk.Frame(f, bg=PALETTE["border"])
        border.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.adv_out = tk.Text(border, wrap="word", state="disabled",
                               bg=PALETTE["log_bg"], fg=PALETTE["log_fg"],
                               insertbackground=PALETTE["log_fg"], font=FONT_MONO,
                               relief="flat", borderwidth=0, highlightthickness=0,
                               padx=10, pady=8)
        self.adv_out.pack(fill="both", expand=True, padx=1, pady=1)

    # ---------------- queue / helpers ----------------

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self._append_log(self.log, payload)
                elif kind == "adv":
                    self._append_log(self.adv_out, payload)
                elif kind == "info":
                    self._render_info(payload)
                    self._check_capacity()
                elif kind == "status":
                    self.status.set(payload)
                elif kind == "busy":
                    self.downloading = payload
                    if self.pkg is not None:
                        self.btn_download.config(
                            state="disabled" if (payload or self.geo_allowed is False)
                            else "normal")
                elif kind == "tree_init":
                    self.tree.delete(*self.tree.get_children())
                    for path, size in payload:
                        self.tree.insert("", "end", iid=path,
                                         values=(path, human(size), "waiting", ""),
                                         tags=("waiting",))
                elif kind == "tree_set":
                    path, col, val = payload
                    if self.tree.exists(path):
                        self.tree.set(path, col, val)
                        if col == "status":
                            self.tree.item(path, tags=(val.lower(),))
                elif kind == "overall":
                    self.overall["value"] = payload
                    self.pct_label.config(text=f"{payload}%")
                elif kind == "cap":
                    text, color = payload
                    self.cap_label.config(text=text, fg=color)
                elif kind == "geo":
                    self.geo_allowed = payload
                    if self.pkg is not None and not self.downloading:
                        self.btn_download.config(
                            state="disabled" if payload is False else "normal")
        except queue.Empty:
            pass
        self.after(POLL_INTERVAL_MS, self._poll)

    def _append_log(self, widget, msg):
        widget.config(state="normal")
        widget.insert("end", msg + "\n")
        widget.see("end")
        widget.config(state="disabled")

    def _render_info(self, info):
        """info: dict from _load_selected_pkg, or None while loading."""
        for key, _ in INFO_ROWS:
            self.info_values[key].config(text="…")
        self.geo_badge.config(text="UNKNOWN", fg=PALETTE["muted"],
                              bg=PALETTE["chip"])
        self.geo_detail.config(text="")
        if info is None:
            self.info_values["package"].config(text="loading manifest…")
            return
        for key, _ in INFO_ROWS:
            self.info_values[key].config(text=info.get(key, "—"))
        text, fg, bg = GEOFENCE_BADGES[info["geo"]]
        self.geo_badge.config(text=text, fg=fg, bg=bg)
        self.geo_detail.config(text=info["geo_detail"])

    def _spawn(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    def _run_async(self, fn, on_error=None):
        def wrapped():
            try:
                fn()
            except Exception as e:
                self.q.put(("log", f"ERROR: {e}"))
                self.q.put(("busy", False))
                if on_error:
                    on_error(e)
        self._spawn(wrapped)

    def _run_async_adv(self, fn):
        def wrapped():
            try:
                fn()
            except Exception as e:
                self.q.put(("adv", f"ERROR: {e}"))
        self._spawn(wrapped)

    # ---------------- startup ----------------

    def _initial_scan(self):
        self._rescan_sticks()
        self._scan_pkg_info()
        # surface resumable transfers
        incomplete = []
        for key, rec in self.state.items():
            bad = [p for p, fi in rec.get("files", {}).items() if fi.get("status") != "ok"]
            if bad:
                incomplete.append(f"{rec.get('product', key)} → {rec.get('dest')} "
                                  f"({len(bad)} file(s) incomplete)")
        if incomplete:
            self._append_log(self.log,
                             "Previous incomplete transfers found (re-run Download to the "
                             "same target to resume):\n  " + "\n  ".join(incomplete))

    def _scan_pkg_info(self):
        """Pre-select the first catalog region so the UI is alive at startup."""
        if not self.pkg_var.get():
            cat = su.load_catalog()
            first = next(iter(cat.get("regions", {})), None)
            if first:
                self.pkg_var.set(f"{first} — {cat['regions'][first].get('product', '?')}")
        spec = self._selected_spec()
        self._run_async(lambda: self._load_selected_pkg(spec))

    # ---------------- package selection ----------------

    def _selected_spec(self):
        sel = self.pkg_var.get()
        if not sel:
            return None
        return sel.split(" — ")[0].split(" (")[0].strip()

    def _on_pkg_selected(self):
        self.pkg = None
        self.geo_allowed = None
        self.btn_download.config(state="disabled")
        self._render_info(None)
        spec = self._selected_spec()
        self._run_async(lambda: self._load_selected_pkg(spec))

    def _load_selected_pkg(self, spec):
        if not spec:
            return
        pkg, label = su.resolve_package(spec)
        allowed, detail = su.geofence_status(pkg)
        total = sum(f["size"] for f in pkg["files"])
        info = {
            "package": f"{pkg['packageId']}  ({label})",
            "product": pkg.get("name") or "—",
            "version": str(pkg.get("versionName") or "—"),
            "payload": (f"{human(total)}  ·  {len(pkg['files'])} file(s)  ·  "
                        f"{su.layout_type(pkg['files'])}"),
            "geo": allowed,
            "geo_detail": detail,
        }
        self.pkg = pkg
        self.pkg_label = label
        self.q.put(("info", info))
        self.q.put(("geo", allowed))

    # ---------------- target selection ----------------

    def _rescan_sticks(self):
        self.sticks = list_removable()
        values = [f"{s['mount']}  ({s['fstype']}, {s['label'] or 'no label'}, "
                  f"{human(s['size'])})" for s in self.sticks]
        values.append("Choose folder…")
        self.target_combo["values"] = values
        if values:
            # prefer a stick, keep manual choice if already chosen
            cur = self.target_var.get()
            if not cur or cur not in values:
                self.target_var.set(values[0] if self.sticks else values[-1])
        self._on_target_selected()

    def _browse_folder(self):
        d = filedialog.askdirectory(title="Choose target folder")
        if d:
            values = list(self.target_combo["values"])
            if d not in values:
                values.insert(-1, d)
                self.target_combo["values"] = values
            self.target_var.set(d)
            self._on_target_selected()

    def _target_path(self):
        sel = self.target_var.get()
        if not sel or sel == "Choose folder…":
            return None
        for s in self.sticks:
            if sel.startswith(s["mount"]):
                return s
        return sel  # plain folder path

    def _selected_stick(self):
        t = self._target_path()
        return t if isinstance(t, dict) else None

    def _on_target_selected(self):
        self._check_capacity()

    def _check_capacity(self):
        t = self._target_path()
        if t is None:
            self.q.put(("cap", ("no target selected", PALETTE["muted"])))
            return
        path = t["mount"] if isinstance(t, dict) else t
        try:
            free = shutil.disk_usage(path).free
        except OSError:
            self.q.put(("cap", (f"cannot read free space for {path}",
                                PALETTE["danger"])))
            return
        if not self.pkg:
            self.q.put(("cap", (f"{path}: {human(free)} free", PALETTE["muted"])))
            return
        total = sum(f["size"] for f in self.pkg["files"])
        region = self._selected_spec() or "default"
        rec = RECOMMENDED_GB.get(region, RECOMMENDED_GB["default"])
        fstype = (t.get("fstype") or "?").lower() if isinstance(t, dict) else ""
        if total > free:
            self.q.put(("cap", (f"NOT ENOUGH SPACE: package {human(total)} > "
                                f"{human(free)} free on {path}",
                                PALETTE["danger"])))
        elif isinstance(t, dict) and fstype not in IHU_COMPATIBLE_FS:
            self.q.put(("cap", (f"{path}: filesystem '{t.get('fstype')}' is not "
                                f"FAT32/exFAT/NTFS — the IHU may not read it",
                                PALETTE["warn"])))
        elif total < rec * (1 << GB_SHIFT):
            self.q.put(("cap", (f"{path}: {human(free)} free — OK, but Volvo "
                                f"recommends a {rec} GB stick for this package",
                                PALETTE["warn"])))
        else:
            self.q.put(("cap", (f"{path}: {human(free)} free — plenty for "
                                f"{human(total)}", PALETTE["ok"])))

    # ---------------- download ----------------

    def _start_download(self):
        if self.pkg is None or self.downloading:
            return
        if self.geo_allowed is False:
            messagebox.showerror(
                "Geofence", "This package is geofence-blocked for your location.\n"
                "The GUI does not offer an override.")
            return
        t = self._target_path()
        if t is None:
            messagebox.showwarning("Target", "Choose a USB stick or folder first.")
            return
        dest = t["mount"] if isinstance(t, dict) else t
        total = sum(f["size"] for f in self.pkg["files"])
        try:
            free = shutil.disk_usage(dest).free
        except OSError as e:
            messagebox.showerror("Target", f"Cannot use {dest}: {e}")
            return
        if total > free:
            messagebox.showerror(
                "Not enough space",
                f"The package needs {human(total)} but {dest} has {human(free)} free.")
            return
        # explicit confirm before writing to removable media
        if isinstance(t, dict):
            if not messagebox.askyesno(
                    "Write to USB stick?",
                    f"Write {len(self.pkg['files'])} file(s), {human(total)}, to\n"
                    f"{t['mount']}  ({t.get('fstype')}, {t.get('label') or 'no label'})?\n\n"
                    "The stick should otherwise be empty."):
                return
        self.q.put(("tree_init", [(f["path"], f["size"]) for f in self.pkg["files"]]))
        self.q.put(("overall", 0))
        self._last_pct = {}
        self._run_async(lambda: self._download_worker(dest, total))

    def _download_worker(self, dest, total):
        self.q.put(("busy", True))
        self.q.put(("status", f"downloading {self.pkg.get('name')} → {dest}"))
        pkg = self.pkg
        nodes = sensus_dl.fetch_nodelist(pkg["partnerId"])
        node_order = sensus_dl.pick_nodes(nodes)
        self.q.put(("log", f"nodes: {', '.join(n['host'] for n in node_order)}"))

        key = f"{pkg['packageId']}|{os.path.realpath(dest)}"
        rec = self.state.setdefault(key, {
            "package_id": pkg["packageId"],
            "product": pkg.get("name"),
            "dest": dest,
            "files": {},
        })

        file_done = {}
        lock = threading.Lock()

        def progress(fname, chunk_i, n_chunks, done, ftotal):
            prev = self._last_pct.get(fname, -1)
            pct = (done * PCT_SCALE // ftotal) if ftotal else 0
            if pct != prev:
                self._last_pct[fname] = pct
                self.q.put(("tree_set", (fname, "pct", f"{pct}%")))
                self.q.put(("tree_set", (fname, "status", "downloading")))
            with lock:
                file_done[fname] = done
                total_done = sum(file_done.values())
            self.q.put(("overall", min(PCT_UNTIL_DONE,
                                 total_done * PCT_SCALE // max(1, total))))

        errors = []

        def one(f):
            try:
                sensus_dl.download_file(pkg, node_order, f, dest, progress=progress)
                rec["files"][f["path"]] = {"size": f["size"], "status": "ok"}
                save_state(self.state)
                self.q.put(("tree_set", (f["path"], "status", "OK")))
                self.q.put(("tree_set", (f["path"], "pct", "100%")))
            except Exception as e:
                rec["files"][f["path"]] = {"size": f["size"], "status": "failed"}
                save_state(self.state)
                self.q.put(("tree_set", (f["path"], "status", "FAILED")))
                errors.append(f"{f['path']}: {e}")

        with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as ex:
            list(ex.map(one, pkg["files"]))

        rec["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        save_state(self.state)
        self.q.put(("busy", False))
        if errors:
            self.q.put(("status", "download finished with errors"))
            self.q.put(("log", "ERRORS:\n  " + "\n  ".join(errors)))
        else:
            self.q.put(("overall", PCT_SCALE))
            self.q.put(("status", "done — stick verified"))
            self.q.put(("log", su.INSTRUCTION_STICK))

    # ---------------- verify ----------------

    def _start_verify(self):
        if self.pkg is None or self.downloading:
            return
        t = self._target_path()
        if t is None:
            messagebox.showwarning("Target", "Choose a USB stick or folder first.")
            return
        dest = t["mount"] if isinstance(t, dict) else t
        self.q.put(("tree_init", [(f["path"], f["size"]) for f in self.pkg["files"]]))
        self._run_async(lambda: self._verify_worker(dest))

    def _verify_worker(self, dest):
        self.q.put(("busy", True))
        self.q.put(("status", f"verifying in {dest}"))
        fails = 0
        for f in self.pkg["files"]:
            path = os.path.join(dest, f["path"])
            if not os.path.exists(path):
                self.q.put(("tree_set", (f["path"], "status", "MISSING")))
                fails += 1
                continue
            ok, reason = sensus_dl.verify_file(f, path)
            self.q.put(("tree_set", (f["path"], "status", "OK" if ok else "FAIL")))
            self.q.put(("tree_set", (f["path"], "pct", "" if ok else reason)))
            if not ok:
                fails += 1
        self.q.put(("busy", False))
        if fails:
            self.q.put(("status", f"{fails} file(s) failed"))
            messagebox.showerror("Verify", f"{fails} file(s) failed verification.")
        else:
            self.q.put(("status", "all files verified"))
            messagebox.showinfo("Verify", "All files verified — the stick is good to go.")

    # ---------------- eject ----------------

    def _do_eject(self):
        stick = self._selected_stick()
        if not stick:
            messagebox.showwarning("Eject", "No removable stick selected "
                                            "(choose one or a folder in Target).")
            return
        ok, msg = eject_stick(stick)
        self._append_log(self.log, ("eject: " if ok else "eject failed: ") + msg)
        self.status.set("ejected" if ok else "eject failed")

    # ---------------- advanced actions ----------------

    def _adv_list(self):
        def work():
            import io
            buf = io.StringIO()
            real = sys.stdout
            sys.stdout = buf
            try:
                su.cmd_list(CmdListArgs())
            finally:
                sys.stdout = real
            self.q.put(("adv", buf.getvalue()))
        self._run_async_adv(work)

    def _adv_geofence(self):
        def work():
            cat = su.load_catalog()
            lines = []
            for region, info in cat.get("regions", {}).items():
                pkg = sensus_dl.parse_manifest(
                    sensus_dl.fetch_manifest(info["packageId"]))
                allowed, detail = su.geofence_status(pkg)
                mark = {True: "ALLOWED", False: "BLOCKED", None: "UNKNOWN"}[allowed]
                lines.append(f"{region:10} {mark:8} {detail}")
            self.q.put(("adv", "\n".join(lines)))
        self._run_async_adv(work)

    def _adv_inspect(self):
        if self.pkg is None:
            self._adv_log("select a package on the Map update tab first")
            return
        pkg = self.pkg
        lines = [f"package : {pkg['packageId']}  ({self.pkg_label})",
                 f"name    : {pkg.get('name')}",
                 f"version : {pkg.get('versionName')} ({pkg.get('versionId')})",
                 f"partner : {pkg['partnerId']}",
                 f"layout  : {su.layout_type(pkg['files'])}", "files:"]
        for f in pkg["files"]:
            lines.append(f"  {f['path']:45} {human(f['size']):>10}  "
                         f"chunk={human(f['chunksize'])}")
        self._adv_log("\n".join(lines))

    def _adv_verify_folder(self):
        if self.pkg is None:
            self._adv_log("select a package first")
            return
        d = filedialog.askdirectory(title="Folder to verify")
        if not d:
            return

        def work():
            fails = 0
            lines = [f"verifying {self.pkg['packageId']} in {d}"]
            for f in self.pkg["files"]:
                path = os.path.join(d, f["path"])
                if not os.path.exists(path):
                    lines.append(f"  MISSING  {f['path']}")
                    fails += 1
                    continue
                ok, reason = sensus_dl.verify_file(f, path)
                lines.append(f"  {'OK      ' if ok else 'FAIL    '} {f['path']}"
                             + ("" if ok else f"  ({reason})"))
                fails += 0 if ok else 1
            lines.append("all files verified." if not fails
                         else f"{fails} file(s) failed.")
            self.q.put(("adv", "\n".join(lines)))
        self._run_async_adv(work)

    def _adv_bootstrap(self):
        cat = su.load_catalog()
        region = self._selected_spec()
        if region not in cat.get("regions", {}):
            region = next(iter(cat.get("regions", {})), None)
        if not region:
            self._adv_log("no regions in catalog")
            return
        d = filedialog.askdirectory(title="Save official bootstrap to…")
        if not d:
            return
        fname = (cat["regions"][region].get("bootstrap") or {}).get("windows")
        url = f"{cat['bootstrapHost']}/windows/spa/{region}"

        def work():
            dest = os.path.join(d, fname or f"Sensus_Update_SPA_{region}.exe")
            sensus_dl.http_get(url, dest=dest, timeout=BOOTSTRAP_HTTP_TIMEOUT)
            import hashlib
            h = hashlib.sha256(open(dest, "rb").read()).hexdigest()
            self.q.put(("adv", f"saved {dest}\nsha256={h}\n"
                               "(reference/provenance copy — the tool does not need it)"))
        self._run_async_adv(work)

    def _adv_add_region(self):
        win = tk.Toplevel(self)
        win.title("Add region from official bootstrap")
        win.geometry("560x220")
        url_var, result_var = self._adv_region_form(win)

        found = {}

        def scan():
            url = url_var.get().strip()
            slug = url.rstrip("/").split("/")[-1]
            if not url.startswith("http"):
                url = f"{su.load_catalog()['bootstrapHost']}/windows/spa/{slug}"
            result_var.set("downloading bootstrap…")

            def work():
                try:
                    with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as tf:
                        tmp = tf.name
                    sensus_dl.http_get(url, dest=tmp, timeout=BOOTSTRAP_HTTP_TIMEOUT)
                    ids = su.extract_package_ids(tmp)
                    os.unlink(tmp)
                    cat = su.load_catalog()
                    shared_ids = {v["packageId"] for v in cat.get("shared", {}).values()}
                    shared_ids |= {v["partnerId"] for v in cat.get("shared", {}).values()}
                    vehicle = None
                    for off, pid in ids:
                        if pid not in shared_ids:
                            vehicle = pid
                            break
                    if not vehicle:
                        result_var.set("no new package id found in bootstrap")
                        return
                    pkg = sensus_dl.parse_manifest(
                        sensus_dl.fetch_manifest(vehicle))
                    found.update({"slug": slug, "url": url, "vehicle": vehicle,
                                  "partner": pkg["partnerId"], "pkg": pkg})
                    result_var.set(
                        f"FOUND: {pkg.get('name')} v{pkg.get('versionName')} — "
                        f"{human(sum(f['size'] for f in pkg['files']))}, "
                        f"{len(pkg['files'])} file(s), layout: {su.layout_type(pkg['files'])}\n"
                        f"vehicle packageId: {vehicle}")
                except Exception as e:
                    result_var.set(f"error: {e}")
            self._spawn(work)

        def save():
            if not found:
                return
            cat = su.load_catalog()
            cat["regions"][found["slug"]] = {
                "partnerId": found["partner"],
                "packageId": found["vehicle"],
                "product": found["pkg"].get("name", found["slug"]),
                "coverage": "",
                "layout": su.layout_type(found["pkg"]["files"]),
                "bootstrap": {"windows": f"Sensus_Update_SPA_{found['slug'].capitalize()}.exe",
                              "osx": None},
            }
            path = su.CATALOG_PATH
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(cat, f, indent=2)
                f.write("\n")
            os.replace(tmp, path)
            result_var.set(f"saved to {path} — region '{found['slug']}' added")
            self.pkg_combo["values"] = list(self.pkg_combo["values"]) + \
                [f"{found['slug']} — {found['pkg'].get('name', '?')}"]

        row = ttk.Frame(win)
        row.pack(pady=10)
        ttk.Button(row, text="Scan", command=scan).pack(side="left", padx=4)
        ttk.Button(row, text="Save to catalog", command=save).pack(side="left", padx=4)
        ttk.Button(row, text="Close", command=win.destroy).pack(side="left", padx=4)

    def _adv_region_form(self, win):
        """Input widgets for the add-region dialog; returns (url_var, result_var)."""
        ttk.Label(win, text="Region slug or full bootstrap URL:").pack(anchor="w",
                                                                     padx=12, pady=(12, 2))
        url_var = tk.StringVar()
        ent = ttk.Entry(win, textvariable=url_var, width=70)
        ent.pack(padx=12, fill="x")
        ttk.Label(win, text="Default: https://sensusupdate.volvocars.com/windows/spa/<slug>\n"
                            "The Windows bootstrap is scanned for embedded package ids;\n"
                            "the vehicle package manifest is then validated live.",
                  foreground=PALETTE["muted"], justify="left").pack(anchor="w", padx=12, pady=6)
        result_var = tk.StringVar(value="")
        ttk.Label(win, textvariable=result_var, wraplength=520,
                  foreground=PALETTE["ok"]).pack(anchor="w", padx=12)
        return url_var, result_var

    def _adv_log(self, msg):
        self._append_log(self.adv_out, msg)


class CmdListArgs:
    """Minimal namespace so cmd_list can run without argparse."""
    cmd = "list"


def main():
    def excepthook(exc, val, tb):
        traceback.print_exception(exc, val, tb)
        try:
            messagebox.showerror("Sensus Update", f"{val.__class__.__name__}: {val}")
        except Exception:
            pass
    sys.excepthook = excepthook
    try:
        app = App()
    except tk.TclError as e:
        sys.exit(f"cannot open a display: {e}\n"
                 "Run this on a desktop session (or with XWayland/xvfb).")
    app.mainloop()


if __name__ == "__main__":
    main()