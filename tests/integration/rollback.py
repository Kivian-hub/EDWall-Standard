"""Recover a pre-upgrade copy and run both packaged versions independently."""
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

from src.adapters.backup import transfer
from src.adapters.projects import ProjectStore
from src.model.profiles import settings
from tests.fixtures.publication import station
from tests.integration.exe_06 import ROOT, launch
from tests.unit.test_publication import publish
from src.exchange.package import package


def run(archive):
    root = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Откат-"))
    old = root / ".local" / "desktop-32/Soma"
    shutil.copytree(ROOT / ".local/desktop-32/Soma", old)
    with zipfile.ZipFile(archive) as z:
        z.extractall(root)
    temp = root / "tmp"
    temp.mkdir()
    incoming = ProjectStore(root / "Soma/.local/projects")
    previous = ProjectStore(root / ".local/projects")
    backup = ProjectStore(root / "Архив")
    project = station(incoming)
    with incoming.edit_standard(project) as m:
        m.profiles["Synapse"] = settings({})
    project = publish(incoming, incoming.open(project.id))
    expected = package(incoming, project.id, "R1", "Synapse")
    assert transfer(incoming.path(project.id), backup) == project
    title = project.name + " — Soma"
    launch(root / "Soma/Soma.exe", title, temp)
    assert incoming.open(project.id) == project
    with incoming.edit_standard(project) as model:
        model.profiles["Synapse"] = settings({}, "ECMAScript", 2048)
    assert transfer(backup.path(project.id), previous) == project
    launch(old / "Soma.exe", title, temp)
    assert package(previous, project.id, "R1", "Synapse") == expected
    assert previous.open(project.id) == project != incoming.open(project.id)
    print("Rollback OK", root)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
