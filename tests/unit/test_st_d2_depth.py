"""EW-02 ST-D2 depth slice: alternative/inherited masks, dictionaries, limitation reasons."""
import copy
from collections import Counter
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.fixtures.station_revisions import setup_station
from src.adapters.revisions import publication
from src.exchange.contract import validate
from src.exchange.edwall import verify
from src.exchange.files import save
from src.exchange.package import Package
from src.exchange.reader import read_package
from src.model.tagging import Block

LOGICAL_SHA = {
    ("EDWall-3D", "R1"): "6265ff0b6bc89479ef9df11ee59ff8399bd5add30a83376c88887063114353dc",
    ("EDWall-3D", "R2"): "d06628969e1d8335fa28957ee40057d8bdd90da1f72b50f6603b3be7e10918a6",
    ("Synapse", "R1"): "7884ae0d12adc4ed612bd719abbf36235e27fb1f9b4b4ecbc2ecc54484be70f1",
    ("Synapse", "R2"): "1205c4cdd962d77b2abf4efa3029520932d9f6edffe62f3bdd8ff6a4b529c51a",
}


def logical_sha(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class ST_D2_Depth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        setup_station(cls)
        cls.r1 = read_package(cls.exports / "EDWall-3D_R1.xlsx")
        cls.r2 = read_package(cls.exports / "EDWall-3D_R2.xlsx")

    def pub(self, revision="R1"):
        return copy.deepcopy(publication(self.store, self.key, revision))

    def pump_id(self, pub):
        return next(c.id for c in pub.catalog.classes if c.code == "PUMP" and c.role == "tag")

    def test_control_logical_hashes(self):
        for (target, revision), digest in LOGICAL_SHA.items():
            for fmt in ("csv", "xlsx"):
                with self.subTest(target=target, revision=revision, fmt=fmt):
                    data = read_package(self.exports / f"{target}_{revision}.{fmt}")
                    self.assertEqual(logical_sha(data), digest)

    def test_changed_snapshot_is_rejected(self):
        broken = copy.deepcopy(self.r2)
        broken["StandardSnapshot"][0]["payload"] += " "
        with self.assertRaisesRegex(ValueError, "package_id|checksum"):
            verify(broken)
        verify(self.r2)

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
        with TemporaryDirectory(prefix="st-d2-notApplicable-") as tmp:
            path = Path(tmp) / "notApplicable.xlsx"
            save(rows, path, "XLSX")
            self.assertEqual(read_package(path), rows)


if __name__ == "__main__":
    unittest.main()
