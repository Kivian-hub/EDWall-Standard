"""Install into disposable Windows workspaces only and exercise the actual WinForms buttons."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

from tests.integration.candidate import digest
from tests.integration.exe_06 import ROOT, launch
from tests.integration.launch import check as training
from tests.unit.test_server import request
from tests.integration.exchange import generate
from src.adapters.backup import transfer
from src.adapters.projects import ProjectStore
from src.server.rdl import HASH

user = c.WinDLL("user32", use_last_error=True)
callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
send = user.SendMessageW
send.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
send.restype = w.LPARAM


def context(home):
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "ProgramFiles", "ProgramFiles(x86)")}
    env["PATH"] = env["SYSTEMROOT"] + r"\System32"
    for name in ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        env[name] = str(home)
    return env


class App:
    def __init__(self, home, exe, *args):
        info = subprocess.STARTUPINFO()
        info.dwFlags = subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = subprocess.SW_HIDE
        self.process = subprocess.Popen([exe, *args], env=context(home), cwd=home, startupinfo=info)
        self.top = None

    def __enter__(self):
        return self

    def __exit__(self, kind, error, stack):
        if self.top:
            user.PostMessageW(self.top, 16, 0, 0)
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        if not error:
            assert self.process.returncode == 0, self.process.returncode

    def controls(self):
        result = {}

        @callback
        def visit(hwnd, data):
            pid = w.DWORD()
            user.GetWindowThreadProcessId(hwnd, c.byref(pid))
            if pid.value == self.process.pid:
                label = c.create_unicode_buffer(1024)
                send(hwnd, 13, len(label), c.addressof(label))
                result[label.value] = hwnd
                if not data:
                    if label.value in ("Soma Setup", "Soma", "Setup"):
                        self.top = hwnd
                    user.EnumChildWindows(hwnd, visit, 1)
            return True
        user.EnumWindows(visit, 0)
        return result

    def wait(self, text, seconds=30):
        end = time.monotonic()+seconds
        while time.monotonic() < end and self.process.poll() is None:
            controls = self.controls()
            if text in controls:
                return controls[text]
            time.sleep(.15)
        raise AssertionError((text, self.process.poll(), [k for k in self.controls()
                                                        if len(k) < 38 or "error" in k.lower()]))

    def language(self, index):
        for hwnd in self.controls().values():
            kind = c.create_unicode_buffer(128)
            user.GetClassNameW(hwnd, kind, len(kind))
            if "COMBOBOX" in kind.value.upper():
                assert send(hwnd, 0x14e, index, 0) == index
                send(user.GetParent(hwnd), 0x111, 65536 | (user.GetDlgCtrlID(hwnd) & 65535), hwnd)
                return
        raise AssertionError("Missing language selector")

    def click(self, text):
        button = self.wait(text)
        assert user.IsWindowEnabled(button)
        send(button, 245, 0, 0)


def server(home, target, token=None):
    with App(home, target/"Soma.exe") as app:
        app.click("Start server")
        app.wait("Stop server")
        if not token:
            app.click("Show key")
            controls = app.controls()
            token, = [k for k in controls if re.fullmatch(r"[A-Za-z0-9_-]{43}", k)]
            app.click("Hide key")
        else:
            assert not user.IsWindowEnabled(app.wait("Show key"))
        address, = [k for k in app.controls() if k.startswith("http://127.0.0.1:")]
        port = urlsplit(address).port
        request(port, "no-access", "list", 403)
        state = request(port, token, "list")
        assert state["user"] == "admin" and state["capacity"] == "Administrator"
        assert state["create"] and state["reference"]
        app.click("Stop server")
        app.wait("Start server")
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", port)) != 0
    assert token.encode() not in (target/"ServerData/access.sqlite").read_bytes()
    print("Local administrator, reference, authorization and shutdown OK", flush=True)
    return token


def check(exe):
    assert (exe.parent/"SHA256SUMS.txt").read_text().split() == [digest(exe),exe.name]
    home = Path(tempfile.mkdtemp(dir=ROOT/".local/tmp", prefix="Setup-"))
    print(home, flush=True)
    target = home/"Рабочее место 01"
    def run(folder, *args, ok=True):
        result = subprocess.run([exe, "--target", folder, *args], cwd=home, env=context(home),
                                capture_output=True, timeout=60)
        assert result.returncode == (0 if ok else 1), (result.returncode,result.stderr[:250])

    with App(home, exe, "--target", target) as wizard:
        wizard.wait("Install")
        wizard.language(1)
        wizard.wait("Установить")
        wizard.language(0)
        wizard.click("Server  ·  Soma Server")
        wizard.click("Install")
        wizard.wait("Open Soma", 60)
        assert (target/"Soma.install").read_text().splitlines()[1] == "both"
    print("Interactive setup OK",flush=True)
    token = server(home, target)
    run(target, "--install", "both")
    for path in ("Desktop/.local/library","Desktop/_internal/src/server","Server/_internal/src/server"):
        assert digest(target/path/"cfihos-2.0.0.sqlite") == HASH
    store,p,_ = generate(home/"source", ("Synapse",))
    projects=ProjectStore(target/"Desktop/.local/projects")
    transfer(store.path(p.id), projects)
    launch(target/"Desktop/Soma.exe", p.name+" — Soma", home)
    assert projects.open(p.id)==p
    training(target/"SomaStart.exe", ROOT/"artifacts/start/b30c2a73dc/SHA256SUMS.txt")
    sentinel = target/"preserve.txt"
    sentinel.write_text("Keep", "utf8")
    (target/"Guide.txt").unlink()
    run(target, "--install", "desktop")
    assert (target/"Guide.txt").exists()
    run(target, "--uninstall")
    for binary in ["Soma.exe", "Desktop/Soma.exe", "Server/SomaServer.exe", "SomaStart.exe"]:
        assert not (target/binary).exists()
    assert projects.open(p.id)==p and sentinel.read_text()=="Keep"
    run(target,"--install","server")
    assert not (target/"Desktop/Soma.exe").exists()
    server(home,target,token)
    run(target,"--install","desktop")
    assert projects.open(p.id)==p and (target/"Server/SomaServer.exe").exists()
    pc=home/"PC"
    run(pc,"--install","desktop","--ru")
    assert not (pc/"Server/SomaServer.exe").exists()
    with App(home,pc/"Soma.exe") as hub:
        hub.wait("Открыть Desktop")
        run(pc, "--uninstall",ok=False)
        assert (pc/"Desktop/Soma.exe").exists()
        hub.language(0)
        hub.wait("Open Desktop")
        hub.language(1)
        hub.wait("Открыть Desktop")
    assert (pc/"Desktop/.local/language.txt").read_text()=="ru"
    with App(home,exe,"--target",pc) as wizard:
        wizard.wait("Восстановить / добавить")
    original = (pc/"Guide.txt").read_bytes()
    (pc/"Guide.txt").write_text("custom content")
    run(pc,"--uninstall",ok=False)
    assert (pc/"Guide.txt").read_text()=="custom content" and (pc/"Soma.exe").is_file()
    (pc/"Guide.txt").write_bytes(original)
    other = home/"occupied"
    other.mkdir()
    (other/"file").write_text("Keep")
    run(other,"--install","server",ok=False)
    assert (other/"file").read_text()=="Keep" and not (other/"Soma.install").exists()
    # A collision late in the move sequence must restore the original marker and files.
    (pc/"Server").mkdir()
    (pc/"Server/SomaServer.exe").mkdir()
    marker=(pc/"Soma.install").read_bytes()
    run(pc,"--install","server",ok=False)
    assert (pc/"Soma.install").read_bytes()==marker
    assert not list((pc/"Server").rglob("*.dll")) and (pc/"Desktop/Soma.exe").is_file()
    assert not list(home.glob(".soma-setup-*"))
    print("Desktop, Server, both, EN/RU, busy files, rollback, repair, reinstall and data preservation OK")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
