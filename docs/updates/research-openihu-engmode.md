# Research: public OpenIHU / engineering-mode / `192.168.10.127` enablement material

Written 2026-12-15 from sources saved under `artifacts/research_sources/openihu/`
(the research children were interrupted but their fetches landed). Status labels
as in the companion doc; PROVEN = local fetch/quote, CLAIM = quoted third-party.

## What exists publicly (and what doesn't)

- **openihu.com** (saved `openihu-com-home.html`): a project page whose stated
  deliverables are: "The IHU security codes (they're generic)", "SBL, so we could
  load software and make changes", "Complete VBF reload files for the IHU and OS",
  "Documentation, including how to activate engineering mode". Their `/story`
  page 404s today. No code, no download links on the front page. They were the
  most credible public source for the VBF/SBL format work — that part matches
  our own reverse-engineered tools (`docs/updates/vbf-*.md`) — but the
  "engineering mode" *documentation itself is not published*. CLAIM-level for
  the enablement path; PROVEN that it is not on the site today.
- **GitHub org `openihu`:** API search returns "Validation Failed / cannot be
  searched" — no public org exists (or is hidden). PROVEN negative 2026-12-15.
- **grep.app search for `192.168.10.127`:** blocked by a Vercel checkpoint
  (bot wall), `grepapp_192.168.10.127.json` is a challenge page, not results.
  PROVEN negative attempt; re-try later with a different engine if ever needed.
- GitHub issue search (saved `ghapi_issues_ip.json`) — noisy generic hits,
  nothing Volvo-IHU relevant. Negative.
- **sls13n/sensus-sdk (+ its forks, e.g. frowhy/sensus-sdk, tree saved
  `ghapi_frowhy_tree.json` 172 files):** the same SDK we vendor; forks add
  only app-parity docs and example apps — nothing about enablement. Notably
  `examples/*/app/languages/EngineeringEnglish.qm` exists — engineering mode
  has a *language resource* ("EngineeringEnglish"), consistent with it being an
  app-UI state the platform supports. PROVEN file present; CLAIM relevance.

## d5t5.com — the only public engineering-mode HOW-TO found

Saved `d5t5-engineering-mode.html`: article "IHU Engineering Mode — Change
Region Settings P3". The actionable procedure is in **screenshots** (the text
body is sparse: language/region via central console menu, related navigation
article link). It demonstrates that, in the field, owners *do* reach an
engineering menu on exactly this platform (MY2013-2014 SPA Volvo Sensus) and
use it to change region/NAV settings. The menu entry itself (which soft-key,
which screen) is not extractable from the HTML text. CLAIM (existence), PROVEN
(the page and its intent).

## `192.168.10.127` — telnet :23 + SMB share recipe (unchanged conclusion)

The vendored `Invoke-CeAppDeploy.ps1` + sensus-sdk docs remain the only
*reproducible* public recipe for the file channels (`net use …/USER:admin`,
telnet :23, mapped `Z:\HDD3/Qt/<app-id>/app/*.exe`). Public sources never show
how `192.168.10.127` gets *served*; every public write-up presupposes it.

## Net for the lab plan

1. No public shortcut to enablement exists (2026-12-15): our in-place
   Bonjour/SMB + DNS-relay MITM chain (variant E) is as good as anything
   published, and better instrumented.
2. Engineering mode is a real, owner-reachable UI state (d5t5) with a language
   resource (EngineeringEnglish.qm) — supports the hypothesis that it is an
   app-layer menu (SBL/VBF-deployable app), not a hidden network service.
3. If we later get app-deploy capability (telnet/SMB), the public examples
   show the exact payload shape to drop on the unit: `app/` + ManifestFile.ini
   + qml — our `vbf_make.py`/`sensus_dl.py` already speak the formats.
