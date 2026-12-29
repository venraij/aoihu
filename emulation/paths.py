"""Where things are, for every script in emulation/."""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_SLOT = "0x00000080"  # FileExport's package ID; names its folder on the IHU and in our build output
APP_SOURCE = os.path.join(REPO, "apps/FileExport_app")
APP_PACKAGE = os.path.join(APP_SOURCE, "build", APP_SLOT)
