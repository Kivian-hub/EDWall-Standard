import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from src.adapters.projects import ProjectError, ProjectStore
from src.adapters.revisions import transition, publication
from src.exchange.contract import TABLES, PackageError, validate
from src.exchange.package import package
from src.demo import publish, station


class Published(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2] / ".local/tmp"
        root.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(tmp.cleanup)
        self.store = ProjectStore(tmp.name)
        self.p = publish(self.store, station(self.store))
        self.data = package(self.store, self.p.id, "R1", "SQL")

    def test_inventory(self):
        d = self.data
        self.assertEqual(set(d), set(TABLES))
        self.assertTrue(all(d.values()))
        self.assertEqual(len(d["Schema"]), 164)
        self.assertEqual(len(d["Classes"]), 5)
        self.assertEqual(len(d["ClassRules"]), 3)
        self.assertEqual(d["ListValues"][0]["code"], "001")
        self.assertEqual(d["Units"][0]["symbol"], "м³/ч")
        self.assertEqual(d["Mappings"][0]["external_name"], "SQL_flow")
        self.assertEqual(d["DocumentRequirements"][0]["document_id"],
                         next(c["id"] for c in d["Classes"] if c["role"] == "document"))
        self.assertTrue(any(r["field"] == "maximum" and r["old_value"] == "120.00"
                            and r["new_value"] == "100.00" for r in d["Overrides"]))
        self.assertFalse(any(bad in str(d) for bad in ("rule_history", "DRAFT", "Synapse_flow")))
        d["ClassRules"][0]["rule_id"] = "bad"
        with self.assertRaisesRegex(PackageError, "ClassRules"):
            validate(d)

    def test_copy_and_deviation_coexist(self):
        # Synthetic: one attribute both copied from CFIHOS and deviated in the project.
        key = next(k for k, a in self.store.read_standard(self.p.id).attributes.items()
                   if a.code == "FLOW")
        with self.store.edit_standard(self.p) as m:
            m.basis.setdefault("copies", {})[key] = dict(
                uid="CFIHOS-FLOW", code="FLOW", group="attributes", version="2.0.0",
                author="Учебный автор", checksum="0" * 64)
        p = publish(self.store, self.store.open(self.p.id))
        data = package(self.store, p.id, "R2", "SQL")
        rows = [r for r in data["Overrides"]
                if r["target_table"] == "Attributes" and r["target_id"] == key and r["field"] == "format"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r["id"] for r in rows}), 2)
        self.assertEqual({r["base_layer_id"] == "copy-CFIHOS-FLOW" for r in rows}, {True, False})

    def test_corporate_layer_export(self):
        key = next(k for k, a in self.store.read_standard(self.p.id).attributes.items()
                   if a.code == "FLOW")
        with self.store.edit_standard(self.p) as m:
            m.override(key, "corporate", replace(m.attributes[key], high="90"),
                       "Норма компании", "Корпоративный инженер")
        p = publish(self.store, self.store.open(self.p.id))
        data = package(self.store, p.id, "R2", "SQL")
        layers = {r["id"]: r for r in data["Layers"]}
        self.assertEqual(layers["corporate"]["parent_id"], "base")
        self.assertEqual(layers["customer"]["parent_id"], "corporate")
        self.assertTrue(any(r["layer_id"] == "corporate" and r["field"] == "maximum"
                            and r["new_value"] == "90" for r in data["Overrides"]))
        self.assertNotIn("corporate", {r["id"] for r in self.data["Layers"]})

    def test_lock(self):
        with self.assertRaises(ProjectError):
            publication(self.store, self.p.id, "R2")
        p = self.p
        with self.store.edit_classes(p) as w:
            w.create("tag", "OTHER", "Секрет черновика")
        self.assertEqual(package(self.store, p.id, "R1", "SQL"), self.data)
        p = transition(self.store, self.store.open(p.id), "review", "Инженер", "Повтор")
        with self.assertRaises(ProjectError):
            with self.store.edit_classes(p) as w:
                w.create("tag", "BAD", "Лишний")
        with self.assertRaises(ProjectError):
            self.store.save(p, "Правка", "", "")
