"""The Rogue profile's seed precision table must stay the values the research
note on Rogue precision documents; pvr_caps.c is the single C source of the
table, and this test pins it. When the research note regrades a row, update
both together (adr/0005)."""
import re
import unittest
from pathlib import Path

C = Path(__file__).resolve().parents[2] / "emulation/stubs/glremote/pvr_caps.c"

# Grade: IMG-documented Rogue behaviour — lowp and mediump share the fp16
# representation {15,15,10}, highp is fp32 {127,127,23}. Sources:
# research-powervr-rogue-precision.md (IMG "Demystifying Precision" + published
# G6430/GX6450 rows). The unit's own DDK values remain open.
SEED = {
    "frag": [(15, 15, 10), (15, 15, 10), (127, 127, 23)],   # lowp, mediump, highp
    "vert": [(15, 15, 10), (15, 15, 10), (127, 127, 23)],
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

    def test_lowp_equals_mediump_on_rogue(self):
        # IMG: on Rogue lowp and mediump have identical fp16 representations.
        # The gap the profile closes against Mesa is not the reported value
        # (Mesa reports fp16 rows too) but the EXECUTED precision: Mesa runs
        # lowp math at fp32, the rewriter quantizes it to fp16.
        self.assertEqual(SEED["frag"][0], SEED["frag"][1])


if __name__ == "__main__":
    unittest.main()
