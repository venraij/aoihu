# Apps — custom Qt apps on the IHU

This folder covers running code of your own on the unit: the Sensus app
SDK path for building, packaging and deploying custom Qt apps to the IHU.

## How to use it

| Doc | Kind | What | Tool that uses/verifies it |
|---|---|---|---|
| `sensus-app-sdk.md` | living | Sensus app SDK — build/package/deploy custom Qt apps (USB stick, or telnet + SMB/FTP over the IHU WiFi) | `tools/sensus_sdk.py`, `tools/vbf_inspect.py` (packaged-app payload checks) |

Use it as the *how* reference once `docs/updates/` has established the
*what*: it is the companion to `docs/updates/sensus-update-tool-analysis.md`
(the install mechanics the SDK rides on) and to `docs/updates/ihu-usb-contract.md`
(the stick contract app delivery must also satisfy).

Status: **living** (v0.1) — treat procedures as working drafts, re-verify
against the **proven / inferred / open** labels in the doc before use on
hardware.

## Adding a note here

Cite sources, mark findings **proven / inferred / open**, use repo-root-relative
links (`docs/...`, `tools/...`), then list the file in this README **and** in
the `docs/README.md` index — `tools/tests/test_doc_links.py` fails otherwise.
