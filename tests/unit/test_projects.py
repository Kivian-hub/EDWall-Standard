"""Storage checks for the local editor, including a real interrupted transaction."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

from src.adapters.projects import ProjectError, ProjectStore

ROOT = Path(__file__).resolve().parents[2]


class StorageTests(unittest.TestCase):
    def setUp(self):
        qa = ROOT / ".local" / "qa" / "06"
        qa.mkdir(parents=True, exist_ok=True)
        directory = tempfile.TemporaryDirectory(dir=qa)
        self.addCleanup(directory.cleanup)
        self.store = ProjectStore(Path(directory.name) / "Проекты № 1")

    def test_two_projects_and_stale_writer(self):
        a = self.store.create("Станция", "001", "А\nБ")
        b = self.store.create("Станция", "002", "В")
        self.assertNotEqual(a.id, b.id)
        stale = self.store.open(a.id)
        changed = self.store.save(a, "Станция 1", "001", "декабрь")
        with self.assertRaises(ProjectError):
            self.store.save(stale, "Лишнее изменение", "1", "")
        self.assertEqual(self.store.open(b.id), b)
        self.assertEqual(self.store.open(a.id), changed)
        self.assertEqual(changed.id, a.id)
        self.assertEqual(changed.generation, 2)
        self.assertEqual(len(list(self.store.folder.iterdir())), 2)

    def test_no_invalid_or_partial_project(self):
        with self.assertRaises(ProjectError):
            self.store.create("  ")
        self.assertEqual(list(self.store.folder.iterdir()), [])
        good = self.store.create("Учебный проект")
        with self.assertRaises(ProjectError):
            self.store.save(good, " ", "", "")
        broken = self.store.path("a" * 32)
        broken.write_bytes(b"Not a database")
        (self.store.folder / "interrupted.soma.pending").write_bytes(b"")
        rows, issues = self.store.catalog()
        self.assertEqual(rows, [good])
        self.assertEqual(len(issues), 1)
        self.assertEqual(broken.read_bytes(), b"Not a database")
        with self.assertRaises(sqlite3.OperationalError):
            self.store.open("b" * 32)
        self.assertFalse(self.store.path("b" * 32).exists())

    def test_concurrent_writer_waits(self):
        project = self.store.create("Станция", "001")
        started, release = threading.Event(), threading.Event()

        def hold():
            with closing(sqlite3.connect(self.store.path(project.id), isolation_level=None)) as db:
                db.execute("BEGIN IMMEDIATE")
                started.set()
                release.wait(20)
                db.execute("COMMIT")

        writer = threading.Thread(target=hold)
        writer.start()
        self.addCleanup(writer.join)
        self.addCleanup(release.set)
        self.assertTrue(started.wait(10))
        timer = threading.Timer(2.0, release.set)
        timer.start()
        self.addCleanup(timer.cancel)
        updated = self.store.save(project, "Станция", "001", "После ожидания")
        self.assertEqual(updated.generation, 2)
        self.assertEqual(self.store.open(project.id), updated)

    def test_interrupted_commit(self):
        original = self.store.create("Станция", "001")
        latest = self.store.save(original, "Станция", "001", "Проверено")
        other = self.store.create("Цех", "002")
        child = subprocess.run([sys.executable, "-B", "-m", "tests.unit.test_projects",
                                str(self.store.folder), latest.id], cwd=ROOT, timeout=20)
        self.assertEqual(child.returncode, 91)
        path = self.store.path(latest.id)
        self.assertTrue(Path(str(path) + "-journal").is_file())
        reopened = ProjectStore(self.store.folder)
        self.assertEqual(reopened.open(latest.id), latest)
        self.assertEqual(reopened.open(other.id), other)
        db = sqlite3.connect(path)
        try:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(db.execute("SELECT code,description,generation FROM project").fetchall(),
                             [("001", "Проверено", 2)])
        finally:
            db.close()
        retry = reopened.save(latest, latest.name, latest.code, "После сбоя")
        self.assertEqual(reopened.open(latest.id), retry)


def interrupt(folder, key):
    # Install the fault only in this child. The production path has no crash switch.
    from unittest.mock import patch
    from src.adapters import projects
    store = ProjectStore(folder)
    before = store.open(key)
    real_connect = sqlite3.connect

    def traced_connection(*args, **kwargs):
        db = real_connect(*args, **kwargs)
        db.execute("PRAGMA cache_size=2")
        db.set_trace_callback(lambda sql: os._exit(91) if sql == "COMMIT" else None)
        return db

    with patch.object(projects.sqlite3, "connect", traced_connection):
        store.save(before, "Прервано", "999", "я" * 19000)
    raise RuntimeError("Expected to interrupt COMMIT")


if __name__ == "__main__":
    interrupt(*sys.argv[1:])
