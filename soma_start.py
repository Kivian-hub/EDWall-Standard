"""Double-click entry point, with a private browser profile and no console."""
from src.i18n import tr, LANGUAGES, preference, save_language, select_language, language
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

from soma_server import local
from src.server.launch import ROLES, running

BASE = Path("D:/Soma/.local")
ASSETS = Path(__file__).resolve().parent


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
    for name in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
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
            subprocess.Popen([*args, "--app=" + url], env=env, cwd=home)
    finally:
        if getattr(sys, "frozen", False):
            ctypes.windll.kernel32.SetDllDirectoryW(str(ASSETS))


def main():
    temp = BASE / "tmp"
    temp.mkdir(parents=True, exist_ok=True)
    for name in ("TEMP", "TMP", "TMPDIR"):
        os.environ[name] = str(temp)
    ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    window.withdraw()
    window.title("Soma Server")
    window.iconbitmap(str(ASSETS / "Soma.ico"))
    window.resizable(False, False)
    window.configure(bg="white")
    capture = len(sys.argv) == 3 and sys.argv[1] == "--test-demo"
    try:
        if capture:
            home = local(sys.argv[2])
            if home.parent != temp or not home.name.startswith("launch-"):
                raise ValueError(tr('Use a separate temporary folder for testing.'))
        else:
            home = BASE / "SomaStart"
        home.mkdir(exist_ok=True)
        select_language(preference(home))
        demo = capture or len(sys.argv) == 1
        root = home / "demo" if demo else local(sys.argv[1])
        seed = next((ASSETS / "seed").glob("*.soma.sqlite")) if demo else None
        with running(root, seed, lambda: preference(home)) as (address, link):
            panel = tk.Frame(window, bg="white", padx=26, pady=22)
            panel.pack(fill="both")
            def label(text, size=10, color="#435571", weight="normal"):
                w = tk.Label(panel, text=text, bg="white", fg=color, font=("Segoe UI", size, weight))
                w.pack(anchor="w", pady=2)
                return w

            def show(role="editor"):
                try:
                    launch_browser(link(role), home, capture)
                except OSError as exc:
                    if capture:
                        raise
                    messagebox.showerror(tr('Soma · browser'), str(exc), parent=window)

            def button(title, action, primary=False):
                tk.Button(panel, text=title, command=action, width=32, cursor="hand2",
                          font=("Segoe UI", 11), relief="flat", pady=6, borderwidth=0,
                          fg="white" if primary else "#183a7a",
                          bg="#2454d6" if primary else "#edf3ff").pack(fill="x", pady=4)

            def change_language(code):
                save_language(home, code)
                select_language(code)
                render()

            def render():
                for child in panel.winfo_children():
                    child.destroy()
                menu = tk.Menu(window)
                settings = tk.Menu(menu, tearoff=False)
                menu.add_cascade(label=tr("Settings"), menu=settings)
                for code, title in LANGUAGES.items():
                    settings.add_command(label=("✓ " if language() == code else "    ") + title,
                                         command=lambda value=code: change_language(value))
                window.configure(menu=menu)
                label("Soma Server", 18, "#172844", "bold")
                label(tr('●  Server running'), 11, "#087755", "bold")
                label(address)
                if demo:
                    label(tr('CFIHOS · Local projects'), 11, "#172844", "bold")
                    for role, name in ROLES.items():
                        button(tr('Open · ') + tr(name), lambda r=role: show(r), role == "editor")
                else:
                    label(root.name, 11, "#172844", "bold")
                    button(tr('Open editor'), show, True)
                button(tr('Open export folder'), lambda: os.startfile(home / "exports"))
                label(tr('Closing this window stops the server.'))
                button(tr('Stop server'), window.destroy)
            render()
            if capture:
                (home / "address.txt").write_text(address, "ascii")
                show()
                window.after(4000, window.destroy)
            else:
                window.deiconify()
                window.after(100, show)
            window.mainloop()
    except Exception as exc:
        if capture:
            if 'home' in locals() and home.parent == temp and home.name.startswith("launch-"):
                (home / "error.txt").write_text(str(exc), "utf-8")
            sys.exit(1)
        messagebox.showerror(tr('Soma · startup error'), str(exc), parent=window)


if __name__ == "__main__":
    main()
