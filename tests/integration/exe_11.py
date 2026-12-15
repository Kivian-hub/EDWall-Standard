"""Open a synthetic format 3 project in a separate copy of the packaged program."""

import shutil
import sys
import tempfile
from pathlib import Path

from src.adapters.projects import ProjectStore
from tests.integration.exe_06 import ROOT, launch


def run(source):
    qa = ROOT / ".local/qa/11"
    qa.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=qa, prefix="exe-")) / ".local"
    temp = base / "tmp"
    temp.mkdir(parents=True)
    copy = base / "desktop-11/Soma"
    shutil.copytree(source, copy)
    store = ProjectStore(base / "projects")
    project = store.create("Условная станция")
    with store.edit_classes(project) as edit:
        root = edit.create("tag", "P", "Насос")
        tag = edit.create("tag", "P-01", "Насос оборотной воды", root.id)
        unit = edit.create("equipment", "E-01", "Агрегат")
        edit.create("document", "001", "Паспорт")
        edit.connect(tag.id, unit.id)
    path = store.path(project.id)
    expected = path.read_bytes()
    for _ in range(2):
        launch(copy / "Soma.exe", "Условная станция — Soma", temp)
        if path.read_bytes() != expected:
            raise RuntimeError("Project changed on opening")
    print(base)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
