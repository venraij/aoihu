"""Run and control QEMU VMs the same way on Linux, macOS and Windows. Stdlib only.

A VM is a directory. Machine.start() writes vm.json there with the control addresses:
unix sockets, or localhost TCP on Windows, where Python has no unix sockets.
"""
import base64
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time

WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
SHIFTED = dict(zip('~!@#$%^&*()_+{}|:"<>?', "`1234567890-=[]\\;',./"))
QCODES = {" ": "spc", "`": "grave_accent", "-": "minus", "=": "equal", "[": "bracket_left", "]": "bracket_right",
          "\\": "backslash", ";": "semicolon", "'": "apostrophe", ",": "comma", ".": "dot", "/": "slash", "\n": "ret"}
ANSWER_TIMEOUT = 10  # seconds
STOP_TIMEOUT = 30
MAX_SOCKET_PATH = 100  # the systems allow 104 to 108 bytes
INSTALL_HINT = ("brew install qemu" if MAC else "winget install SoftwareFreedomConservancy.QEMU" if WINDOWS else
                "sudo dnf install qemu-system-arm qemu-system-x86 qemu-img  (Debian/Ubuntu: qemu-system qemu-utils)")


def tool(name):
    path = shutil.which(name)
    if not path and WINDOWS:
        path = shutil.which(name, path=os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "qemu"))
    if not path:
        raise SystemExit("%s not found. Install QEMU: %s" % (name, INSTALL_HINT))
    return path


def require(version, why):
    text = subprocess.run([tool("qemu-system-arm"), "--version"], capture_output=True, text=True).stdout
    found = re.search(r"version (\d+)\.(\d+)", text)
    if found and tuple(map(int, found.groups())) < version:
        raise SystemExit("QEMU %s.%s is too old; %d.%d or newer is needed for %s" % (*found.groups(), *version, why))


def opt(path):
    """A path inside a QEMU option list: commas are doubled."""
    return os.path.abspath(path).replace(",", ",,")


def _chardev_address(address):
    return "path=" + opt(address) if isinstance(address, str) else "host=%s,port=%d" % tuple(address)


def x86_accel():
    """Accelerator arguments for an x86-64 Windows guest."""
    if platform.machine().lower() not in ("x86_64", "amd64"):
        print("warning: this computer is not x86-64, so Windows will be emulated and extremely slow")
        return ["-accel", "tcg,thread=multi", "-cpu", "max"]
    if WINDOWS:  # Windows Hypervisor Platform has no "host" CPU; Windows 11 needs SSE4.2 and POPCNT
        return ["-accel", "whpx", "-cpu", "Westmere"]
    if MAC:
        return ["-accel", "hvf", "-cpu", "host"]
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise SystemExit("/dev/kvm is not usable: enable virtualisation in the BIOS and join the 'kvm' group")
    return ["-accel", "kvm", "-cpu", "host"]


def free_port(start=0):
    for port in range(start, start + 100) if start else [0]:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                pass
    raise SystemExit("no free port from %d" % start)


class Channel:
    """Line-based JSON over a QEMU chardev."""
    def __init__(self, addr, timeout=None):
        if isinstance(addr, str):
            self.sock = socket.socket(socket.AF_UNIX)
        else:
            self.sock, addr = socket.socket(), tuple(addr)
        self.sock.settimeout(timeout or ANSWER_TIMEOUT)
        try:
            self.sock.connect(addr)
        except OSError:
            self.sock.close()
            raise
        self.file = self.sock.makefile("rb")

    def send(self, command, arguments=None):
        msg = {"execute": command}
        if arguments:
            msg["arguments"] = arguments
        self.sock.sendall(json.dumps(msg).encode() + b"\n")

    def receive(self):
        line = self.file.readline()
        if not line:
            raise ConnectionError("QEMU closed the connection")
        return json.loads(line.lstrip(b"\xff"))

    def close(self):
        self.file.close()
        self.sock.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Machine:
    def __init__(self, directory):
        self.dir = os.path.abspath(os.path.expanduser(directory))
        self.state = os.path.join(self.dir, "vm.json")

    def path(self, name):
        return os.path.join(self.dir, name)

    def info(self):
        try:
            with open(self.state) as f:
                return json.load(f)
        except FileNotFoundError:
            raise SystemExit("the VM in %s is not running" % self.dir)

    def running(self):
        """A QEMU that accepts connections but does not answer is busy, not stopped."""
        try:
            return self._answers()
        except socket.timeout:
            return True

    def _answers(self):
        if not os.path.exists(self.state):
            return False
        try:
            self.qmp("query-status")
            return True
        except socket.timeout:
            raise
        except (OSError, ValueError):
            return False

    # -- lifecycle
    def start(self, binary, args, window=False, agent=False):
        if self.running():
            return self.info()
        with open(self.path("command.json"), "w") as f:
            json.dump([binary, args, agent], f)
        info = {name: self._control_address(name) for name in (["qmp", "agent"] if agent else ["qmp"])}
        command = [tool(binary), *args]
        for name, address in info.items():
            command += ["-chardev", "socket,id=%s,%s,server=on,wait=off" % (name, _chardev_address(address))]
        info["vnc"] = free_port(5900)
        command += ["-mon", "chardev=qmp,mode=control", "-display", ("cocoa" if MAC else "gtk") if window else "none",
                    "-vnc", "127.0.0.1:%d,share=force-shared" % (info["vnc"] - 5900)]
        process = self._launch(command)
        info["pid"] = process.pid
        with open(self.state, "w") as f:
            json.dump(info, f)
        self._wait_until_up(process)
        return info

    def _control_address(self, name):
        if WINDOWS:
            return ["127.0.0.1", free_port()]
        path = self.path(name + ".sock")
        if len(path) > MAX_SOCKET_PATH:
            raise SystemExit("directory name too long for a control socket: " + self.dir)
        if os.path.exists(path):
            os.remove(path)
        return path

    def _launch(self, command):
        """Start QEMU so that it outlives this script."""
        if WINDOWS:
            detached = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            detached = {"start_new_session": True}
        with open(self.path("qemu.log"), "wb") as log:
            return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **detached)

    def _wait_until_up(self, process):
        for _ in range(60):
            if process.poll() is not None:
                break
            try:
                if self._answers():
                    return
            except socket.timeout:
                pass
            time.sleep(0.5)
        process.kill()
        os.remove(self.state)
        with open(self.path("qemu.log"), errors="replace") as f:
            raise SystemExit("QEMU did not start:\n" + f.read()[-2000:])

    def restart_saved(self, window=False):
        """Start again with the arguments of the last start()."""
        try:
            with open(self.path("command.json")) as f:
                binary, args, agent = json.load(f)
        except FileNotFoundError:
            raise SystemExit("no VM in %s yet" % self.dir)
        return self.start(binary, args, window, agent)

    def shutdown(self, minutes=5):
        """Ask the guest to shut down, and wait for QEMU to end."""
        with Channel(self.info()["agent"]) as c:
            c.send("guest-shutdown")  # never answers
        for _ in range(minutes * 30):
            if not self.running():
                return
            time.sleep(2)

    def stop(self):
        if self.running():
            try:
                self.qmp("quit")
            except (OSError, ValueError):
                pass  # it may close the connection before answering
            end = time.time() + STOP_TIMEOUT
            while self.running():
                if time.time() > end:
                    raise SystemExit("QEMU does not react and is still running (process %s)" % self.info().get("pid"))
                time.sleep(0.25)
        if os.path.exists(self.state):
            os.remove(self.state)

    # -- control
    def qmp(self, command, **arguments):
        with Channel(self.info()["qmp"]) as c:
            c.receive()  # greeting
            for step in (("qmp_capabilities", None), (command, arguments)):
                c.send(*step)
                while True:
                    answer = c.receive()
                    if "error" in answer:
                        raise RuntimeError("%s: %s" % (command, answer["error"]["desc"]))
                    if "return" in answer:
                        break
            return answer["return"]

    def key(self, *names):
        """Press keys together, by QEMU key name. Press and release go in one message: with a
        delay between them, a busy computer makes WinCE repeat the key."""
        self.qmp("input-send-event", events=[
            {"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": n}}}
            for down, order in ((True, names), (False, names[::-1])) for n in order])
        time.sleep(0.08)

    def type(self, text):
        for ch in text:
            shift = ch.isupper() or ch in SHIFTED
            ch = SHIFTED.get(ch, ch.lower())
            self.key(*(["shift"] if shift else []), QCODES.get(ch, ch))

    def click(self, x, y, width, height):
        move = [{"type": "abs", "data": {"axis": a, "value": int(v * 0x7FFF / size)}}
                for a, v, size in (("x", x, width), ("y", y, height))]
        self.qmp("input-send-event", events=move)
        for down in (True, False):
            time.sleep(0.15)
            self.qmp("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "left"}}])

    def screenshot(self, path):
        self.qmp("screendump", filename=os.path.abspath(path), format="png")

    # -- QEMU guest agent (Windows guests)
    def agent(self, command, **arguments):
        for attempt in range(5):
            c = None
            try:
                c = Channel(self.info()["agent"], timeout=60)
                self._sync(c)
                break
            except (OSError, ValueError):  # a busy guest; nothing has been asked of it yet
                if c:
                    c.close()
                if attempt == 4:
                    raise
                time.sleep(5)
        with c:
            c.send(command, arguments)
            answer = c.receive()
            if "error" in answer:
                raise RuntimeError("guest agent: " + answer["error"]["desc"])
            return answer["return"]

    @staticmethod
    def _sync(c):
        """Skip whatever an interrupted client left behind."""
        token = int(time.time() * 1000) & 0x7FFFFFFF
        c.sock.sendall(b"\xff")
        c.send("guest-sync-delimited", {"id": token})
        while True:
            try:
                if c.receive().get("return") == token:
                    return
            except json.JSONDecodeError:
                continue

    def agent_ready(self):
        try:
            with Channel(self.info()["agent"], timeout=5) as c:
                self._sync(c)
                return True
        except (OSError, ValueError):
            return False

    def execute(self, path, *args, timeout=600):
        pid = self.agent("guest-exec", path=path, arg=list(args), **{"capture-output": True})["pid"]
        end = time.time() + timeout
        while time.time() < end:
            try:
                s = self.agent("guest-exec-status", pid=pid)
            except (OSError, ValueError):  # a busy guest can miss a poll; asking again is harmless
                time.sleep(5)
                continue
            if s["exited"]:
                text = "".join(base64.b64decode(s.get(k, "")).decode("cp1252", "replace") for k in ("out-data", "err-data"))
                return s.get("exitcode", 1), text.replace("\r\n", "\n")
            time.sleep(1)
        raise SystemExit("timed out in the guest after %d s" % timeout)

    def powershell(self, script, timeout=600):
        script = "$ProgressPreference='SilentlyContinue'\n" + script
        return self.execute(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile",
                            "-ExecutionPolicy", "Bypass", "-OutputFormat", "Text", "-EncodedCommand",
                            base64.b64encode(script.encode("utf-16le")).decode(), timeout=timeout)

    def write_file(self, path, data):
        h = self.agent("guest-file-open", path=path, mode="wb")
        try:
            for i in range(0, len(data), 1 << 20):
                self.agent("guest-file-write", handle=h, **{"buf-b64": base64.b64encode(data[i:i + (1 << 20)]).decode()})
        finally:
            self.agent("guest-file-close", handle=h)

    def read_file(self, path):
        h, out = self.agent("guest-file-open", path=path, mode="rb"), []
        try:
            while True:
                r = self.agent("guest-file-read", handle=h, count=1 << 20)
                out.append(base64.b64decode(r["buf-b64"]))
                if r["eof"] or not r["count"]:
                    return b"".join(out)
        finally:
            self.agent("guest-file-close", handle=h)
