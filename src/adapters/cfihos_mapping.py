"""Versioned CFIHOS 2.0.0 property-name mappings for project-level names."""
from __future__ import annotations

import json
from pathlib import Path

MAPPINGS = Path(__file__).resolve().parents[2] / "schemas/cfihos/2.0.0/property-mappings.json"
SCHEMA = "edwall-cfihos-property-mapping-1"


def load_mappings(path=MAPPINGS):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError("CFIHOS property mapping schema")
    return data


def resolve_property(class_code, local_property, *, data=None):
    """Return the registered CFIHOS property mapping, or None if no mapping exists."""
    data = load_mappings() if data is None else data
    hits = [row for row in data["mappings"]
            if row["class"]["code"] == class_code and row["localPropertyId"] == local_property]
    if not hits:
        return None
    if len(hits) != 1:
        raise ValueError("Ambiguous CFIHOS property mapping")
    return hits[0]
