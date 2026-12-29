"""Offline tests for skills/install.py (fixtures built in code, no artifacts)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INSTALL = REPO / "skills" / "install.py"


def load_module():
    spec = importlib.util.spec_from_file_location("install_skills", INSTALL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class InstallSkillsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.skills = self.tmp / "skills"
        self.dest = self.tmp / "profile-skills"
        self.skills.mkdir()
        for name in ("alpha", "beta"):
            d = self.skills / name / "references"
            d.mkdir(parents=True)
            (d.parent / "SKILL.md").write_text(f"---\nname: {name}\n---\n# {name}\n")
            (d / "note.md").write_text("note\n")
        self.mod = load_module()
        self.mod.SKILLS_DIR = self.skills

    def test_list_returns_skill_names(self):
        self.assertEqual(self.mod.cmd_list(), ["alpha", "beta"])

    def test_install_copies_full_skill_tree(self):
        self.mod.cmd_install(["alpha"], str(self.dest))
        self.assertTrue((self.dest / "alpha" / "SKILL.md").is_file())
        self.assertTrue((self.dest / "alpha" / "references" / "note.md").is_file())

    def test_install_replaces_existing_copy(self):
        stale = self.dest / "alpha"
        (stale / "old").mkdir(parents=True)
        (stale / "old" / "junk.txt").write_text("junk\n")
        self.mod.cmd_install(["alpha"], str(self.dest))
        self.assertFalse((stale / "old").exists())
        self.assertTrue((stale / "SKILL.md").is_file())

    def test_check_clean_then_drift(self):
        self.mod.cmd_install(["alpha", "beta"], str(self.dest))
        self.assertEqual(self.mod.cmd_check(["alpha", "beta"], str(self.dest)), [])
        (self.dest / "alpha" / "SKILL.md").write_text("edited\n")
        problems = self.mod.cmd_check(["alpha", "beta"], str(self.dest))
        self.assertEqual(len(problems), 1)
        self.assertIn("alpha", problems[0])

    def test_install_unknown_skill_fails(self):
        with self.assertRaises(SystemExit):
            self.mod.cmd_install(["nope"], str(self.dest))


if __name__ == "__main__":
    unittest.main()
