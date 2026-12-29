"""The Rogue profile's seed precision table must stay the values the research
note on Rogue precision documents; pvr_caps.c is the single C source of the
table, and this test pins it. When the research note regrades a row, update
both together (adr/0005)."""
import re
import unittest
from pathlib import Path

C = Path(__file__).resolve().parents[2] / "emulation/stubs/glremote/pvr_caps.c"

# Grade: spec-minimum seed (GLSL ES 1.00), pending the Rogue regrade.
SEED = {
    "frag": [(2, 2, 8), (15, 15, 10), (127, 127, 23)],   # lowp, mediump, highp
    "vert": [(2, 2, 8), (15, 15, 10), (127, 127, 23)],
}


class TestPvrCaps(unittest.TestCase):
    def test_table_matches_seed(self):
        text = C.read_text()
        for side in ("frag", "vert"):
            m = re.search(r"static const int %s\[3\]\[3\] = \{([^;]*)\};" % side, text)
            self.assertTrue(m, "%s table not found in pvr_caps.c" % side)
            rows = re.findall(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\}", m.group(1))
            self.assertEqual(len(rows), 3, "%s must have lowp/mediump/highp rows" % side)
            self.assertEqual([tuple(int(v) for v in r) for r in rows], SEED[side])

    def test_lowp_diverges_from_mesa(self):
        # Mesa reports lowp float as fp16 {15,15},10; the chip's spec-minimum
        # lowp is 8-bit fixed {2,2},8. The profile exists to close that gap.
        self.assertNotEqual(SEED["frag"][0], SEED["frag"][1])


if __name__ == "__main__":
    unittest.main()
