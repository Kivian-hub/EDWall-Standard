"""Launch the frozen browser against an isolated copy of the verified library."""

import shutil
import sys
import tempfile
from pathlib import Path

from src.adapters.library import LIBRARY, ROOT, fingerprint
from tests.integration.exe_06 import launch


def run(build):
    qa = ROOT / ".local/qa/10"
    qa.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=qa, prefix="exe-")) / ".local"
    temp = base / "tmp"
    temp.mkdir(parents=True)
    copy = base / "desktop-10" / "Soma"
    shutil.copytree(build, copy)
    target = base / "library" / LIBRARY.name
    target.parent.mkdir()
    shutil.copyfile(LIBRARY, target)
    print(base, flush=True)
    for _ in range(2):
        launch(copy / "Soma.exe", "Центробежный насос · Тег — Библиотека Soma", temp, "--library")
    if fingerprint(LIBRARY) != fingerprint(target):
        raise RuntimeError("Library contents changed")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
