"""Open the packaged program twice with a private headless Chrome profile."""
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from src.adapters.projects import ProjectStore
from tests.unit.test_server import request


def check(exe, manifest=None):
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    entry = (manifest or exe.parent / "SHA256SUMS.txt").read_text().split()
    assert entry == [digest, exe.name]
    base = Path(__file__).resolve().parents[2] / ".local/tmp"
    home = Path(tempfile.mkdtemp(dir=base, prefix="launch-"))
    print(home, flush=True)
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "ProgramFiles", "ProgramFiles(x86)")}
    env["PATH"] = env["SYSTEMROOT"] + "/System32"
    for k in ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        env[k] = str(home)
    key = None
    for index in range(2):
        if index:
            (home / "language.txt").write_text("ru", encoding="ascii")
        address, page = home / "address.txt", home / "page.html"
        address.unlink(missing_ok=True)
        page.unlink(missing_ok=True)
        with subprocess.Popen([exe, "--test-demo", home], cwd=home, env=env) as proc:
            until = time.monotonic() + 45
            while proc.poll() is None and time.monotonic() < until:
                if page.is_file() and page.stat().st_size:
                    break
                time.sleep(0.1)
            if (home / "error.txt").exists():
                raise AssertionError((home / "error.txt").read_text("utf-8"))
            assert page.exists() and page.stat().st_size, proc.poll()
            dom = page.read_text("utf-8")
            if not index:
                assert 'lang="en"' in dom and "Read only · 2009 classes" in dom
                assert "New model" in dom and "Matrix" in dom and "Use entire standard" in dom
            else:
                assert 'lang="ru"' in dom and "Только чтение · 2009 классов" in dom
                assert "Новая модель" in dom and "Матрица" in dom and "Использовать весь стандарт" in dom
            assert "Условная станция · R1" in dom and "CFIHOS-30000521" in dom
            assert "Центробежный насос" in dom
            assert 'id="rail"' in dom and 'id="viewFile"' in dom and 'data-do="tab"' in dom
            port = int(address.read_text().split(":")[-1])
            request(port, "wrong", "list", 403)
            db = ProjectStore(home / "demo/projects")
            project, = db.catalog()[0]
            assert key is None or project.id == key
            key = project.id
            assert proc.wait(timeout=25) == 0
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.connect()
        except ConnectionRefusedError:
            pass
        else:
            raise AssertionError("Listener survived exit")
        finally:
            conn.close()
        print(index + 1, "EXE + Chrome DOM, authentication, project, shutdown OK", flush=True)
    prefs = json.loads((home / "browser/Default/Preferences").read_text("utf-8"))
    assert Path(prefs["download"]["default_directory"]) == home / "exports"


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else None)
