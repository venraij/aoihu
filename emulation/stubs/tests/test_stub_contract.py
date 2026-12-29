import unittest
from pathlib import Path

REQUIRED_EXPORTS = {
    "??0QIVIBuiltInSystemUI@@QAA@XZ",
    "?getWidgetAttribute@QIVIBuiltInSystemUI@@QBA?AUSystemUI_LayoutInfo@@XZ",
    "?reportDidSetWidgetStateCompleted@QIVIBuiltInSystemUI@@QBAXW4DrawingResult@1@@Z",
    "?reportWillSetWidgetStateCompleted@QIVIBuiltInSystemUI@@QBAXW4PausingResult@1@@Z",
    "?requestGetStartUpInformation@QIVIBuiltInSystemUI@@QBA?AUSystemUI_StartUpInfo@@XZ",
    "?requestSwitchImageOperationOnTile@QIVIBuiltInSystemUI@@QAAX_N@Z",
    "?requestFullScreenView@QIVIBuiltInSystemUI@@QBAXXZ",
    "?requestPageGroupView@QIVIBuiltInSystemUI@@QAAX_N@Z",
    "?reportPageGroupViewDeactivation@QIVIBuiltInSystemUI@@QBAXXZ",
}


class StubContractTest(unittest.TestCase):
    def test_required_exports_are_declared(self):
        def_path = Path(__file__).parents[1] / "ivi" / "IVIExtensionStub.def"
        if not def_path.exists():
            self.fail("IVIExtensionStub.def is missing")
        exported = {
            line.strip()
            for line in def_path.read_text().splitlines()
            if line.strip() and not line.strip().startswith(("LIBRARY", "EXPORTS"))
        }
        missing = REQUIRED_EXPORTS - exported
        self.assertFalse(missing, "missing exports: " + ", ".join(sorted(missing)))


if __name__ == "__main__":
    unittest.main()
