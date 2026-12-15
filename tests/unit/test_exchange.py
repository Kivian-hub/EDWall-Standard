"""Synthetic logical rows for stage 03. No CSV, XLSX or external receivers."""

import copy
import json
import re
import unittest
from pathlib import Path

from src.exchange.contract import (
    SPEC, TABLES, VERSION, PackageError, columns, decode_cell, encode_cell, schema_rows, validate,
)

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "tests" / "fixtures" / "control"
DEMO = json.loads((CONTROL / "project.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((CONTROL / "expected.json").read_text(encoding="utf-8"))


def sample(revision="R1", profile="SQL"):
    """Test data only. References and expressions come from the stage 02 example."""
    package_id = f"DEMO-02-{revision}-{profile}-1"
    tables = {name: [] for name in TABLES}

    def add(table, **fields):
        row = {k: None for k, kind in columns(table).items() if kind.endswith("?")}
        if "layer_id" in columns(table):
            row["layer_id"] = "PROJECT"
        tables[table].append({**row, "package_id": package_id, **fields})

    for source, label in DEMO["sources"].items():
        add("Sources", id=source, name=label, version="1.0" if source == "BASE" else revision)
        add("Layers", id=source, name=label, level=source.lower(), source_id=source,
            parent_id=None if source == "BASE" else "BASE")
    for key, item in DEMO["classes"].items():
        add("Classes", id=key, **item, status="active", layer_id="BASE")
    add("Relations", id="LINK", from_id="T-PUMP", from_role="tag", to_id="E-PUMP",
        to_role="equipment", relation="installedEquipment")
    add("Translations", id="EN", target_table="Classes", target_id="T-PUMP",
        language="en", name="Centrifugal pump", definition="")
    add("Units", id="FLOW-UNIT", symbol="м³/ч", name="Кубический метр в час")
    add("Lists", id="DESIGNS", name="Исполнения", closed=True)
    for code, label in DEMO["lists"]["DESIGNS"].items():
        add("ListValues", id=f"D-{code}", list_id="DESIGNS", code=code, name=label, status="active")
    width = DEMO["revisions"][revision]["UNIT.length"]
    for key, attr in DEMO["attributes"].items():
        add("Attributes", id=key, name=attr["name"], data_type=attr["type"], status="active",
            format=attr.get("format"), length=width if key == "UNIT" else attr.get("length"),
            minimum=str(attr["min"]) if "min" in attr else None,
            unit_id="FLOW-UNIT" if "unit" in attr else None, list_id=attr.get("list"))
    for key, label in DEMO["stages"].items():
        add("Stages", id=key, name=label)
    disciplines = {"Технология": "TECH", "Механика": "MECH"}
    for label, key in disciplines.items():
        add("Disciplines", id=key, name=label)
    for req in DEMO["requirements"]:
        key, attr, stage = req["class"], req["attribute"], req["stage"]
        row_id = f"{key}-{attr}-{stage}"
        state, source = req["state"], req["source"]
        if row_id == "T-PUMP-FLOW-RD":
            change = DEMO["overrides"][0]
            add("Overrides", id="OV", target_table="Requirements", target_id=row_id, field="state",
                base_layer_id=source, old_value=state, new_value=change["state"],
                author=change["author"], reason=change["reason"])
            state, source = change["state"], change["source"]
        add("Requirements", id=row_id, class_id=key, role=DEMO["classes"][key]["role"],
            attribute_id=attr, stage_id=stage, discipline_id=disciplines[req["discipline"]],
            state=state, layer_id=source, data_source=req.get("dataSource"))
    add("DocumentRequirements", id="DOC", class_id="T-PUMP", role="tag", document_id="D-PASS",
        stage_id="SUPPLY", state="required")
    rule = DEMO["rule"]
    add("Rules", id=rule["id"], name=rule["name"])
    for key, block in DEMO["blocks"].items():
        add("Blocks", id=key, name=key, attribute_id=block.get("attribute"), regex=block.get("regex"))
    for pos, key in enumerate(rule["order"], 1):
        add("RuleBlocks", id=f"B{pos}", rule_id=rule["id"], position=pos, block_id=key)
    for key, pattern in EXPECTED["patterns"][revision].items():
        add("ClassRules", id=f"CR-{key}", class_id=key, role="tag", rule_id=rule["id"],
            assigned_at_id=key, expression=pattern, match_mode="full", case_sensitive=True,
            dialect="python-re" if profile == "SQL" else "ECMAScript")
    for table, key in [("Classes", "T-PUMP"), ("Attributes", "FLOW"), ("Units", "FLOW-UNIT"),
                       ("Lists", "DESIGNS"), ("ListValues", "D-001")]:
        add("Mappings", id=f"M-{key}", target_table=table, target_id=key, external_name=f"{profile}-{key}")
    tables["Schema"] = list(schema_rows(package_id))
    for name, rows in tables.items():
        add("Manifest", table_name=name, project_id=DEMO["id"], revision=revision, schema_version=VERSION,
            profile=profile, profile_version="1", row_count=len(TABLES) if name == "Manifest" else len(rows))
    return tables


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
