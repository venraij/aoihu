# Adopt the OpenIHU SDK conventions for our apps

Our app tooling grew its own conventions before any community standard existed:
FileExport took PackageID slot `0x00000080` with PartNumber `00000000AA`, its
`ManifestFile.ini` is hand-edited ASCII, and delivery is our own
`SENSUS_APP/` stick folder. Two community projects have since published app
conventions. The OpenIHU SDK (MIT) builds on sensus-sdk and defines PackageIDs
in the `0x4F49xxxx` range and PartNumbers `49xxxxxxAA`, registered with the OpenIHU
project so apps don't collide; a generated UTF-16LE manifest in the factory
layout with every mandatory key and a four-icon set; and APP-type VBF packaging
for a VBF flasher. vbf-usb-pack (MIT) packs an app into an unsigned DATA-type
VBF with a CDDB install descriptor that the unit's own software download
installs from a USB stick, with no flasher. Its author tested this on real
units. Decision: follow the OpenIHU SDK conventions for IDs and manifests,
deliver by USB stick through vbf-usb-pack's container, and keep sensus-sdk for
the view executable.

## What we adopt

- IDs: FileExport becomes PackageID `0x4F490080` / PartNumber `49000080AA` —
  the `0x80` suffix traces back to the old slot. Provisional until registered
  with the OpenIHU project.
- Manifest: generated from an `app.conf` by the OpenIHU manifest writer, never
  hand-edited.
- USB stick delivery: a DATA/CDDB VBF built by vbf-usb-pack. Every build bumps
  the header `sw_version`, because the unit silently skips a package whose
  version equals the installed one.
- Flasher delivery: an OpenIHU APP VBF, for modders who have a VBF flasher.
- Tooling: OpenIHU's `ihu-manifest.py` and `ihu-vbf.py` and vbf-usb-pack's
  `vbf_pack.py` carried verbatim with their MIT licenses and credit;
  `tools/sensus_sdk.py` calls them instead of keeping its own manifest
  template.

## What we keep and retire

- Kept: sensus-sdk for the Qt view executable. The OpenIHU SDK recommends it
  for this today; its own clang `qmlhost` lacks the widget-state handshake and
  has not run on a unit.
- Retired: the `SENSUS_APP/` stick folder. It relied on an installer behaviour
  nobody has shown, while the DATA/CDDB VBF uses the unit's own software
  download. The v1 stick package stays in history, marked superseded.

## Considered options

- Keep our own conventions: rejected — a private ID slot can collide with
  community apps, and a second manifest dialect splits the tooling.
- Reimplement the community tools inside `sensus_sdk.py`: rejected — two
  implementations of one format drift; carrying the MIT originals keeps one
  source of truth and lets upstream fixes flow in.
- APP VBF only: rejected — it needs a VBF flasher, which the USB route does
  not.
- Keep `SENSUS_APP/` as a third, experimental route: rejected — it adds
  tooling for the weakest-evidenced route.

## Open items

- Manifest line endings: the OpenIHU writer emits CR CR LF (as factory
  packages do), while vbf-usb-pack documents CRLF. We follow OpenIHU. The
  installer only checks each file's CRC-32; whether the app framework accepts
  both forms is untested. Settle on the car.
- Unit acceptance: the unsigned DATA container and the borrowed CDDB part
  number `32218469` are proven on the author's units and open for ours. The
  install bumps that part's version and adds one IHU-local, reversible record
  to the unit's part-number store.

## Consequences

Renumbering touches the FileExport package tree, the stick package and its
`CHECKSUM`, the deploy script and the bench HDD rebuild; it lands after the
in-flight bench work on the old slot finishes. Registering the PackageID
with the OpenIHU project is an owner action. Apps built with our tooling use the same
manifest and package formats as community apps.
