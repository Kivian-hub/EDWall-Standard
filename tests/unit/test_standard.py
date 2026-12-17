import tempfile
import unittest
from pathlib import Path

from src.adapters.projects import ProjectStore, ProjectError
from src.model.standard import Attribute, Standard


class StandardTest(unittest.TestCase):
    def test_exact_codes(self):
        code = Attribute("D", "Код", "Исполнение", kind="list", values={"001": "Основное"})
        code.check("001")
        for invalid in ("1", "001 ", 1):
            with self.assertRaises(ValueError):
                code.check(invalid)

    def test_decimal(self):
        flow = Attribute("F", "Расход", "Подача", kind="decimal", quantity="Расход",
                         unit="м³/ч", low="0", high="0.1")
        flow.check("0,1")
        flow.check("0")
        for invalid in ("0.100000000000000001", "NaN", "-1", "Infinity"):
            with self.assertRaises(ValueError):
                flow.check(invalid)

    def test_preview_without_mutation(self):
        model = Standard()
        k = model.save_attribute(Attribute("X", "Имя", "Описание"))
        stage = model.add_term("stages", "РД")
        key = "/".join(("A", k, stage))
        initial = model.encode()
        self.assertEqual(model.preview([key, key], "undetermined", "Разбор"), ([key], []))
        self.assertEqual(model.encode(), initial)
        model.decide(key, "undetermined", "Разбор")
        self.assertEqual(model.preview([key], "notApplicable", "Решение"), ([], [key]))

    def test_corporate_layer(self):
        from dataclasses import replace
        from types import SimpleNamespace
        base = Standard()
        key = base.save_attribute(Attribute("FLOW", "Расход", "Подача", kind="decimal",
                                           quantity="Расход", unit="м³/ч", low="0", high="150"))
        model = Standard()
        model.inherit(SimpleNamespace(id="demo", generation=1, name="Основа"), base)
        model.override(key, "corporate", replace(model.attributes[key], high="120"), "Норма компании", "Корп")
        self.assertEqual(model.attributes[key].high, "120")
        model.override(key, "customer", replace(model.attributes[key], high="110"), "Требование заказчика")
        model.override(key, "project", replace(model.attributes[key], high="100"), "Лимит линии")
        self.assertEqual(model.attributes[key].high, "100")
        for level, expected in (("project", "110"), ("customer", "120"), ("corporate", "150")):
            model.override(key, level, None, "")
            self.assertEqual(model.attributes[key].high, expected)

    def test_transaction(self):
        folder = Path(__file__).resolve().parents[2] / ".local/tmp"
        folder.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            store = ProjectStore(temp)
            project = store.create("Учебный")
            before = store.path(project.id).read_bytes()
            with store.edit_standard(project):
                pass
            self.assertEqual(store.path(project.id).read_bytes(), before)
            with store.edit_classes(project) as writer:
                pump = writer.create("tag", "P", "Насос")
            with self.assertRaises(ProjectError), store.edit_standard(project):
                self.fail("stale write")
            with store.edit_standard(store.open(project.id)) as model:
                k = model.save_attribute(Attribute("X", "Имя", "Описание"))
                stage = model.add_term("stages", "РД")
                model.decide("/".join((pump.id, k, stage)), "undetermined", "Разбор")
            current = store.open(project.id)
            with self.assertRaises(ProjectError), store.edit_classes(current) as writer:
                writer.retire(pump.id)
            self.assertEqual(store.open(project.id), current)
            self.assertEqual(store.read_classes(project.id).classes, (pump,))
