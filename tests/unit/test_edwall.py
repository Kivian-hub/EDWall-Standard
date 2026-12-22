"""Round-trip the complete published standard for EDWall-3D."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.adapters.projects import ProjectStore
from src.adapters.revisions import publication
from src.demo import publish
from src.exchange import edwall
from src.exchange.contract import EDWALL, EDWALL_PROFILE, EDWALL_SPEC, PackageError, validate
from src.exchange.extended import fingerprint
from src.exchange.files import save
from src.exchange.package import package
from src.exchange.reader import read_package
from src.model.tagging import Block
from src.server.comparison import compare_packages
from tests.unit.test_extended import plant


class EdwallExchange(unittest.TestCase):
    def test_complete_snapshot_and_ordered_class_masks(self):
        root = Path(__file__).resolve().parents[2]
        schema = root / "schemas/exchange/1.1.0/schema.json"
        self.assertEqual(EDWALL_SPEC, json.loads(schema.read_text(encoding="utf8")))
        scratch = root / ".local/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        path = Path(self.enterContext(TemporaryDirectory(dir=scratch)))
        store = ProjectStore(path / "projects")
        project = plant(store)
        catalog = store.read_classes(project.id)
        pump = next(c.id for c in catalog.classes if c.code == "PUMP" and c.role == "tag")
        child = next(c.id for c in catalog.classes if c.code == "CHILD")
        r1 = publication(store, project.id, "R1")
        with store.edit_standard(project) as model:
            block = model.save_block(Block("Alternate designation", regex="ALT-[0-9]{3}"))
            rule = model.save_rule("Alternate format", [block])
            model.attach_mask(catalog, pump, rule, "Project alternate")
        publish(store, store.open(project.id))

        original = publication(store, project.id, "R2")
        rows = package(store, project.id, "R2", EDWALL_PROFILE, EDWALL)
        self.assertEqual(len(rows), 23)
        self.assertEqual(self.visible_rules(rows, pump), [(1, pump), (2, pump)])
        self.assertEqual(self.visible_rules(rows, child), [(1, pump), (2, pump)])
        alternate = next(row for row in rows["ClassRules"] if row["class_id"] == child and row["position"] == 2)
        self.assertEqual(alternate["rule_id"], rule)
        self.assertRegex("ALT-001", alternate["expression"])
        self.assertIn("general", {row["role"] for row in rows["Classes"]})
        self.assertGreater(len(rows["StandardSnapshot"]), 1)
        for format, name in (("CSV", "csv"), ("XLSX", "standard.xlsx")):
            restored = read_package(save(rows, path / name, format))
            self.assertEqual(restored, rows)
            self.assertEqual(edwall.payload(restored), original.payload)
            body = json.loads(edwall.payload(restored))
            self.assertEqual(body["standard"], original.model.encode())
            self.assertEqual(body["catalog"]["parents"], [list(pair) for pair in catalog.parents])
        self.assertEqual(publication(store, project.id, "R1").checksum, r1.checksum)
        earlier = package(store, project.id, "R1", EDWALL_PROFILE, EDWALL)
        comparison = compare_packages(earlier, rows)
        self.assertEqual([source["revision"] for source in comparison["sources"]], ["R1", "R2"])
        self.assertTrue(any(change["group"] == "ClassRules" and change["flags"] == ["added"]
                            for change in comparison["rows"]))
        self.assertEqual(compare_packages(rows, rows)["rows"], [])

        damaged = deepcopy(rows)
        damaged["StandardSnapshot"][0]["payload"] = "[" + damaged["StandardSnapshot"][0]["payload"][1:]
        checksum = fingerprint(damaged)
        for table in damaged.values():
            for record in table:
                record["package_id"] = checksum
        with self.assertRaisesRegex(PackageError, "publication checksum"):
            validate(damaged)

    @staticmethod
    def visible_rules(rows, obj):
        return [(r["position"], r["assigned_at_id"]) for r in rows["ClassRules"] if r["class_id"] == obj]
