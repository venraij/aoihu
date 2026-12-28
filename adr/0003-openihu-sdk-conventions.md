# Adopt the OpenIHU SDK conventions for our apps

Our app tooling grew its own conventions before any community standard existed:
FileExport took PackageID slot `0x00000080` with PartNumber `00000000AA`, its
`ManifestFile.ini` is hand-edited ASCII, and delivery is our own
`SENSUS_APP/` stick route. The OpenIHU community has since published the OpenIHU
SDK (MIT), which builds on sensus-sdk and defines app conventions: PackageIDs in
the `0x4F49xxxx` range and PartNumbers `49xxxxxxAA`, claimed on the OpenIHU
channels so apps don't collide; a generated UTF-16LE manifest in the factory
layout with every mandatory key and a four-icon set; and APP VBF packaging.
Decision: follow the OpenIHU SDK conventions for our apps, and keep the parts
of our stack that the OpenIHU SDK itself does not replace.

## What we adopt

- IDs: FileExport becomes PackageID `0x4F490080` / PartNumber `49000080AA` —
  the `0x80` suffix traces back to the old slot. Provisional until claimed on
  the OpenIHU Discord.
- Manifest: generated from an `app.conf` by the OpenIHU manifest writer, never
  hand-edited.
- Tooling: OpenIHU's `ihu-manifest.py` and `ihu-vbf.py` carried verbatim with
  their MIT license and credit; `tools/sensus_sdk.py` calls them instead of
  keeping its own manifest template.
- Delivery: an APP VBF build alongside the existing stick package.

## What we keep

- sensus-sdk for the Qt view executable. The OpenIHU SDK recommends it for
  this today; its own clang `qmlhost` lacks the widget-state handshake and has
  not run on a unit.
- The `SENSUS_APP/` stick route, relabelled as unproven. An APP
  VBF needs a VBF flasher we do not have, and neither route has been confirmed
  on a car.

## Considered options

- Keep our own conventions: rejected — a private ID slot can collide with
  community apps, and a second manifest dialect splits the tooling for
  nobody's benefit.
- Reimplement the OpenIHU tools inside `sensus_sdk.py`: rejected — two
  implementations of one format drift; carrying the MIT originals keeps one
  source of truth and lets upstream fixes flow in.
- Switch delivery to APP VBF only: rejected — it drops our only route that
  needs no flasher.

## Consequences

Renumbering touches the FileExport package tree, the stick package and its
`CHECKSUM`, the deploy script and the bench HDD rebuild; it lands after the
in-flight bench work on the old slot finishes. The PackageID claim on the
OpenIHU Discord is an owner action. Apps built with our tooling use the
same manifest and package formats as community apps.
