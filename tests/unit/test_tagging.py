"""Synthetic engineering data only."""
import json
import re
from dataclasses import replace
import sqlite3
import tempfile
import unittest
from src.i18n import using_language
from contextlib import closing
from pathlib import Path

from src.adapters.projects import ProjectError, ProjectStore
from src.model.standard import Attribute, Standard
from src.model.tagging import Block


def example(m):
    plant = m.save_attribute(Attribute("UNIT", "Установка", "Код", kind="asciiDigits",
                                       length="4", example="1140"))
    kind = m.save_attribute(Attribute("TYPE", "Тип", "Код", kind="fixedByClass"))
    seq = m.save_attribute(Attribute("SEQ", "Номер", "Номер", kind="asciiDigits",
                                     length="3", example="001"))
    dash = m.save_block(Block("Дефис", regex="-"))
    order = [m.save_block(Block("Установка", plant)), dash, m.save_block(Block("Тип", kind)),
             dash, m.save_block(Block("Номер", seq)), m.save_block(Block("Суффикс", regex="[A-Z]?"))]
    return m.save_rule("Оборудование установки", order), order


class Storage(unittest.TestCase):
    def test_sources(self):
        for args in [("", ""), ("X", "-"), (" ", ""), (None, "-")]:
            with self.assertRaises(ValueError):
                Block("Тест", *args)
        with self.assertRaises(ValueError):
            Standard().save_block(Block("Код", "absent"))

    def test_roundtrip(self):
        root = Path(__file__).resolve().parents[2] / ".local/tmp"
        root.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            store = ProjectStore(folder)
            p = store.create("Условный")
            with store.edit_standard(p) as m:
                rule, order = example(m)
            current = store.open(p.id)
            with closing(sqlite3.connect(store.path(p.id))) as db:
                body = json.loads(db.execute("SELECT body FROM standard").fetchone()[0])
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (5,))
            self.assertEqual(body["rules"][rule]["order"], order)
            self.assertEqual(len(body["blocks"]), 5)
            self.assertEqual(order[1], order[3])
            for b in body["blocks"].values():
                self.assertNotEqual(bool(b["attribute"]), bool(b["regex"]))
            with self.assertRaises(ProjectError):
                with store.edit_standard(current) as m:
                    m.rules[rule]["order"].append("missing")
            self.assertEqual(store.open(p.id), current)
            self.assertEqual(store.read_standard(p.id).rules[rule]["order"], order)


def setup_model(m, pump, motor):
    rule, order = example(m)
    for obj, code in ((pump, "UP"), (motor, "EM")):
        for i in (0, 2, 4):
            m.bind(obj, m.blocks[order[i]].attribute, [code] if i == 2 else [])
    return rule, order


class Calculation(unittest.TestCase):
    def setUp(self):
        from src.model.classes import ClassCatalog, ClassRecord, Origin
        self.m = Standard()
        self.rule, self.order = setup_model(self.m, "p", "m")
        self.catalog = ClassCatalog(tuple(ClassRecord(k, "tag", k.upper(), name,
                                          Origin("DEMO", "R1", k)) for k, name in
                                          (("p", "Насос"), ("m", "Электродвигатель"))))
        self.plant, self.kind = (self.m.blocks[self.order[i]].attribute for i in (0, 2))

    def mask(self, obj="p"):
        return self.m.calculate(self.catalog, obj, self.rule)

    @using_language("ru")
    def test_48(self):
        doc = (Path(__file__).resolve().parents[2] / "docs/TAGGING.md").read_text(encoding="utf8")
        before, after = doc.split("## 3.", 1)
        expected = {rev + " " + name: expr for rev, name, expr in
                    re.findall(r"^\| (R[12]) \| (.*?) \| \x60([^\x60]+)\x60 \|", before, re.M)}
        rows = re.findall(r"^\| \x60([^\x60]+)\x60 \| (.*?) \|", after.split("## 4.")[0], re.M)
        actual = {}
        masks = {}
        for rev, length, sample in (("R1", "4", "1140"), ("R2", "5", "01140")):
            a = replace(self.m.attributes[self.plant], length=length, example=sample)
            self.m.save_attribute(a, self.plant)
            for obj, code, name in (("p", "UP", "Насос"), ("m", "EM", "Электродвигатель")):
                mask = self.mask(obj)
                masks[rev + " " + name] = mask
                actual[rev + " " + name] = mask.expression
                self.assertEqual(mask.example, sample + "-" + code + "-001A")
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual) * len(rows), 48)
        for text, accept in rows + [("1140-UP-001\n", "—"), ("1140-UP-001 ", "—")]:
            for key, pattern in actual.items():
                self.assertEqual(masks[key].inspect(text) == "Соответствует", key == accept, (pattern, text))
                self.assertEqual(bool(re.fullmatch(pattern, text)), key == accept, (pattern, text))

    def test_codes(self):
        self.m.bind("p", self.kind, ["UP", "P+"])
        for value in ("UP", "P+", "PP", "P", "EM"):
            self.assertEqual(bool(re.fullmatch(self.mask().expression, f"1140-{value}-001")),
                             value in ("UP", "P+"))
        self.assertIsNone(re.fullmatch(self.mask().expression, "P+-001"))

    def test_dot(self):
        self.m.save_block(Block("Точка", regex=r"\."), self.order[1])
        self.assertTrue(re.fullmatch(self.mask().expression, "1140.UP.001"))
        self.assertFalse(re.fullmatch(self.mask().expression, "1140XUP.001"))

    def test_rename(self):
        before = self.mask()
        a = replace(self.m.attributes[self.plant], ru="Площадка")
        self.m.save_attribute(a, self.plant)
        self.assertEqual(self.mask(), before)
        self.assertEqual(self.mask("m").example, "1140-EM-001A")
