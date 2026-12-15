"""Synthetic engineering data only."""
import json
import sqlite3
import tempfile
import unittest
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
