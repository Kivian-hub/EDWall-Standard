"""DEMO-02 class identities across process boundaries and independent SQLite reads."""

import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from src.adapters.projects import ProjectStore
from src.model.classes import ClassError, Origin
from tests.fixtures.demo_package import DEMO

ROOT = Path(__file__).resolve().parents[2]


def create(store):
    project = store.create(DEMO["name"], DEMO["id"])
    with store.edit_classes(project) as edit:
        classes = {key: edit.add(**values, origin=Origin("BASE", "1.0", key))
                   for key, values in DEMO["classes"].items()}
        relation = DEMO["relations"][0]
        edit.install(classes[relation["position"]].id, classes[relation["installedEquipment"]].id,
                     Origin("PROJECT", "R1", "LINK"))


def rename(store, key):
    project = store.open(key)
    original = store.read_classes(key)
    link, = original.installations
    try:
        with store.edit_classes(project) as edit:
            edit.rename(link.equipment_id, "Не сохранять", "Инженер", "Испытание отката")
            edit.add("tag", "PUMP", "Повтор", Origin("ORG", "2", "DUPLICATE"))
    except ClassError as error:
        assert "T-PUMP" in str(error)
        print(error)
    else:
        raise AssertionError("Duplicate accepted")
    assert store.open(key) == project and store.read_classes(key) == original
    with store.edit_classes(project) as edit:
        edit.rename(link.tag_id, "Насос оборотной воды", "Учебный инженер", "Назначение позиции")


def inspect(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT count(*) FROM class_record").fetchone() == (5,)
        assert db.execute("SELECT count(*) FROM installation").fetchone() == (1,)
        row, = db.execute("""
            SELECT t.id,e.id,i.id,t.role,t.code,t.record_id,t.original_name,t.source,t.version,
                   e.role,e.code,e.record_id,e.original_name,e.source,e.version,
                   i.source,i.version,i.record_id
            FROM installation i JOIN class_record t ON i.tag_id=t.id
                                JOIN class_record e ON i.equipment_id=e.id
        """).fetchall()
        assert len(set(row[:3])) == 3
        assert row[3:] == ("tag", "PUMP", "T-PUMP", "Центробежный насос", "BASE", "1.0",
                           "equipment", "PUMP", "E-PUMP", "Насосный агрегат", "BASE", "1.0",
                           "PROJECT", "R1", "LINK")
        changes = db.execute("SELECT class_id,name,author,reason FROM class_name_change").fetchall()
        return row, changes


def run(build=None):
    parent = ROOT / ".local" / "qa" / "07"
    parent.mkdir(exist_ok=True, parents=True)
    qa = Path(tempfile.mkdtemp(dir=parent, prefix="identity-"))
    folder = qa / ".local" / "projects"
    command = [sys.executable, "-B", "-m", "tests.integration.identity_07"]
    subprocess.run([*command, "create", str(folder)], cwd=ROOT, check=True, timeout=20)
    store = ProjectStore(folder)
    project, = store.catalog()[0]
    path = store.path(project.id)
    before, changes = inspect(path)
    assert not changes and project.generation == 2
    subprocess.run([*command, "rename", str(folder), project.id], cwd=ROOT, check=True, timeout=20)
    after, changes = inspect(path)
    assert before == after
    assert changes == [(before[0], "Насос оборотной воды", "Учебный инженер", "Назначение позиции")]
    assert store.open(project.id).generation == 3
    data = store.read_classes(project.id)
    by_id = {r.id: r for r in data.classes}
    assert by_id[before[0]].name == "Насос оборотной воды"
    assert by_id[before[1]].name == "Насосный агрегат"
    if build:
        from tests.integration.exe_06 import launch
        copy = qa / ".local" / "desktop-07" / "Soma"
        shutil.copytree(build, copy)
        launch(copy / "Soma.exe", "Учебная насосная станция — Soma", qa)
        assert inspect(path) == (after, changes)
    print(path)
    print("T-PUMP", before[0], "-> E-PUMP", before[1], "LINK", before[2])
    print("5 classes, 1 installation, 1 rename, rollback and SQLite checks OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    if len(sys.argv) == 3 and sys.argv[1] == "create":
        create(ProjectStore(sys.argv[2]))
    elif len(sys.argv) == 4 and sys.argv[1] == "rename":
        rename(ProjectStore(sys.argv[2]), sys.argv[3])
    else:
        run(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else None)
