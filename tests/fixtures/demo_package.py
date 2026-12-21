"""Synthetic logical rows shared by exchange and PostgreSQL tests."""

import json
from pathlib import Path

from src.exchange.contract import TABLES, VERSION, columns, schema_rows

CONTROL = Path(__file__).resolve().parent / "control"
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
