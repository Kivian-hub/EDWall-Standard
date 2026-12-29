"""Class identity and provenance in isolated, synthetic Soma projects."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.adapters.projects import ProjectError, ProjectStore
from src.i18n import using_language
from src.model.classes import ClassError, Origin
from tests.fixtures.demo_package import DEMO

ROOT = Path(__file__).resolve().parents[2]


class ClassTests(unittest.TestCase):
    def setUp(self):
        qa = ROOT / ".local" / "qa" / "07"
        qa.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=qa)
        self.addCleanup(folder.cleanup)
        self.store = ProjectStore(folder.name)
        self.first = self.store.create(DEMO["name"], "001", "Условный проект")
        self.path = self.store.path(self.first.id)

    def test_legacy_project_starts_empty_without_rewrite(self):
        original = self.path.read_bytes()
        data = self.store.read_classes(self.first.id)
        self.assertEqual((data.classes, data.installations), ((), ()))
        self.assertEqual(self.path.read_bytes(), original)

    def test_equal_codes_are_separate_and_need_an_explicit_link(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add(**DEMO["classes"]["T-PUMP"], origin=Origin("BASE", "1.0", "T-PUMP"))
            unit = edit.add(**DEMO["classes"]["E-PUMP"], origin=Origin("BASE", "1.0", "E-PUMP"))
        self.assertNotEqual(tag.id, unit.id)
        catalog = self.store.read_classes(self.first.id)
        self.assertCountEqual(catalog.classes, [tag, unit])
        self.assertEqual(catalog.installations, ())
        current = self.store.open(self.first.id)
        with self.store.edit_classes(current) as edit:
            link = edit.install(tag.id, unit.id, Origin("PROJECT", "R1", "LINK"))
        other = ProjectStore(self.path.parent)
        data = other.read_classes(self.first.id)
        self.assertEqual(data.installations, (link,))
        self.assertEqual((link.tag_id, link.equipment_id), (tag.id, unit.id))
        self.assertEqual(link.origin, Origin("PROJECT", "R1", "LINK"))
        self.assertEqual(other.open(self.first.id).generation, 3)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_duplicate_role_code_rolls_back_entire_batch_and_upgrade(self):
        with self.assertRaisesRegex(ValueError, "Functional position.*PUMP"):
            with self.store.edit_classes(self.first) as edit:
                edit.add("tag", "PUMP", "Насос", Origin("BASE", "1.0", "T-PUMP"))
                edit.add("tag", "PUMP", "Другое имя", Origin("ORG", "2.0", "X"))
        self.assertEqual(self.store.open(self.first.id), self.first)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertFalse(db.execute("SELECT name FROM sqlite_schema WHERE name='class_record'").fetchall())
        with self.store.edit_classes(self.first) as edit:
            edit.add("tag", "PUMP", "Насос", Origin("BASE", "1.0", "T-PUMP"))
        self.assertEqual(len(self.store.read_classes(self.first.id).classes), 1)

    def test_role_and_code_are_exact_and_origin_is_scoped(self):
        with self.store.edit_classes(self.first) as edit:
            for role, code, source in (("tag", "001", "BASE"), ("equipment", "001", "BASE"),
                                       ("document", "001", "BASE"), ("tag", "1", "ORG")):
                edit.add(role, code, "Имя", Origin(source, "1", "A"))
        current = self.store.open(self.first.id)
        with self.assertRaisesRegex(ValueError, "Functional position.*001"):
            with self.store.edit_classes(current) as edit:
                edit.add("tag", "002", "Имя", Origin("BASE", "1", "A"))
        data = self.store.read_classes(self.first.id)
        self.assertCountEqual([(r.role, r.code) for r in data.classes],
                              [("tag", "001"), ("equipment", "001"), ("document", "001"), ("tag", "1")])

    def test_duplicate_classes_and_links_show_business_codes_in_each_language(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.create("tag", "0007", "Position")
            unit = edit.create("equipment", "P-01", "Pump")
            second = edit.create("equipment", "P-02", "Pump")
            link = edit.connect(tag.id, unit.id)
        current = self.store.open(self.first.id)
        before = self.path.read_bytes()
        for lang, equipment, position, missing in (
                ("en", "Equipment", "Functional position", "Select a class"),
                ("ru", "Оборудование", "Функциональная позиция", "Выберите класс")):
            with using_language(lang):
                cases = [
                    (lambda w: w.create("equipment", "P-01", "Other"), [equipment, "P-01"]),
                    (lambda w: w.add("equipment", "P-03", "Other", unit.origin), [equipment, "P-01"]),
                    (lambda w: w.connect(tag.id, unit.id), ["0007", "P-01"]),
                    (lambda w: w.install(tag.id, second.id, link.origin), ["0007", "P-01"]),
                    (lambda w: w.connect(unit.id, tag.id), [position, "P-01"]),
                    (lambda w: w.connect("0" * 32, unit.id), [missing]),
                ]
                for operation, expected in cases:
                    with self.subTest(language=lang, expected=expected):
                        with self.assertRaises(ClassError) as error:
                            with self.store.edit_classes(current) as edit:
                                operation(edit)
                        message = str(error.exception)
                        for text in expected:
                            self.assertIn(text, message)
                        self.assertNotRegex(message, r"[0-9a-f]{32}|PROJECT|DRAFT|\bequipment\b|\btag\b")
                        self.assertEqual(before, self.path.read_bytes())

    def test_rejects_invalid_role_and_missing_provenance(self):
        for args in [("other", "X", "Класс", "BASE", "1", "A"),
                     ("tag", " ", "Класс", "BASE", "1", "A"),
                     ("tag", 1, "Класс", "BASE", "1", "A"),
                     ("tag", "X", "", "BASE", "1", "A"),
                     ("tag", "X", "Класс", "", "1", "A"),
                     ("tag", "X", "Класс", "BASE", "  ", "A"),
                     ("tag", "X", "Класс", "BASE", "1", "")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                with self.store.edit_classes(self.store.open(self.first.id)) as edit:
                    edit.add(*args[:3], Origin(*args[3:]))
        self.assertEqual(self.store.read_classes(self.first.id).classes, ())

    def test_link_checks_direction_project_and_uniqueness(self):
        other = self.store.create("Другой проект")
        with self.store.edit_classes(other) as edit:
            foreign = edit.add("equipment", "PUMP", "Агрегат", Origin("BASE", "1", "E"))
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add("tag", "PUMP", "Позиция", Origin("BASE", "1", "T"))
            unit = edit.add("equipment", "PUMP", "Агрегат", Origin("BASE", "1", "E"))
            doc = edit.add("document", "PASS", "Паспорт", Origin("BASE", "1", "D"))
            link = edit.install(tag.id, unit.id, Origin("PROJECT", "R1", "LINK"))
        for left, right in [(unit, tag), (tag, doc), (tag, tag), (tag, foreign), (tag, unit)]:
            with self.subTest(left=left.role, right=right.id), self.assertRaises(ValueError):
                with self.store.edit_classes(self.store.open(self.first.id)) as edit:
                    edit.install(left.id, right.id, Origin("PROJECT", "R1", "X"))
        self.assertEqual(self.store.read_classes(self.first.id).installations, (link,))
        self.assertEqual(self.store.read_classes(other.id).installations, ())

    def test_stale_project_cannot_overwrite_new_class_data(self):
        with self.store.edit_classes(self.first) as edit:
            edit.add("tag", "X", "Позиция", Origin("BASE", "1", "T"))
        with self.assertRaises(ProjectError):
            with self.store.edit_classes(self.first):
                self.fail("stale editor received write access")
        with self.assertRaises(ProjectError):
            self.store.save(self.first, "Старое окно", "", "")
        current = self.store.open(self.first.id)
        self.store.save(current, "Изменено", "001", "")
        self.assertEqual(self.store.read_classes(current.id).classes[0].code, "X")

    def test_rename_keeps_both_ends_and_original_names(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add("tag", "PUMP", "Насос", Origin("BASE", "1.0", "T-PUMP"))
            unit = edit.add("equipment", "PUMP", "Агрегат", Origin("BASE", "1.0", "E-PUMP"))
            link = edit.install(tag.id, unit.id, Origin("PROJECT", "R1", "LINK"))
        with self.store.edit_classes(self.store.open(self.first.id)) as edit:
            edit.rename(tag.id, "Позиция насоса", "Инженер А", "Уточнение назначения")
            edit.rename(unit.id, "Агрегат насоса", "Инженер Б", "Термин проекта")
        fresh = ProjectStore(self.path.parent).read_classes(self.first.id)
        self.assertEqual(fresh.installations, (link,))
        records = {r.id: r for r in fresh.classes}
        renamed = records[link.tag_id]
        self.assertEqual((renamed.name, renamed.original_name, renamed.origin, renamed.code, renamed.role),
                         ("Позиция насоса", "Насос", tag.origin, "PUMP", "tag"))
        self.assertEqual((renamed.change.author, renamed.change.reason), ("Инженер А", "Уточнение назначения"))
        self.assertEqual(records[link.equipment_id].name, "Агрегат насоса")
        self.assertEqual(records[link.equipment_id].origin, unit.origin)

    def test_unknown_or_unexplained_rename_leaves_no_partial_changes(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add("tag", "PUMP", "Насос", Origin("BASE", "1.0", "T-PUMP"))
        current = self.store.open(self.first.id)
        for key, name, author, reason in [("missing", "X", "А", "Б"), (tag.id, " ", "А", "Б"),
                                          (tag.id, "X", "", "Б"), (tag.id, "X", "А", "")]:
            with self.subTest(key=key, name=name), self.assertRaises(ValueError):
                with self.store.edit_classes(current) as edit:
                    edit.rename(tag.id, "Промежуточное имя", "И", "Проверка")
                    edit.rename(key, name, author, reason)
        self.assertEqual(self.store.open(current.id), current)
        self.assertEqual(self.store.read_classes(current.id).classes, (tag,))

    def test_empty_edit_preserves_compatibility_with_stage_06(self):
        original = self.path.read_bytes()
        with self.store.edit_classes(self.first):
            pass
        self.assertEqual(self.path.read_bytes(), original)

    def test_link_origin_must_identify_one_relation(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add("tag", "P", "Позиция", Origin("BASE", "1", "T"))
            a = edit.add("equipment", "A", "Первый", Origin("BASE", "1", "A"))
            b = edit.add("equipment", "B", "Второй", Origin("BASE", "1", "B"))
            original = edit.install(tag.id, a.id, Origin("PROJECT", "R1", "L"))
        with self.assertRaises(ClassError):
            with self.store.edit_classes(self.store.open(self.first.id)) as edit:
                edit.install(tag.id, b.id, Origin("PROJECT", "R1", "L"))
        self.assertEqual(self.store.read_classes(self.first.id).installations, (original,))

    def test_sql_guards_cannot_be_bypassed_by_direct_inserts(self):
        with self.store.edit_classes(self.first) as edit:
            tag = edit.add("tag", "P", "Позиция", Origin("BASE", "1", "T"))
            unit = edit.add("equipment", "P", "Агрегат", Origin("BASE", "1", "E"))
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO class_record VALUES('x','tag','P','X','ORG','1','X')")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("""INSERT INTO installation(id,tag_id,equipment_id,source,version,record_id)
                              VALUES('x',?,?,'PROJECT','R1','L')""", (unit.id, tag.id))
        self.assertEqual(self.store.read_classes(self.first.id).installations, ())
