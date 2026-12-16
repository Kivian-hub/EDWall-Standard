"""Reproducible input tree for a standalone Windows launcher."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from candidate import git, ROOT, local_reference

VERSION = "1.0.0-preview.19"


def prepare():
    sys.path.insert(0, str(Path.cwd()))
    from PySide6.QtWidgets import QApplication
    from src.ui.appearance import mark
    from src.adapters.projects import ProjectStore
    from tests.fixtures.publication import station
    from tests.unit.test_publication import publish
    app = QApplication([])
    if not mark(256).save("Soma.ico", "ICO"):
        raise RuntimeError("Cannot prepare icon")
    app.quit()
    store = ProjectStore("seed")
    publish(store, station(store))


def main():
    if sys.platform != "win32" or git("status", "--porcelain"):
        raise SystemExit("Clean Windows checkout required")
    revision = git("rev-parse", "HEAD").decode().strip()
    out = ROOT / "artifacts/start" / revision[:10]
    with tempfile.TemporaryDirectory(dir=ROOT / ".local/tmp", prefix="launcher-") as directory:
        src = Path(directory)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", revision))) as archive:
            archive.extractall(src)
        env = os.environ.copy()
        for key in ("TEMP", "TMP", "TMPDIR", "PYINSTALLER_CONFIG_DIR", "XDG_CACHE_HOME",
                    "PYTHONUSERBASE", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
            path = src / "build" / key
            path.mkdir(parents=True)
            env[key] = str(path)
        env.pop("PYTHONPATH", None)
        subprocess.run([sys.executable, "-B", "tools/build_start.py", "--seed"],
                       cwd=src, env=env, check=True)
        cmd = [sys.executable, "-B", "-m", "PyInstaller", "--onefile", "--windowed",
               "--runtime-tmpdir", str(ROOT / ".local/tmp"), "--name", "SomaStart",
               "--icon", "Soma.ico", "--noupx", "--log-level", "WARN",
               "--add-data", "Soma.ico;.", "--add-data", "seed;seed",
               "--add-data", "schemas/exchange/1.0.0/schema.json;schemas/exchange/1.0.0"]
        for file in ("index.html", "style.css", "app.js", "studio.js", "forms.js", "registers.js", "dependencies.js", "discovery.js", "management.js", "search.js"):
            cmd.extend(["--add-data", "src/server/" + file + ";src/server"])
        local_reference(cmd, src)
        subprocess.run(cmd + ["soma_start.py"], cwd=src, env=env, check=True)
        out.mkdir(parents=True)
        exe = out / "SomaStart.exe"
        (src / "dist" / exe.name).rename(exe)
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        (out / "SHA256SUMS.txt").write_text(digest + "  " + exe.name + "\n", "ascii")
        (out / "VERSION.txt").write_text(VERSION + "\n" + revision + "\n", "ascii")
        (out / "README.md").write_bytes((src / "docs/START.md").read_bytes())
        print(exe, digest)


if __name__ == "__main__":
    if sys.argv[1:] == ["--seed"]:
        prepare()
    else:
        main()
