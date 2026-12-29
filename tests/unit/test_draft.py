"""Synthetic class edits, transaction and compatibility checks."""

import sqlite3
import tempfile
import unittest
from src.i18n import using_language
from contextlib import closing
from pathlib import Path

from src.adapters.projects import ProjectStore, ProjectError
from src.model.classes import ClassError, Origin


class DraftTests(unittest.TestCase):
    def setUp(self):
        qa = Path(__file__).resolve().parents[2] / ".local/qa/11"
        qa.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=qa)
        self.addCleanup(folder.cleanup)
        self.store = ProjectStore(folder.name)
        p = self.store.create("Условная станция")
        with self.store.edit_classes(p) as edit:
            self.base = edit.add("tag", "BASE", "Основа", Origin("BASE", "1", "B"))
        self.p = self.store.open(p.id)

    def populate(self):
        with self.store.edit_classes(self.p) as edit:
            self.tag = edit.create("tag", "T", "Позиция", self.base.id)
            self.child = edit.create("tag", "CHILD", "Резерв", self.tag.id)
            self.unit = edit.create("equipment", "E", "Насос")
            self.doc = edit.create("document", "001", "Паспорт")
            self.link = edit.connect(self.tag.id, self.unit.id)
        self.p = self.store.open(self.p.id)

    @using_language("ru")
    def test_links_and_dependency_details(self):
        self.populate()
        for operation, message in (
            (lambda w: w.set_parent(self.tag.id, self.child.id), "Цикл.*T.*CHILD.*T"),
            (lambda w: w.set_parent(self.unit.id, self.doc.id), "роль"),
            (lambda w: w.retire(self.tag.id), "CHILD.*E"),
            (lambda w: w.retire(self.unit.id), "Позиция"),
            (lambda w: w.connect(self.tag.id, self.doc.id), "001.*Документ.*Оборудование"),
            (lambda w: w.retire(self.base.id), "исходн"),
        ):
            with self.assertRaisesRegex(ClassError, message):
                with self.store.edit_classes(self.p) as edit:
                    operation(edit)
        self.assertEqual(self.store.open(self.p.id), self.p)
        data = self.store.read_classes(self.p.id)
        self.assertEqual(dict(data.parents)[self.tag.id], self.base.id)
        self.assertEqual(data.installations, (self.link,))

    def test_cancel_restore_and_history(self):
        self.populate()
        with self.store.edit_classes(self.p) as edit:
            edit.disconnect(self.link.id)
            edit.set_parent(self.child.id, None)
            edit.retire(self.tag.id)
        with self.assertRaises(ProjectError):
            with self.store.edit_classes(self.p):
                pass
        store = ProjectStore(self.store.folder)
        data = store.read_classes(self.p.id)
        self.assertEqual((data.installations, data.parents), ((), ()))
        self.assertNotIn(self.tag, data.classes)
        self.assertIn(self.doc, data.classes)
        with self.assertRaises(ClassError):
            with store.edit_classes(store.open(self.p.id)) as edit:
                edit.connect(self.tag.id, self.unit.id)
        with closing(sqlite3.connect(store.path(self.p.id))) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT count(*) FROM class_event WHERE action='disconnect'").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT code FROM class_record WHERE retired=1").fetchone(), ("T",))

    def test_upgrade_rollback(self):
        with self.assertRaises(ClassError):
            with self.store.edit_classes(self.p) as edit:
                edit.create("document", "D", "Паспорт", self.base.id)
        with closing(sqlite3.connect(self.store.path(self.p.id))) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (2,))
        self.assertEqual(self.store.read_classes(self.p.id).classes, (self.base,))
