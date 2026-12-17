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
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
import hashlib
import ssl
import json

from tests.integration.candidate import digest
from tests.integration.exe_06 import ROOT, launch
from tests.integration.launch import check as training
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
    env["ProgramData"] = str(home/"Common")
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
        def label_is_language(hwnd):
            name = c.create_unicode_buffer(80)
            send(hwnd, 13, len(name), c.addressof(name))
            return name.value in ("English", "Русский")

        for hwnd in self.controls().values():
            kind = c.create_unicode_buffer(128)
            user.GetClassNameW(hwnd, kind, len(kind))
            if "COMBOBOX" in kind.value.upper() and send(hwnd, 0x146, 0, 0) == 2 and label_is_language(hwnd):
                assert send(hwnd, 0x14e, index, 0) == index
                send(user.GetParent(hwnd), 0x111, 65536 | (user.GetDlgCtrlID(hwnd) & 65535), hwnd)
                return
        raise AssertionError("Missing language selector")

    def click(self, text):
        button = self.wait(text)
        assert user.IsWindowEnabled(button)
        send(button, 245, 0, 0)


def first_key(path):
    class Blob(c.Structure):
        _fields_ = [("size", w.DWORD), ("ptr", c.c_void_p)]
    raw = path.read_bytes()
    buf = c.create_string_buffer(raw)
    result = Blob()
    assert c.windll.crypt32.CryptUnprotectData(c.byref(Blob(len(raw), c.addressof(buf))), None, None,
                                               None, None, 1, c.byref(result))
    try:
        return c.string_at(result.ptr, result.size).decode()
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(result.ptr))


def server(home, target, token=None):
    ip, port, profile = (target/"Soma.network").read_text().splitlines()
    ip = ip.split("/")[0]
    port = int(port)
    assert profile == "private"
    proc = subprocess.Popen([target/"Server/SomaService.exe", "--console"], cwd=home, env=context(home),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with ThreadPoolExecutor(1) as pool:
            line = pool.submit(proc.stdout.readline)
            try:
                ready = line.result(60).decode().strip()
            except TimeoutError:
                proc.kill()
                raise
        if not ready:
            raise AssertionError(proc.stderr.read().decode(errors="replace"))
        assert ready == f"https://{ip}:{port}"
        cert = (target/"ServicePublic/SomaServer.cer").read_bytes()
        with App(home, target/"Soma.exe") as panel:
            panel.wait(ready)
            panel.wait(hashlib.sha256(cert).hexdigest().upper())
            panel.wait("Administrator key")
        assert proc.poll() is None
        secret = target/"ServiceState/FirstKey.bin"
        if not token:
            token = first_key(secret)
            assert token.encode() not in secret.read_bytes()
            secret.unlink()
        else:
            assert not secret.exists()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=cert)
        for host in ("127.0.0.1", ip):
            def api(key, status=200, **headers):
                conn = HTTPSConnection(host, port, context=ctx, timeout=10)
                try:
                    conn.request("POST", "/api", '{"op":"list"}',
                                 {"Authorization": "Bearer "+key, "Content-Type": "application/json", **headers})
                    res = conn.getresponse()
                    assert res.status == status, res.status
                    return json.loads(res.read())
                finally:
                    conn.close()
            api("no-access", 403)
            api(token, 403, Origin="https://example.org")
            api(token, 403, Host=f"example.org:{port}")
            state = api(token, Origin=f"https://{host}:{port}")
            assert state["user"] == "admin" and state["capacity"] == "Administrator"
            assert state["create"] and state["reference"]
        print("Service worker, HTTPS on LAN IP and loopback, certificate, authorization and panel close OK", flush=True)
    finally:
        proc.stdin.close()
        proc.wait(timeout=45)
    assert proc.returncode == 0
    assert token.encode() not in (target/"ServerData/access.sqlite").read_bytes()
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0
    return token


def check(exe):
    assert (exe.parent/"SHA256SUMS.txt").read_text().split() == [digest(exe),exe.name]
    home = Path(tempfile.mkdtemp(dir=ROOT/".local/tmp", prefix="Setup-"))
    print(home, flush=True)
    target = home/"Рабочее место 01"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    def run(folder, *args, ok=True, installer=None, extract=True):
        extra = ["--lan", network, "--port", str(port)] if "server" in args or "both" in args else []
        switches = [] if not extract or (folder == home/"PC" and args == ("--install", "desktop", "--ru")) else ["--extract"]
        result = subprocess.run([installer or exe, *switches, "--target", folder, *args, *extra], cwd=home, env=context(home),
                                capture_output=True, timeout=60)
        assert result.returncode == (0 if ok else 1), (result.returncode,result.stderr[:250])

    with App(home, exe) as wizard:
        wizard.wait("Browse…")
        pc_default, = [p for p in wizard.controls() if p.endswith("\\Soma")]
        wizard.click("Server  ·  Soma Server")
        server_default, = [p for p in wizard.controls() if p.endswith("\\Soma")]
        assert pc_default != server_default and all(Path(p).is_absolute() for p in (pc_default, server_default))

    with App(home, exe, "--extract", "--target", home/"Default") as wizard:
        field = wizard.wait(str(home/"Default"))
        value = c.create_unicode_buffer(str(target))
        send(field, 12, 0, c.addressof(value))
        wizard.wait(str(target))
        wizard.wait("Install")
        wizard.language(1)
        wizard.wait("Установить")
        wizard.language(0)
        wizard.click("Server  ·  Soma Server")
        network, = [t for t in wizard.controls() if re.fullmatch(r"[0-9.]+/\d+", t)]
        editor = wizard.wait("8743")
        number = c.create_unicode_buffer(str(port))
        send(editor, 12, 0, c.addressof(number))
        wizard.click("Install")
        wizard.wait("Open Soma", 60)
        assert (target/"Soma.install").read_text().splitlines()[1] == "both"
    assert (target/"Soma.network").read_text().splitlines()[1] == str(port)
    print("Interactive setup OK",flush=True)
    token = server(home, target)
    cert_before = digest(target/"ServicePublic/SomaServer.cer")
    run(target, "--install", "both")
    for path in ("Desktop/.local/library","Desktop/_internal/src/server","Server/_internal/src/server"):
        assert digest(target/path/"cfihos-2.0.0.sqlite") == HASH
    store,p,_ = generate(home/"source", ("Synapse",))
    projects=ProjectStore(target/"Desktop/.local/projects")
    transfer(store.path(p.id), projects)
    launch(target/"Desktop/Soma.exe", p.name+" — Soma", home)
    assert projects.open(p.id)==p
    training(target/"SomaStart.exe", ROOT/"artifacts/start/ddb1aff15e/SHA256SUMS.txt")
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
    assert digest(target/"ServicePublic/SomaServer.cer") == cert_before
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
    bad = home/"BadNetwork"
    run(bad, "--install", "desktop", "--lan", "8.8.8.8/24", ok=False)
    assert not bad.exists()
    assert not list(home.glob(".soma-setup-*"))
    print("Desktop, Server, both, EN/RU, busy files, rollback, repair, reinstall and data preservation OK")

    # An installation made by an earlier installer must upgrade and uninstall.
    earlier = ROOT/"artifacts/setup/b8e1054347/SomaSetup.exe"
    assert (earlier.parent/"SHA256SUMS.txt").read_text().split() == [digest(earlier), earlier.name]
    upgrade = home/"Upgrade"
    run(upgrade, "--install", "desktop", "--ru", installer=earlier, extract=False)
    assert (upgrade/"Soma.install").read_text().splitlines()[2] == "b8e1054347c926ae29504efe90e7fdc607ef93fd"
    keep = upgrade/"preserve.txt"
    keep.write_text("Keep", "utf8")
    guide = (upgrade/"Guide.txt").read_bytes()
    (upgrade/"Guide.txt").write_bytes(guide + b"edited")
    run(upgrade, "--install", "desktop", ok=False, extract=False)
    run(upgrade, "--uninstall", ok=False, extract=False)
    (upgrade/"Guide.txt").write_bytes(guide)
    run(upgrade, "--install", "desktop", extract=False)
    assert (upgrade/"Desktop/Soma.exe").is_file() and keep.read_text() == "Keep"
    assert (upgrade/"Desktop/.local/language.txt").read_text() == "ru"
    run(upgrade, "--uninstall", extract=False)
    assert not (upgrade/"Soma.exe").exists() and keep.read_text() == "Keep"
    print("Upgrade and uninstall from the earlier installer, edited managed file still blocked OK")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
