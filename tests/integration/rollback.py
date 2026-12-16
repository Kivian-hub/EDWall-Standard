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


def previous_preview(archive, prior):
    from tests.integration.candidate import inspect
    from tests.integration.synapse_lab import generate
    from tests.integration.server import compare
    from src.exchange.contract import EXTENDED
    from src.i18n import save_language, preference
    root = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Rollback-"))
    for name, path in (("current", archive), ("prior", prior)):
        inspect(path)
        with zipfile.ZipFile(path) as book:
            book.extractall(root / name)
    incoming = root / "current/Soma"
    previous = root / "prior/Soma"
    store, project, expected = generate(root / "fixture")
    home = incoming / ".local"
    target = ProjectStore(home / "projects")
    transfer(store.path(project.id), target)
    save_language(home, "ru")
    (home / "standard-editor").mkdir()
    marker = home / "standard-editor" / "fixture.txt"
    marker.write_text("Before upgrade", "utf8")
    backup = root / "backup"
    shutil.copytree(home, backup)
    temp = root / "tmp"
    temp.mkdir()
    title = project.name + " — Soma"
    launch(incoming / "Soma.exe", title, temp)
    with target.edit_standard(target.open(project.id)) as model:
        model.definitions["template/Alternate"]["RegularExpression"] = "ALT-[0-9]{6}"
    save_language(home, "en")
    marker.write_text("After upgrade", "utf8")
    restored = previous / ".local"
    shutil.copytree(backup, restored)
    launch(previous / "Soma.exe", title, temp)
    old = ProjectStore(restored / "projects")
    compare(store.path(project.id), old.path(project.id))
    assert preference(restored) == "ru" and preference(home) == "en"
    assert (restored / "standard-editor/fixture.txt").read_text("utf8") == "Before upgrade"
    assert old.read_standard(project.id).encode() != target.read_standard(project.id).encode()
    for rev, rows in expected.items():
        assert package(old, project.id, rev, "Synapse", EXTENDED) == rows
    print("Previous preview restored, preferences, workspace marker, R1 and R2 OK", root)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        previous_preview(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        run(Path(sys.argv[1]))
