"""Synthetic logical rows for stage 03. No CSV, XLSX or external receivers."""

import copy
import re
import unittest
from pathlib import Path

from src.exchange.contract import (
    SPEC, TABLES, VERSION, PackageError, columns, decode_cell, encode_cell, validate,
)
from tests.fixtures.demo_package import EXPECTED, sample

ROOT = Path(__file__).resolve().parents[2]


class ExchangeTests(unittest.TestCase):
    def test_contract_matches_export(self):
        text = (ROOT / "docs/EXPORT.md").read_text(encoding="utf-8")
        section = text.split("Передаваемые сведения")[1].split("Получатель читает")[0]
        self.assertEqual(list(TABLES), re.findall(r"\x60([A-Za-z]+)\x60", section))
        self.assertEqual(SPEC["version"], VERSION)
        for name, spec in TABLES.items():
            fields = columns(name)
            self.assertTrue(spec["primary"])
            for key in [spec["primary"], *spec.get("unique", [])]:
                self.assertTrue(all(not fields[k].endswith("?") for k in key))
            for field, ref in spec.get("refs", {}).items():
                table, column = ref.split(".")
                self.assertEqual(TABLES[table]["primary"], [column])
                self.assertEqual(fields[field].rstrip("?"), columns(table)[column])
            for table in spec.get("targets", []):
                self.assertEqual(TABLES[table]["primary"], ["id"])

    def test_valid_packages(self):
        for revision in ("R1", "R2"):
            for profile in ("SQL", "Synapse"):
                with self.subTest(revision=revision, profile=profile):
                    data = sample(revision, profile)
                    self.assertEqual(data["Hierarchy"], [])
                    self.assertEqual(data["ListValues"][0]["code"], "001")
                    self.assertEqual([[r[k] for k in ("class_id", "attribute_id", "stage_id", "state", "layer_id")]
                                      for r in data["Requirements"]], EXPECTED["effective"])
                    data["Schema"].reverse()
                    data["Manifest"].reverse()
                    before = copy.deepcopy(data)
                    validate(data)
                    self.assertEqual(data, before)
                    for name, rows in data.items():
                        for row in rows:
                            for key, kind in columns(name).items():
                                self.assertEqual(decode_cell(encode_cell(row[key], kind), kind), row[key])

    def test_cell_boundaries(self):
        values = [None, "", "0", "001", "undetermined", r"\N", r"\E", r"\\", r"\.", ' =A1, "РД"\n ']
        encoded = [encode_cell(v, "text?") for v in values]
        self.assertEqual(len(set(encoded)), len(values))
        self.assertEqual([decode_cell(t, "text?") for t in encoded], values)
        for text, kind in [("", "text?"), ("01", "count"), ("false ", "boolean"),
                           (r"\N", "key"), (r"\E", "key"), ("unknown", "state"), ("1,5", "decimal")]:
            with self.assertRaises(PackageError):
                decode_cell(text, kind)

    def test_missing_tables(self):
        for name in TABLES:
            with self.subTest(table=name):
                data = sample()
                del data[name]
                with self.assertRaisesRegex(PackageError, "missing .*" + name):
                    validate(data)

    def with_hierarchy(self):
        # Add a synthetic parent for testing an otherwise empty table.
        data = sample()
        package_id = data["Manifest"][0]["package_id"]
        data["Classes"].append(dict(package_id=package_id, id="PARENT", code="PARENT", role="tag",
                                    name="Parent", definition=None, status="active", layer_id="BASE"))
        data["Hierarchy"].append(dict(package_id=package_id, id="EDGE", role="tag",
                                      parent_id="PARENT", child_id="T-PUMP", layer_id="BASE"))
        for entry in data["Manifest"]:
            entry["row_count"] = len(data[entry["table_name"]])
        validate(data)
        return data

    def test_broken_references(self):
        data = self.with_hierarchy()
        for name, spec in TABLES.items():
            for field, ref in spec.get("refs", {}).items():
                with self.subTest(table=name, column=field):
                    rows = data[name]
                    broken = {**data, name: [{**rows[0], field: "MISSING"}, *rows[1:]]}
                    with self.assertRaisesRegex(PackageError, re.escape(f".{field}: missing {ref}")):
                        validate(broken)
        validate(data)

    def test_duplicate_primary_keys(self):
        data = self.with_hierarchy()
        for name, rows in data.items():
            with self.subTest(table=name):
                duplicate = {**data, name: rows + [rows[0].copy()]}
                with self.assertRaisesRegex(PackageError, name + r".*duplicate"):
                    validate(duplicate)

    def test_invalid_rows(self):
        # One independent mutation per case. Require a specific diagnostic, not just any failure.
        cases = [
            ("Requirements", {"attribute_id": "MISSING"}, "attribute_id: missing Attributes"),
            ("Requirements", {"role": "equipment"}, "requires role equipment"),
            ("Requirements", {"state": ""}, "expected state"),
            ("DocumentRequirements", {"document_id": "E-PUMP"}, "requires role document"),
            ("Overrides", {"target_id": "absent"}, "invalid Requirements"),
            ("Mappings", {"target_table": "Blocks"}, "invalid Blocks"),
            ("Translations", {"target_id": "absent"}, "invalid Classes"),
            ("ListValues", {"code": 1}, "expected key"),
            ("Blocks", {"regex": "-"}, "exactly one"),
            ("Blocks", {"attribute_id": None}, "exactly one"),
            ("RuleBlocks", {"position": 2}, "duplicate"),
            ("RuleBlocks", {"position": True}, "expected positive"),
            ("ClassRules", {"package_id": "R2"}, "mixed package_id"),
            ("ClassRules", {"rule_id": "absent"}, "missing Rules"),
            ("Manifest", {"schema_version": "2.0.0"}, "unsupported schema"),
            ("Manifest", {"row_count": 0}, "wrong row_count"),
            ("Manifest", {"revision": "R2"}, "inconsistent revision"),
            ("Schema", {"nullable": True}, "modified definition"),
            ("Classes", {"unknown": "X"}, "unexpected"),
            ("Classes", {"code": "MOTOR"}, "duplicate"),
        ]
        data = sample()
        for name, patch, reason in cases:
            with self.subTest(table=name, patch=patch):
                changed = {**data, name: [{**data[name][0], **patch}, *data[name][1:]]}
                before = copy.deepcopy(changed)
                with self.assertRaisesRegex(PackageError, reason):
                    validate(changed)
                self.assertEqual(before, changed)
        validate(data)
