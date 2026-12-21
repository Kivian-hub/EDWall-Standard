"""Private Chromium window for the local Windows editors."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys

from src.i18n import tr


def launch_browser(url, home, capture=False):
    candidates = ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")
    browser = next((exe for name in candidates for folder in ("ProgramFiles", "ProgramFiles(x86)")
                    if (exe := Path(os.environ.get(folder, "C:/Program Files")) / name).is_file()), None)
    if not browser:
        raise OSError(tr('The editor requires Google Chrome or Microsoft Edge.'))
    profile = home / "browser"
    downloads = home / "exports"
    downloads.mkdir(exist_ok=True)
    prefs = profile / "Default/Preferences"
    if not prefs.exists():
        prefs.parent.mkdir(parents=True, exist_ok=True)
        prefs.write_text(json.dumps({"download": {"default_directory": str(downloads),
                                                  "prompt_for_download": False}}), "utf-8")
    args = [browser, f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--no-proxy-server", "--disable-component-update",
            "--disable-sync", "--disable-breakpad", "--disable-crash-reporter",
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
    env = os.environ.copy()
    keys = ("TEMP", "TMP", "TMPDIR")
    if capture:
        keys += ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME")
    for name in keys:
        env[name] = str(home)
    # External Windows programs must not inherit PyInstaller's private DLL directory.
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        if capture:
            with (home / "page.html").open("wb") as output:
                subprocess.run([*args, "--headless=new", "--dump-dom", "--virtual-time-budget=3000", url],
                               env=env, cwd=home, stdout=output, stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=40)
        else:
            # Keep Windows account folders available to the browser. The
            # dedicated user-data-dir isolates the editor's browser state.
            return subprocess.Popen([*args, "--disable-gpu", "--new-window", url], env=env, cwd=home)
    finally:
        if getattr(sys, "frozen", False):
            ctypes.windll.kernel32.SetDllDirectoryW(str(sys._MEIPASS))
