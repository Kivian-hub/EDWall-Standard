"""Package the Windows development build without touching previous builds."""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"


def main():
    if sys.platform != "win32":
        raise SystemExit("Windows is required for Soma.exe")
    build = LOCAL / "build" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    build.mkdir(parents=True)
    dist = LOCAL / "desktop-rc"
    if dist.exists():
        dist = LOCAL / f"desktop-rc-{build.name}"
    dist.mkdir()
    for key, folder in {
        "TEMP": "tmp", "TMP": "tmp", "TMPDIR": "tmp",
        "PYINSTALLER_CONFIG_DIR": "cache", "XDG_CACHE_HOME": "cache",
        "PYTHONUSERBASE": "user", "APPDATA": "appdata", "LOCALAPPDATA": "localappdata",
    }.items():
        path = build / folder
        path.mkdir(exist_ok=True)
        os.environ[key] = str(path)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication
    from src.ui.appearance import mark
    from src.server.http import ASSETS

    app = QApplication([])
    icon = build / "Soma.ico"
    if not mark(256).save(str(icon), "ICO"):
        raise SystemExit("Could not write application icon")
    app.quit()
    subprocess.run([
        sys.executable, "-B", "-m", "PyInstaller", "--onedir", "--windowed",
        "--name", "Soma", "--icon", str(icon), "--distpath", str(dist),
        "--specpath", str(build), "--workpath", str(build / "work"),
        *(arg for version in ("1.0.0", "1.1.0", "2.0.0")
          for arg in ("--add-data", str(ROOT / "schemas/exchange" / version / "schema.json")
                      + ";schemas/exchange/" + version)),
        *(arg for asset, _ in ASSETS.values() for arg in ("--add-data", str(ROOT / "src/server" / asset)+";src/server")),
        "--add-data", str(ROOT / "schemas/units/1.0.0/schema.json") + ";schemas/units/1.0.0",
        *sys.argv[1:], "--paths", str(ROOT), "--noupx", "--log-level", "WARN", str(ROOT / "soma.py"),
    ], cwd=ROOT, check=True)
    print(dist / "Soma" / "Soma.exe")


if __name__ == "__main__":
    main()
