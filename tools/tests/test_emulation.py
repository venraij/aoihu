"""Guards for emulation/: the disk builder, kernel patcher and templates stay consistent."""
import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from unittest import mock
from xml.dom import minidom

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EMU = os.path.join(REPO, "emulation")
sys.path[:0] = [EMU, os.path.join(REPO, "tools"), os.path.join(EMU, "wince"), os.path.join(EMU, "build-box"), os.path.join(EMU, "build-box", "qt")]
import bench
import disks
import mapimg
import patch_nk
import paths
import qemu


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

    def long_names(self, fat, folder):
        """Decode the long names of a folder; mapimg only reads the short ones."""
        entries = fat.read_clusters(folder, 1 << 20)
        parts = []
        for entry in (entries[i:i + 32] for i in range(0, len(entries), 32)):
            if entry[0] == 0:
                return
            if entry[11] == 0x0F:
                parts.insert(0, entry)
                continue
            if parts:
                self.assertEqual([p[0] & 0x3F for p in parts], list(range(1, len(parts) + 1)))
                checksum = 0
                for byte in entry[:11]:
                    checksum = ((checksum >> 1) + ((checksum & 1) << 7) + byte) & 0xFF
                self.assertEqual({p[13] for p in parts}, {checksum})
                yield b"".join(p[1:11] + p[14:26] + p[28:32] for p in parts).decode("utf-16-le").split("\0")[0]
            parts = []

    def test_a_folder_with_many_long_names_reads_back(self):
        contents = {b"%d" % i for i in range(150)}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "image")
            disks.fat32.build_image(path, {"FOLDER/A rather long file name %s.qml" % c.decode(): c for c in contents},
                                    size_mib=64, mbr=False)
            with mapimg.Fat32(path) as fat:
                folder = next(cluster for name, _, cluster, _ in fat.listdir(fat.rootclus) if name == b"FOLDER     ")
                files = [(cluster, size) for name, _, cluster, size in fat.listdir(folder) if not name.startswith(b".")]
                self.assertEqual({fat.read_clusters(*f) for f in files}, contents)
                self.assertEqual(set(self.long_names(fat, folder)),
                                 {"A rather long file name %s.qml" % c.decode() for c in contents})

    def test_colliding_short_names_are_numbered(self):
        used = set()
        names = [disks.fat32.make_short_name(n, used)[0] for n in ("a.html", "A.HTM", ".x", ".y", "_.X")]
        self.assertEqual(len(set(names)), 5)


class KernelPatch(unittest.TestCase):
    def test_refuses_an_unknown_image(self):
        with self.assertRaises(SystemExit):
            patch_nk.patch(b"\0" * 4096)

    def test_changes_only_the_listed_words(self):
        image = bytearray(max(va for va, *_ in patch_nk.WORDS) + 4 - patch_nk.BASE)
        for va, old, _, _ in patch_nk.WORDS:
            struct.pack_into("<I", image, va - patch_nk.BASE, old)
        expected = bytearray(image)
        for va, _, new, _ in patch_nk.WORDS:
            struct.pack_into("<I", expected, va - patch_nk.BASE, new)
        with mock.patch.object(patch_nk, "MD5", hashlib.md5(image).hexdigest()):
            patched = patch_nk.patch(bytes(image))
        table_at = patch_nk.TABLE_FN - patch_nk.BASE
        self.assertTrue(patched[:len(image)] == expected, "wrong words changed")
        self.assertEqual(patched[len(image):table_at].strip(b"\0"), b"")
        self.assertEqual(patched[table_at:], patch_nk.ram_table())

    def test_refuses_an_unexpected_word(self):
        image = bytes(max(va for va, *_ in patch_nk.WORDS) + 4 - patch_nk.BASE)
        with mock.patch.object(patch_nk, "MD5", hashlib.md5(image).hexdigest()):
            with self.assertRaisesRegex(SystemExit, "found 00000000"):
                patch_nk.patch(image)

    def test_ram_table_points_at_itself(self):
        words = struct.unpack("<8I", patch_nk.ram_table())
        self.assertEqual(words[4], patch_nk.TABLE_FN + 20)
        self.assertEqual((words[5] << 8) + words[6], 0xFFF00000)


class SharedMemory(unittest.TestCase):
    def test_too_little_is_refused_before_qemu_starts(self):
        vm = mock.Mock()
        with mock.patch.object(bench.shutil, "disk_usage", return_value=mock.Mock(free=64 << 20)):
            with self.assertRaisesRegex(SystemExit, "64 MB free"):
                bench.start_with_gpu(vm, window=False)
        vm.start.assert_not_called()


class DesktopWait(unittest.TestCase):
    """Feeds bench.wait_desktop() a series of screens and counts how many it looked at."""
    def look(self, *screens):
        looked = []

        def next_screen(vm):
            looked.append(screens[min(len(looked), len(screens) - 1)])
            return looked[-1]

        clock = [0.0]
        with mock.patch.object(bench, "screen_pixels", next_screen), \
                mock.patch.object(bench.time, "time", lambda: clock[0]), \
                mock.patch.object(bench.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)):
            bench.wait_desktop(None, minutes=1)
        return len(looked)

    @staticmethod
    def screen(content, taskbar=True, size=(bench.WIDTH, bench.HEIGHT)):
        width, height = size
        bar = (bench.TASKBAR_GREY if taskbar else b"\0\0\0") * (width * bench.TASKBAR_HEIGHT)
        return width, height, bytes([content]) * (3 * width * (height - bench.TASKBAR_HEIGHT)) + bar

    def test_waits_until_drawing_has_stopped(self):
        boot, half, done = self.screen(0, taskbar=False), self.screen(1), self.screen(2)
        self.assertEqual(self.look(boot, half, done), 3 + bench.STILL_SHOTS)

    def test_a_still_screen_without_a_desktop_is_not_ready(self):
        for screen in (self.screen(0, taskbar=False), self.screen(0, size=(640, 480))):
            with self.assertRaisesRegex(SystemExit, "did not appear"):
                self.look(screen)


def load_script(name):
    """Import a script whose file name is not a valid module name."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(EMU, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeSocket:
    """A TCP server that answers line-based JSON the way QEMU's monitor and guest agent do."""
    def __init__(self, answer, greeting=None):
        self.answer, self.greeting = answer, greeting
        self.server = socket.create_server(("127.0.0.1", 0))
        self.address = list(self.server.getsockname())
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            with client, client.makefile("rwb") as stream:
                try:
                    self._talk(stream)
                except OSError:
                    pass

    def _talk(self, stream):
        if self.greeting:
            stream.write(json.dumps(self.greeting).encode() + b"\n")
            stream.flush()
        for line in stream:
            request = json.loads(line.lstrip(b"\xff"))
            for reply in self.answer(request["execute"], request.get("arguments", {})):
                stream.write(json.dumps(reply).encode() + b"\n")
            stream.flush()


# Stands in for QEMU: opens the control socket it is told to and answers until "quit".
FAKE_QEMU = r'''
import json, re, socket, sys
spec = next(a for a in sys.argv if a.startswith("socket,id=qmp"))
path, port = re.search(r"path=([^,]+)", spec), re.search(r"port=(\d+)", spec)
if path:
    server = socket.socket(socket.AF_UNIX)
    server.bind(path.group(1))
else:
    server = socket.socket()
    server.bind(("127.0.0.1", int(port.group(1))))
server.listen(5)
while True:
    client = server.accept()[0].makefile("rwb")
    client.write(b'{"QMP": {}}\n')
    client.flush()
    for line in client:
        client.write(b'{"return": {}}\n')
        client.flush()
        if json.loads(line)["execute"] == "quit":
            sys.exit()
'''


class MachineLifecycle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)  # Windows may still hold the log open
        self.vm = qemu.Machine(folder)
        self.addCleanup(self.vm.stop)
        patch = mock.patch.object(qemu, "tool", lambda name: sys.executable)
        patch.start()
        self.addCleanup(patch.stop)

    def test_start_restart_and_stop(self):
        self.assertFalse(self.vm.running())
        info = self.vm.start("qemu", ["-c", FAKE_QEMU])
        self.assertTrue(self.vm.running())
        self.assertEqual(self.vm.start("qemu", ["-c", "would fail"]), info)
        self.vm.stop()
        self.assertFalse(self.vm.running())
        self.assertNotEqual(self.vm.restart_saved()["pid"], info["pid"])

    def test_a_failed_start_shows_what_qemu_said(self):
        with self.assertRaisesRegex(SystemExit, "no such machine"):
            self.vm.start("qemu", ["-c", "raise SystemExit('no such machine')"])
        self.assertFalse(self.vm.running())


class MachineControl(unittest.TestCase):
    def machine(self, **sockets):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for fake in sockets.values():
            self.addCleanup(fake.server.close)
        with open(os.path.join(folder.name, "vm.json"), "w") as f:
            json.dump({name: fake.address for name, fake in sockets.items()}, f)
        return qemu.Machine(folder.name)

    def test_typing_presses_shift_only_where_needed(self):
        pressed = []

        def monitor(command, arguments):
            if command == "input-send-event":
                pressed.append([(e["data"]["key"]["data"], e["data"]["down"]) for e in arguments["events"]])
            return [{"return": {}}]

        with mock.patch.object(qemu.time, "sleep"):
            self.machine(qmp=FakeSocket(monitor, greeting={"QMP": {}})).type('aB_\n')
        self.assertEqual(pressed, [
            [("a", True), ("a", False)],
            [("shift", True), ("b", True), ("b", False), ("shift", False)],
            [("shift", True), ("minus", True), ("minus", False), ("shift", False)],
            [("ret", True), ("ret", False)]])

    def test_a_silent_qemu_still_counts_as_running(self):
        vm = self.machine(qmp=FakeSocket(lambda command, arguments: []))  # accepts, but never says a word
        with mock.patch.object(qemu, "ANSWER_TIMEOUT", 0.2), mock.patch.object(qemu, "STOP_TIMEOUT", 0.5):
            self.assertTrue(vm.running())
            with self.assertRaisesRegex(SystemExit, "still running"):
                vm.stop()
            self.assertTrue(os.path.exists(vm.state), "the scripts lost track of a running VM")

    def test_monitor_errors_are_reported(self):
        def monitor(command, arguments):
            return [{"return": {}}] if command == "qmp_capabilities" else [{"error": {"desc": "no such thing"}}]

        with self.assertRaisesRegex(RuntimeError, "no such thing"):
            self.machine(qmp=FakeSocket(monitor, greeting={"QMP": {}})).qmp("bogus")

    def guest(self, **handlers):
        """A guest agent that still has an old reply queued, as after an interrupted client."""
        def agent(command, arguments):
            if command == "guest-sync-delimited":
                return [{"return": "left over"}, {"return": arguments["id"]}]
            return [{"return": handlers[command.replace("-", "_")](**{k.replace("-", "_"): v for k, v in arguments.items()})}]

        return self.machine(agent=FakeSocket(agent))

    def test_guest_command_returns_exit_code_and_output(self):
        vm = self.guest(guest_exec=lambda path, arg, capture_output: {"pid": 42},
                        guest_exec_status=lambda pid: {"exited": True, "exitcode": 3, "err-data": base64.b64encode(b"bad\r\n").decode(),
                                                       "out-data": base64.b64encode(b"one\r\n").decode()})
        self.assertEqual(vm.execute("x.exe", "/a"), (3, "one\nbad\n"))

    def test_guest_files_survive_the_round_trip(self):
        data, stored = os.urandom((1 << 20) + 5), bytearray()

        def write(handle, buf_b64):
            stored.extend(base64.b64decode(buf_b64))
            return {}

        def read(handle, count):
            chunk = bytes(stored[:count])
            del stored[:count]
            return {"count": len(chunk), "eof": not stored, "buf-b64": base64.b64encode(chunk).decode()}

        vm = self.guest(guest_file_open=lambda path, mode: 7, guest_file_close=lambda handle: {},
                        guest_file_write=write, guest_file_read=read)
        vm.write_file("C:\\x", data)
        self.assertEqual(bytes(stored), data)
        self.assertEqual(vm.read_file("C:\\x"), data)


class GuestFiles(unittest.TestCase):
    def test_only_windows_scripts_get_crlf(self):
        import guest
        self.assertEqual(guest.for_windows("a.bat", b"x\r\ny\n"), b"x\r\ny\r\n")
        self.assertEqual(guest.for_windows("a.cpp", b"x\n"), b"x\n")

    def test_unpack_understands_windows_paths_and_clears_old_files(self):
        import guest
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("app\\qml\\main.qml", b"new")
            z.writestr("app\\empty\\", b"")
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "package")
            os.makedirs(os.path.join(dest, "stale"))
            guest.unpack(archive.getvalue(), dest)
            self.assertEqual(sorted(os.listdir(dest)), ["app"])
            self.assertEqual(sorted(os.listdir(os.path.join(dest, "app"))), ["empty", "qml"])
            with open(os.path.join(dest, "app", "qml", "main.qml"), "rb") as f:
                self.assertEqual(f.read(), b"new")

    def test_sdk_edits_apply_once(self):
        fix = load_script("build-box/qt/fix-ce-sdk")
        changes = [("#endif\n", "added\n")]
        once = fix.edit("start\n#endif\n", changes)
        self.assertEqual(once, "start\nadded\n#endif\n")
        self.assertEqual(fix.edit(once, changes), once)

    def test_sdk_edits_refuse_an_unexpected_header(self):
        fix = load_script("build-box/qt/fix-ce-sdk")
        for text in ("no anchor", "#endif\n#endif\n"):
            with self.assertRaises(ValueError):
                fix.edit(text, [("#endif\n", "added\n")])

    def test_only_accessible_bindings_are_stripped(self):
        strip = load_script("stubs/strip_accessible").strip
        text = "Item {\n    Accessible.role: Accessible.Button\n    width: 3 // Accessible.name\n}\n"
        self.assertEqual(strip(text), ("Item {\n    width: 3 // Accessible.name\n}\n", 1))


class AppSlot(unittest.TestCase):
    def test_manifest_and_scripts_use_the_same_slot(self):
        with open(os.path.join(paths.APP_SOURCE, "app", "ManifestFile.ini")) as f:
            package_id = re.search(r"^PackageID\s*=\s*(\S+)", f.read(), re.M).group(1)
        self.assertEqual(package_id, paths.APP_SLOT)


class IviStub(unittest.TestCase):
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

    def test_exports_what_the_app_imports(self):
        with open(os.path.join(EMU, "stubs/ivi/IVIExtensionStub.def")) as f:
            self.assertEqual(self.REQUIRED_EXPORTS - set(f.read().split()), set())


class Installers(unittest.TestCase):

    def test_scripts_show_help(self):
        for name in ("install-all.py", "install-build-vm.py", "install-wince-vm.py", "bench.py", "build-box/guest.py"):
            r = subprocess.run([sys.executable, os.path.join(EMU, name), "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, name + r.stderr)

    def test_finished_steps_are_not_repeated(self):
        steps = load_script("install-build-vm").Steps
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            path, ran = os.path.join(tmp, "steps.txt"), []
            steps(path).once("one", "first", lambda: ran.append("one"))
            with self.assertRaises(ZeroDivisionError):
                steps(path).once("two", "second", lambda: 1 / 0)
            steps(path).once("one", "first", lambda: ran.append("one again"))
            steps(path).once("two", "second", lambda: ran.append("two"))
        self.assertEqual(ran, ["one", "two"])

    def test_restart_waits_for_the_new_boot(self):
        build = load_script("install-build-vm")
        clock = [1000.0]

        class SlowWindows:
            """Needs 100 seconds to shut down, answering all the while, then boots in 60."""
            booted = 0.0

            def agent_ready(self):
                return not 1100 <= clock[0] < 1160

            def running(self):
                return True

            def powershell(self, script, timeout=0):
                if "Restart-Computer" in script:
                    return 0, ""
                return 0, "%d\n" % (clock[0] - (1100 if clock[0] >= 1160 else self.booted))

        with mock.patch.object(build.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)), \
                mock.patch.object(build.time, "time", lambda: clock[0]):
            build.restart(SlowWindows())
        self.assertGreaterEqual(clock[0], 1160)

    def test_answer_file(self):
        build = load_script("install-build-vm")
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
