"""Build a separate onedir Windows server from a clean local revision."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from candidate import git, ROOT, local_reference

VERSION = "1.3.0-rc.1"


def main():
    if git("status", "--porcelain") or sys.platform != "win32":
        raise SystemExit("Clean Windows checkout required")
    revision = git("rev-parse", "HEAD").decode().strip()
    out = ROOT / "artifacts/server" / revision[:10]
    with tempfile.TemporaryDirectory(dir=ROOT / ".local/tmp", prefix="server-") as directory:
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
        cmd = [sys.executable, "-B", "-m", "PyInstaller", "--onedir", "--console",
               "--name", "SomaServer", "--noupx", "--log-level", "WARN",
               "--add-data", "schemas/exchange/1.0.0/schema.json;schemas/exchange/1.0.0"]
        for file in ("index.html", "style.css", "app.js", "studio.js", "forms.js", "registers.js", "dependencies.js", "relationships.js", "discovery.js", "management.js", "search.js"):
            cmd.extend(["--add-data", "src/server/" + file + ";src/server"])
        cmd.extend(["--add-data", "schemas/units/1.0.0/schema.json;schemas/units/1.0.0"])
        local_reference(cmd, src)
        subprocess.run(cmd + ["soma_server.py"], cwd=src, env=env, check=True)
        folder = src / "dist/SomaServer"
        shutil.copyfile(src / "docs/STANDARD.md", folder / "README.md")
        (folder / "VERSION.txt").write_text(VERSION + "\n" + revision + "\n", "ascii")
        out.mkdir(parents=True, exist_ok=True)
        path = Path(shutil.make_archive(str(out / f"SomaServer-{VERSION}-win64"),
                                        "zip", folder.parent, folder.name))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        (out / "SHA256SUMS.txt").write_text(digest + "  " + path.name + "\n", "ascii")
        print(path, digest)


if __name__ == "__main__":
    main()
