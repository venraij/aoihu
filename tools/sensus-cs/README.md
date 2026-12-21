# sensus-cs — C# GTK4 port of the Sensus map-update tool

A cross-platform reimplementation of `lab/tools/sensus_gui.py` (tkinter) as a **.NET /
GTK4** application. The download/verify/parse engine is ported to C# (`SensusUpdate.Core`)
with full unit-test coverage; the GUI (`SensusUpdate.Gui`) is built on [GirCore](https://gircore.github.io/)
bindings. The Python tool stays in the repo as the reference implementation and the
source of cross-check test vectors — it is **not** deleted.

## Toolchain

Already present on this machine (Fedora 45): .NET SDK `10.0.115` + `11.0.100`, and `libgtk-4`.
**No package install was needed** to build or run the GUI. On a fresh Fedora box you would run:

```bash
sudo dnf -y install dotnet-sdk-10.0 gtk4-devel   # gtk4-devel only for other GirCore builds
```

## Build / test / run

Run from this directory (`lab/tools/sensus-cs`):

```bash
dotnet test SensusUpdate.sln          # the whole engine (Core) — unit tests
dotnet build src/SensusUpdate.Gui     # GTK GUI
dotnet run --project src/SensusUpdate.Gui
```

Headless self-test (opens a GTK window and closes after 1s, exit 0) — point it at the
running wayland compositor (Hyprland), e.g. for uid 1002:

```bash
XDG_RUNTIME_DIR=/run/user/1002 WAYLAND_DISPLAY=wayland-1 \
  SENSUS_GUI_SELFTEST=1 dotnet run --project src/SensusUpdate.Gui
```

## Environment variables

| var | meaning |
|-----|---------|
| `SENSUS_UPDATE_CATALOG` | Overrides the `packages.json` path (otherwise located by walking up from the binary). |
| `SENSUS_GUI_SELFTEST=1` | GTK self-test mode: window opens, auto-closes after 1s. |
| `SENSUS_REFRESH=1` | Headless auto-refresh: probe region slugs against the live Volvo bootstrap channel, add any new region to the catalog, then exit (no GTK). |
| `SENSUS_REFRESH_SLUGS=a,b` | Optional comma list of slugs to probe; defaults to the upstream regions.go table (candidates only if it is unreachable). |
| `SENSUS_REFRESH_DISCOVER_ONLY=1` | Enumerate upstream region slugs and list which are missing; fetches only the ~15 KB regions.go, no package downloads. |
| `XDG_STATE_HOME` | Overrides the resume-state base dir on Linux (see below). |

## Resume state (interoperable with the Python tool)

Same per-OS path + same JSON schema as `~/.local/state/sensus-update/transfers.json`:

| OS | path |
|----|------|
| Linux | `${XDG_STATE_HOME:-~/.local/state}/sensus-update/transfers.json` |
| macOS | `~/Library/Application Support/sensus-update/transfers.json` |
| Windows | `%LOCALAPPDATA%\sensus-update\transfers.json` (else `~\AppData\Local`) |

If the state dir cannot be created, the temp dir is used as a fallback. Record key is
`"<packageId>|<realpath(dest)>"`; record keys `package_id / product / dest / updated / files`
(snake_case, exactly what the Python tool reads).

## Architecture

- `src/SensusUpdate.Core/` — the ported engine (no GTK). Namespace `SensusUpdate`.
  `Humanizer, Manifest, Nodes, Verifier, Http, Downloader, StateStore, Catalog,
  PackageResolver, Geofence, Sticks, Ejector, CapacityAdvisor, BootstrapScanner, Layout`.
- `src/SensusUpdate.Gui/` — GTK4 via `GirCore.Gtk-4.0` (0.8.1). Currently a window shell
  (`Program.cs`, self-test) + `theme.css` (ported `PALETTE`).
- `tests/SensusUpdate.Core.Tests/` — xUnit, fixtures in `Fixtures/`.

## Auto-refreshing the catalog (discover available updates)

The delivery CDN is a locked bucket — it will **not** enumerate packages (`/manifests/`,
`/packages/` return S3 403; only exact keys are served), so there is no "list all updates"
endpoint. Region *slugs* therefore come from an external channel; the package ids and
manifests are always fetched live (never hand-entered). Volvo's own support pages are
WAF-blocked to headless fetches (`403`), so the slug list is sourced from the
authoritative **MIT upstream table** `bwesterb/volvo-sensus16-maps` (`regions.go`, ~72
regions worldwide — every market, `russia`, India, etc.), which keys on the *same* Volvo
channel this tool downloads from:

```bash
# list upstream regions and show which are missing from this catalog (fetches only the ~15 KB regions.go)
SENSUS_REFRESH=1 SENSUS_REFRESH_DISCOVER_ONLY=1 dotnet run --project src/SensusUpdate.Gui
# add every missing upstream region (probes all ~72 slugs — many large downloads)
SENSUS_REFRESH=1 dotnet run --project src/SensusUpdate.Gui
# just a specific slug(s) while developing
SENSUS_REFRESH=1 SENSUS_REFRESH_SLUGS=italy,spain dotnet run --project src/SensusUpdate.Gui
```

Mechanism: for each slug `GET {bootstrapHost}/windows/spa/{slug}` → scan the bootstrap EXE's
embedded UTF-16 ids (`BootstrapIdentity`, fixed 5-id layout) → if the vehicle package id is
new, fetch its live manifest (product, layout) and `Catalog.AddRegion`. Unknown slugs 404
and are reported, not added. Verified live: `italy` auto-added as `EU_UR151_IT-MA`
(`54d0cc169bafa209404b32d5`); sourced from upstream, `discover-only` found **72 regions
(68 not in our catalog)** and `russia`/`arabia`/`africa-and-middle-east` added live as
`EU_UR152_RU` / `AFME_UR197_AE-BH-KW-SA` / `AFME_901`.

## Output parity vs the original Volvo tool

The stock tool is a downloader for the same Reloaded "Super Node Delivery" channel:
manifest → node list → chunked Range GETs, verified with the per-chunk CRC32 chain +
whole-file MD5. `SensusUpdate.Core` writes the manifest's file list verbatim to the
target (no wrapper folder, no transformation), so parity reduces to "bytes equal the
CDN objects", which the built-in verify proves.

Verified 2026-12-16 (Italy, `EU_UR151_IT-MA_1560`, package `54d0cc169bafa209404b32d5`):
sensus-cs output on a USB stick passes the full stock verification against the live
manifest — all 3 files (`_of_02.zip`, `.zip`, `.DBINFO`) size + CRC chain + MD5 OK.
Earlier Benelux proof (2026-12-09, `docs/updates/sensus-update-tool-analysis.md` §5.3/§7):
the Python tool's downloads are sha256-identical to the Windows tool's Wine-run output.

To compare against a fresh original-tool download:

```bash
# verify a directory against a package's live manifest (stock "Check Download" logic)
python3 compare_output.py verify <dir> <packageId>
# compare two output trees (original tool folder vs sensus-cs folder)
python3 compare_output.py diff <dirA> <dirB>
```

## Parity checklist (tkinter feature → C# location)

| Feature | C# home | Status |
|---------|---------|--------|
| Binary size formatting | `Humanizer.BinarySize` | ✅ tested |
| Manifest parse (files, CRC chain, MD5, geofence policy/countries) | `Manifest` | ✅ tested |
| Nodelist parse + weighted failover | `Nodes` | ✅ tested |
| Per-chunk CRC32 + whole-file MD5 verify | `Verifier` (golden vs Python) | ✅ tested |
| HTTP endpoints (manifest/nodelist/geo) | `Http` | ✅ (used by Downloader/GUI) |
| Chunked resumable download + CDN failover | `Downloader` | ✅ tested (HttpListener) |
| transfers.json state (schema-compatible) | `StateStore` | ✅ tested |
| Catalog load + offline package resolution | `Catalog`, `PackageResolver` | ✅ tested |
| Geofence policy evaluation | `Geofence` | ✅ tested |
| USB stick detection (lsblk) + capacity verdict | `Sticks`, `CapacityAdvisor` | ✅ tested |
| Eject | `Ejector` | ✅ (compile; runtime = user) |
| Bootstrap id scan + layout type | `BootstrapScanner`, `Layout` | ✅ tested |
| Add-region catalog edit (JsonNode, preserves keys) | `Catalog.AddRegion` | ✅ tested |
| GTK window shell + self-test | `Program.cs` | ✅ opens/closes (RC 0) |
| Palette stylesheet (`theme.css`, from `PALETTE`) | `theme.css`, `Program.ApplyTheme` | ✅ wired via `CssProvider` (app priority); copied to output |
| Auto-refresh catalog (discover + add regions live) | `CatalogRefresher`, `BootstrapIdentity`, `RegionDiscovery` (`regions.go` upstream) | ✅ tested + live (italy + upstream 72) |
| Advanced tab: auto-refresh UI (Discover / Add-all buttons) | `AdvancedTab.cs`, `Program.cs` notebook | ✅ builds + self-test RC 0; wired to tested Core |
| Map-update page: package picker + resolve + geofence | `MapUpdatePage.cs`, `PackageResolver`, `Geofence` | ✅ builds + self-test RC 0; wired to tested Core |
| Target picker (sticks + folder Browse) + capacity advice | `MapUpdatePage.cs`, `Sticks`, `CapacityAdvisor` | ✅ builds; Browse via `Gtk.FileDialog` |
| Download / verify / eject actions + progress | `MapUpdatePage.cs`, `DownloadCoordinator`, `Verifier`, `Ejector` | ✅ builds + self-test RC 0 |
| Per-file status grid (live per-file ok/FAIL) | `MapUpdatePage.BuildFileGrid`, `DownloadCoordinator` `onFileDone` | ✅ builds; driven by the coordinator callback |
| Stick-confirm dialog before writing to USB | `MapUpdatePage.ConfirmStickWrite` (`Gtk.Dialog`) | ✅ builds |
| Stick-write gating faithful to `cmd_usb` (no formatter) | `StickPolicy` | ✅ tested (fs hard-block, non-empty warn, stock instructions) |
| Multi-file download orchestration (per-file state save) | `DownloadCoordinator` | ✅ tested |
| C# CLI | — | deliberately not ported (Python CLI remains) |

## Status / known work

**Done and verified here:** the entire engine (72 unit tests green), a GTK window with a
two-page notebook — a **Map update** page (package picker + resolve/geofence, target picker with
stick/folder selection and capacity advice, Download/Verify/Eject with a live per-file status grid
and a confirm dialog before writing to a USB stick) and a working **Advanced** tab (Discover /
Add-all auto-refresh) — plus the headless `SENSUS_REFRESH` path that exits non-zero only on real
failures. A design pass made the palette **follow the system** (light/dark adaptive `theme.css`),
styled the three steps as cards, gave primary/destructive actions their GTK CSS classes, removed the
empty dead space (grid/log hidden until there is content), and let the progress bar fill its row. Stick handling faithfully mirrors the stock tool's `cmd_usb`: an unreadable filesystem is a hard block (reformat it — the tool never formats the stick), a non-empty stick only warns, and the stock instructions are shown after the write.
Both pages construct against the live compositor (self-test RC 0); build is warning-free.

**Next increment:** click-level exercise of the Map-update page on a desktop (resolve → download →
verify → eject against a real stick/folder) and the macOS/Windows `Sticks.List` ports. The engine
and the GirCore 0.8 widget API are settled (see `MapUpdatePage.cs` / `AdvancedTab.cs`).
