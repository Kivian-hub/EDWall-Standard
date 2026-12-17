"""Launch a copy of the packaged Windows application with no Python on PATH."""

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from src.adapters.projects import ProjectStore
from src.i18n import save_language

ROOT = Path(__file__).resolve().parents[2]


def launch(exe, title, temp, *args):
    user = ctypes.WinDLL("user32", use_last_error=True)
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR")}
    env.update(PATH=os.environ["SYSTEMROOT"] + r"\System32",
               TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    start = subprocess.STARTUPINFO()
    start.dwFlags = subprocess.STARTF_USESHOWWINDOW
    start.wShowWindow = subprocess.SW_HIDE
    process = subprocess.Popen([exe, *args], cwd=temp, env=env, startupinfo=start)
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def inspect(hwnd, data):
        pid = wintypes.DWORD()
        handle = wintypes.HWND(hwnd)
        user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
        if pid.value == process.pid:
            text = ctypes.create_unicode_buffer(512)
            user.GetWindowTextW(handle, text, len(text))
            if text.value == title:
                found.append(handle)
        return True

    try:
        deadline = time.monotonic() + 30
        while not found and process.poll() is None and time.monotonic() < deadline:
            user.EnumWindows(inspect, 0)
            time.sleep(0.1)
        if not found or not user.PostMessageW(found[0], 0x0010, 0, 0):  # WM_CLOSE
            raise RuntimeError(f"Window missing or inaccessible: {title}, exit={process.poll()}")
        if process.wait(timeout=10) != 0:
            raise RuntimeError(f"Unexpected exit: {process.returncode}")
        print(title, "OK")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def run(source):
    qa = ROOT / ".local" / "qa" / "06"
    qa.mkdir(exist_ok=True, parents=True)
    base = Path(tempfile.mkdtemp(dir=qa, prefix="packaged-"))
    copy = base / "Soma"
    shutil.copytree(source, copy)
    exe = copy / "Soma.exe"
    home = copy / ".local"
    temp = base / "tmp"
    temp.mkdir()
    print(exe, flush=True)
    launch(exe, "New project — Soma", temp)
    save_language(home, "ru")
    launch(exe, "Новый проект — Soma", temp)
    store = ProjectStore(home / "projects")
    first = store.create("Условная станция", "001")
    second = store.create("Условный цех", "002")
    launch(exe, "Условный цех — Soma", temp)
    if store.catalog() != ([second, first], []):
        raise RuntimeError("Unexpected data after restart")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
