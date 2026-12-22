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
from src.demo import example, setup_model
from src.model.tagging import Block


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

    def test_multiple_masks_survive_roundtrip_and_inherit_as_a_list(self):
        from src.exchange.package import Package
        from src.exchange.synapse import blockers
        from src.model.profiles import check_profile, settings
        from types import SimpleNamespace

        catalog = replace(self.catalog, parents=(("m", "p"),))
        self.m.nominate(catalog, "p", self.rule, "Original format")
        alt = self.m.save_rule("Alternate format", [self.m.save_block(Block("Number", regex="A[0-9]{3}"))])
        self.m.attach_mask(catalog, "p", alt, "Alternate format")
        with self.assertRaisesRegex(ValueError, "already linked"):
            self.m.attach_mask(catalog, "p", alt, "Duplicate")
        with self.assertRaisesRegex(ValueError, "not linked directly"):
            self.m.detach_mask("m", alt)
        model = Standard.decode(self.m.encode())
        resolved = [(obj, rule, owner, mask.example) for obj, rule, owner, mask in model.resolved_masks(catalog)]
        self.assertEqual(resolved, [("p", self.rule, "p", "1140-UP-001A"), ("p", alt, "p", "A000"),
                                    ("m", self.rule, "p", "1140-EM-001A"), ("m", alt, "p", "A000")])
        model.profiles["Synapse"] = settings({}, "ECMAScript", 2048)
        check_profile(model, catalog, "Synapse")
        for version in ("1.0.0", "2.0.0"):
            self.assertEqual(len(blockers(model, catalog, version)), 2)
            with self.assertRaisesRegex(ValueError, "P has 2"):
                Package(SimpleNamespace(model=model, catalog=catalog), "Synapse", version)
        model.attach_mask(catalog, "m", alt, "Child override")
        self.assertEqual(model.effective_masks(catalog, "m"), ([dict(rule=alt, reason="Child override")], "m"))
        model.detach_mask("m", alt)
        self.assertEqual(model.effective_masks(catalog, "m"), model.effective_masks(catalog, "p"))
        model.detach_mask("p", alt)
        self.assertEqual(json.loads(model.encode())["nominations"]["p"], dict(rule=self.rule, reason="Original format"))
        self.assertEqual(blockers(model, catalog), [])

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


class Portability(unittest.TestCase):
    def setUp(self):
        from src.model.classes import ClassCatalog, ClassRecord, Origin
        from src.model.profiles import settings
        self.catalog = ClassCatalog((ClassRecord("p", "tag", "PUMP", "Насос",
                                               Origin("DEMO", "R1", "p")),))
        self.config = settings({}, dialect="ECMAScript", limit=2048)

    def build(self, block, attribute=None):
        from src.model.profiles import mask_errors
        m = Standard()
        if attribute is not None:
            block = Block(block, m.save_attribute(attribute))
        rule = m.save_rule("Маска", [m.save_block(block)])
        if attribute is not None:
            m.bind("p", block.attribute, [])
        mask = m.calculate(self.catalog, "p", rule)
        errors = list(mask_errors(m, self.catalog, "Synapse", self.config,
                                  [("p", rule, "p", mask)]))
        return mask, errors

    def test_export_repeats_internal_bounds(self):
        mask, errors = self.build(Block("Номер", regex="[0-9]+"))
        self.assertEqual(mask.expression, "^[0-9]{1,512}$")
        self.assertFalse(errors)
        self.assertTrue(re.fullmatch(mask.expression, "1" * 512))
        self.assertIsNone(re.fullmatch(mask.expression, "1" * 513))
        with self.assertRaises(ValueError):
            mask.inspect("1" * 513)

    def test_open_ended_repetition(self):
        for source, expected in (("[0-9]*", "^[0-9]{0,512}$"),
                                 ("[0-9]{2,}", "^[0-9]{2,512}$")):
            mask, errors = self.build(Block("Номер", regex=source))
            self.assertEqual(mask.expression, expected)
            self.assertFalse(errors)

    def test_text_block_travels(self):
        mask, errors = self.build("Метка", Attribute("NOTE", "Метка", "Текст",
                                                    kind="text", length="3", example="ABC"))
        self.assertEqual(mask.expression, r"^[\s\S]{3}$")
        self.assertFalse(errors)
        self.assertTrue(re.fullmatch(mask.expression, "ABC"))
        self.assertIsNone(re.fullmatch(mask.expression, "AB"))

    def test_shorthand_becomes_explicit(self):
        mask, errors = self.build(Block("Код", regex=r"\d{4}"))
        self.assertEqual(mask.expression, "^[0-9]{4}$")
        self.assertFalse(errors)

    def test_bare_dot_refused(self):
        _, errors = self.build(Block("Точка", regex="."))
        self.assertTrue(errors)
