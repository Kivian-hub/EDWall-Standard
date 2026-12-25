"""EW-02 ST-D2 depth slice: alternative/inherited masks, dictionaries, limitation reasons."""
import copy
from collections import Counter
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.adapters.projects import ProjectStore
from src.adapters.revisions import publication
from src.exchange.contract import validate
from src.exchange.edwall import verify
from src.exchange.files import save
from src.exchange.package import Package
from src.exchange.reader import read_package
from src.model.tagging import Block

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT.parent / ".local/codex/qa"
EXPORTS = QA / "EW02-ST-D2-first-slice-238f2bd59e2b4e9b/exports"
SEED = QA / "ST-AT06-5d0a230f/input/candidates/b688fbe17b9c4e72a9d3b7cdbda1f88c.soma.sqlite"
KEY = "b688fbe17b9c4e72a9d3b7cdbda1f88c"
LOGICAL_SHA = {
    ("EDWall-3D", "R1"): "9c6f4042cc4479fab337135854ccb1c5a490997f093390481ccfff2f0f3b29b8",
    ("EDWall-3D", "R2"): "8d3948a24ecd6b815d359aadf458aec47773d75cd7f39e3ccd50799e607a2833",
    ("Synapse", "R1"): "6d18e15800cf520b1f123e317b6d36c79d3af894dc906e3580d83cc130445e77",
    ("Synapse", "R2"): "d22227db89dae7349a76dd10a23682c57ec2630a69db73aa26655cc7636a12eb",
}


def logical_sha(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


HAS_EVIDENCE = EXPORTS.is_dir() and SEED.is_file()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class ST_D2_Depth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r1 = read_package(EXPORTS / "portable_EDWall-3D_1.1.0_R1.xlsx")
        cls.r2 = read_package(EXPORTS / "portable_EDWall-3D_1.1.0_R2.xlsx")

    def pub(self, revision="R1"):
        return copy.deepcopy(publication(ProjectStore(SEED.parent), KEY, revision))

    def pump_id(self, pub):
        return next(c.id for c in pub.catalog.classes if c.code == "PUMP" and c.role == "tag")

    def test_control_logical_hashes(self):
        self.assertEqual(logical_sha(self.r1), LOGICAL_SHA[("EDWall-3D", "R1")])
        self.assertEqual(logical_sha(self.r2), LOGICAL_SHA[("EDWall-3D", "R2")])
        self.assertEqual(logical_sha(read_package(EXPORTS / "portable_Synapse_1.0.0_R1.xlsx")),
                         LOGICAL_SHA[("Synapse", "R1")])
        self.assertEqual(logical_sha(read_package(EXPORTS / "portable_Synapse_1.0.0_R2.xlsx")),
                         LOGICAL_SHA[("Synapse", "R2")])

    def test_dictionaries_units_and_exception_reasons_are_exported(self):
        self.assertEqual(len(self.r1["Lists"]), 1)
        self.assertEqual(self.r1["Lists"][0]["name"], "REF")
        self.assertTrue(self.r1["Lists"][0]["closed"])
        self.assertEqual([(r["code"], r["status"]) for r in self.r1["ListValues"]], [("001", "active")])
        self.assertEqual(self.r1["ListValues"][0]["id"], self.r1["Lists"][0]["id"] + ":001")
        self.assertEqual(self.r1["Units"][0]["id"], "м³/ч")
        self.assertEqual(self.r1["Units"][0]["name"], "Расход")
        states = Counter(r["state"] for r in self.r1["Requirements"])
        self.assertEqual(states, Counter({"required": 7, "optional": 1, "undetermined": 1}))
        self.assertEqual(states.get("notApplicable", 0), 0)  # documented gap in this fixture
        self.assertEqual(len(self.r1["Overrides"]), 5)
        self.assertTrue(all(str(row["reason"]).strip() for row in self.r1["Overrides"]))
        self.assertEqual(Counter(row["limitation"] for row in self.r1["ClassRules"]), Counter({None: 3}))

    def test_inherited_mask_comes_from_nearest_parent(self):
        pump = next(c["id"] for c in self.r1["Classes"] if c["code"] == "PUMP" and c["role"] == "tag")
        child = next(c["id"] for c in self.r1["Classes"] if c["code"] == "CHILD")
        pump_rows = [r for r in self.r1["ClassRules"] if r["class_id"] == pump]
        child_rows = [r for r in self.r1["ClassRules"] if r["class_id"] == child]
        self.assertEqual([(r["position"], r["assigned_at_id"]) for r in pump_rows], [(1, pump)])
        self.assertEqual([(r["position"], r["assigned_at_id"]) for r in child_rows], [(1, pump)])
        self.assertEqual(child_rows[0]["rule_id"], pump_rows[0]["rule_id"])
        self.assertEqual(child_rows[0]["expression"], pump_rows[0]["expression"])

    def test_alternative_masks_export_and_synapse_refuses_them(self):
        pub = self.pub()
        pump = self.pump_id(pub)
        block = pub.model.save_block(Block("Alternate designation", regex="ALT-[0-9]{3}"))
        rule = pub.model.save_rule("Alternate format", [block])
        pub.model.attach_mask(pub.catalog, pump, rule, "Project alternate")
        rows = Package(pub, "EDWall-3D", "1.1.0").assemble()
        validate(rows)
        verify(rows)
        selected = [r for r in rows["ClassRules"] if r["class_id"] == pump]
        self.assertEqual([(r["position"], r["assigned_at_id"]) for r in selected], [(1, pump), (2, pump)])
        self.assertIsNone(selected[0]["limitation"])
        self.assertEqual(selected[1]["expression"], "^ALT-[0-9]{3}$")
        child = next(c["id"] for c in rows["Classes"] if c["code"] == "CHILD")
        child_rules = [r for r in rows["ClassRules"] if r["class_id"] == child]
        self.assertEqual([r["position"] for r in child_rules], [1, 2])
        self.assertTrue(all(r["assigned_at_id"] == pump for r in child_rules))
        for version in ("1.0.0", "2.0.0"):
            with self.assertRaisesRegex(ValueError, "supports one mask per class"):
                Package(pub, "Synapse", version)

    def test_dialect_and_length_limitations_keep_expression_empty(self):
        cases = (("dialect", "."), ("length", "a|" * 1023 + "a"))
        for reason, regex in cases:
            with self.subTest(reason=reason):
                pub = self.pub()
                pump = self.pump_id(pub)
                block = pub.model.save_block(Block("Limited " + reason, regex=regex))
                rule = pub.model.save_rule("Limited " + reason, [block])
                pub.model.attach_mask(pub.catalog, pump, rule, "limited")
                rows = Package(pub, "EDWall-3D", "1.1.0").assemble()
                validate(rows)
                verify(rows)
                limited = [r for r in rows["ClassRules"] if r["class_id"] == pump and r["limitation"] == reason]
                self.assertEqual(len(limited), 1)
                self.assertIsNone(limited[0]["expression"])
                self.assertEqual(limited[0]["position"], 2)
                self.assertTrue(all((row["expression"] is None) == (row["limitation"] is not None)
                                    for row in rows["ClassRules"]))


    def test_not_applicable_requirement_state_exports_and_roundtrips(self):
        self.assertEqual(Counter(row["state"] for row in self.r1["Requirements"]).get("notApplicable", 0), 0)
        pub = self.pub()
        changed_key = next(row["id"] for row in self.r1["Requirements"] if row["state"] == "optional")
        pub.model.decide(changed_key, "notApplicable",
                         "ST-D2 training: flow not applicable at FEED", author="ST-D2 depth")
        rows = Package(pub, "EDWall-3D", "1.1.0").assemble()
        validate(rows)
        verify(rows)
        states = Counter(row["state"] for row in rows["Requirements"])
        self.assertEqual(states, Counter({"required": 7, "notApplicable": 1, "undetermined": 1}))
        changed = next(row for row in rows["Requirements"] if row["id"] == changed_key)
        self.assertEqual(changed["state"], "notApplicable")
        self.assertTrue(any(row["field"] == "state" and row["new_value"] == "notApplicable"
                            and row["target_id"] == changed_key for row in rows["Overrides"]))
        with TemporaryDirectory(prefix="st-d2-notApplicable-", dir=ROOT / ".local/tmp") as tmp:
            path = Path(tmp) / "notApplicable.xlsx"
            save(rows, path, "XLSX")
            self.assertEqual(read_package(path), rows)


if __name__ == "__main__":
    unittest.main()
