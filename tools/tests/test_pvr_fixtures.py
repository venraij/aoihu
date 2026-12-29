"""The committed fixture headers must be exactly what gen_f16_fixtures.py
produces today — regenerating must be a no-op. If this fails, the headers are
stale: run gen_f16_fixtures.py and commit the result."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "emulation/stubs/tests"


class TestPvrFixtures(unittest.TestCase):
    def test_committed_headers_are_current(self):
        spec = importlib.util.spec_from_file_location("gen_f16_fixtures", TESTS / "gen_f16_fixtures.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as td:
            os.chdir(td)
            try:
                mod.main()
            finally:
                os.chdir(cwd)
            for name in ("pvr_f16_fixtures.h", "pvr_f16_golden.h"):
                fresh = (Path(td) / name).read_bytes()
                have = (TESTS / name).read_bytes()
                self.assertEqual(have, fresh, "%s is stale; regenerate and commit" % name)


if __name__ == "__main__":
    unittest.main()
