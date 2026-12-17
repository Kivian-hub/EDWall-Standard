"""Launch the frozen browser against an isolated copy of the verified library."""

import shutil
import sys
import tempfile
from pathlib import Path

from src.adapters.library import LIBRARY, ROOT, fingerprint
from src.i18n import save_language
from tests.integration.exe_06 import launch


def run(build):
    qa = ROOT / ".local/qa/10"
    qa.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=qa, prefix="exe-"))
    temp = base / "tmp"
    temp.mkdir(parents=True)
    copy = base / "Soma"
    shutil.copytree(build, copy)
    home = copy / ".local"
    target = home / "library" / LIBRARY.name
    target.parent.mkdir(parents=True)
    shutil.copyfile(LIBRARY, target)
    print(base, flush=True)
    for code, title in (("en", "Центробежный насос · Tag — Library Soma"),
                        ("ru", "Центробежный насос · Тег — Библиотека Soma")):
        save_language(home, code)
        launch(copy / "Soma.exe", title, temp, "--library")
    if fingerprint(LIBRARY) != fingerprint(target):
        raise RuntimeError("Library contents changed")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
