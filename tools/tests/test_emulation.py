"""Guards for emulation/: the disk builder, kernel patcher and templates stay consistent."""
import contextlib
import hashlib
import importlib.util
import io
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from xml.dom import minidom

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EMU = os.path.join(REPO, "emulation")
sys.path[:0] = [os.path.join(EMU, "wince"), os.path.join(EMU, "build-box"), os.path.join(EMU, "build-box", "qt")]
import disks
import patch_nk


class Disks(unittest.TestCase):
    def test_partition_chain_matches_layout(self):
        tables, found, at, ext = disks.hdd_tables(), [], 0, None
        while at is not None:
            sector, nxt = tables[at], None
            self.assertEqual(sector[510:], b"\x55\xaa")
            for i in range(4):
                kind = sector[450 + 16 * i]
                start, count = struct.unpack_from("<II", sector, 454 + 16 * i)
                if kind == 0x0C:
                    found.append((at + start, count // disks.MIB))
                elif kind == 0x0F:
                    nxt = (ext or 0) + start
            ext = ext or nxt
            at = nxt
        self.assertEqual(found, list(disks.hdd_layout().values()))
        # WinCE's volume 6 offset, which bench.py relies on
        self.assertEqual(disks.hdd_layout()["HDD6"], (7362560, 512))

    def test_app_volume_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "pkg/app"))
            with open(os.path.join(tmp, "pkg/app/Mixed Case.dll"), "wb") as f:
                f.write(b"payload" * 999)
            sums = []
            for name in ("a", "b"):
                path = os.path.join(tmp, name)
                with open(path, "wb") as f:
                    f.truncate(300 << 20)
                disks._volume(path, "HDD3", disks.MIB, 256, os.path.join(tmp, "pkg"))
                h = hashlib.sha256()
                with open(path, "rb") as f:
                    for block in iter(lambda: f.read(1 << 20), b""):
                        h.update(block)
                sums.append(h.hexdigest())
                if sys.platform.startswith("linux"):
                    self.assertLess(os.stat(path).st_blocks * 512, 8 << 20, "image is not sparse")
            self.assertEqual(*sums)


    def test_colliding_short_names_are_numbered(self):
        used = set()
        names = [disks.fat32.make_short_name(n, used)[0] for n in ("a.html", "A.HTM", ".x", ".y", "_.X")]
        self.assertEqual(len(set(names)), 5)


class KernelPatch(unittest.TestCase):
    def test_refuses_an_unknown_image(self):
        with self.assertRaises(SystemExit):
            patch_nk.patch(b"\0" * 4096)

    def test_ram_table_points_at_itself(self):
        words = struct.unpack("<8I", patch_nk.ram_table())
        self.assertEqual(words[4], patch_nk.TABLE_FN + 20)
        self.assertEqual((words[5] << 8) + words[6], 0xFFF00000)


class Installers(unittest.TestCase):
    def load(self, name):
        spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(EMU, name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_scripts_show_help(self):
        for name in ("install-all.py", "install-build-vm.py", "install-wince-vm.py", "bench.py", "build-box/guest.py"):
            r = subprocess.run([sys.executable, os.path.join(EMU, name), "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, name + r.stderr)

    def test_answer_file(self):
        build = self.load("install-build-vm")
        for label, has_key in (("CENA_X64FREE_EN-US_DV5", False), ("CCCOMA_X64FRE_EN-US_DV9", True)):
            text = build.answer_file(label, None, "en-US").decode()
            minidom.parseString(text)  # our own file, not untrusted input
            self.assertNotRegex(text, "@[A-Z]+@")
            self.assertEqual("<ProductKey>" in text, has_key)

    def test_patch_applier_keeps_line_endings(self):
        import overlay
        files = {}
        patch = b"--- a/x/f\n+++ b/x/f\n@@ -1,3 +1,4 @@\n one\n-two\n+2\n+2b\n three\n"
        overlay.apply(patch, lambda name: b"one\r\ntwo\r\nthree\r\n", files)
        self.assertEqual(files, {"x/f": b"one\r\n2\r\n2b\r\nthree\r\n"})
        with self.assertRaises(SystemExit):
            overlay.apply(patch, lambda name: b"other\n", {})

    def test_damaged_partial_download_is_fetched_again(self):
        import media
        good = b"good" * 1000

        def download(url, part, label):  # resumes, like the real one
            size = os.path.getsize(part) if os.path.exists(part) else 0
            with open(part, "ab") as f:
                f.write(good[size:])

        files = {"f.bin": ("test file", hashlib.sha256(good).hexdigest(), ["http://example.invalid/f"])}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(media, "FILES", files), \
                mock.patch.object(media, "_download", download), contextlib.redirect_stdout(io.StringIO()):
            with open(os.path.join(tmp, "f.bin.part"), "wb") as f:
                f.write(b"bad!")
            media.fetch_all(tmp)
            with open(os.path.join(tmp, "f.bin"), "rb") as f:
                self.assertEqual(f.read(), good)

    def test_software_gl_replaces_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, data in (("app/libEGL.dll", b"gpu"), ("softgl/libEGL.dll", b"soft")):
                os.makedirs(os.path.join(tmp, os.path.dirname(rel)), exist_ok=True)
                with open(os.path.join(tmp, rel), "wb") as f:
                    f.write(data)
            for soft, want in ((False, b"gpu"), (True, b"soft")):
                files = disks.package(tmp, soft)
                self.assertEqual(files["app/libEGL.dll"], want)
                self.assertFalse([k for k in files if k.startswith("softgl")])

    def test_guest_scripts_are_ascii(self):  # Windows PowerShell misreads anything else
        for name in os.listdir(os.path.join(EMU, "build-box")):
            if name.endswith((".ps1", ".bat")):
                with open(os.path.join(EMU, "build-box", name), "rb") as f:
                    self.assertTrue(f.read().isascii(), name)

    def test_readme_links_resolve(self):
        broken = []
        for root, _, files in os.walk(EMU):
            for name in files:
                if name.endswith(".md"):
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", f.read()):
                            if not os.path.exists(os.path.join(root, link)):
                                broken.append("%s: %s" % (name, link))
        self.assertEqual(broken, [])

    def test_no_binaries(self):
        bad = [n for _, _, files in os.walk(EMU) for n in files
               if n.lower().endswith((".dll", ".exe", ".lib", ".img", ".raw", ".qcow2", ".bin"))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
