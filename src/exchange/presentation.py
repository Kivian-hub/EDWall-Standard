"""Readable labels for package inspection. Keep raw keys for matching and export."""
import json
import re

from src.exchange.contract import specification, version_of
from src.exchange.inventory import TABLE_LABELS, dictionary_titles
from src.i18n import tr

FIELDS = {
    "assigned_at_id": "Assigned in class",
    "assignment_id": "Assignment",
    "attribute_id": "Attribute",
    "author": "Author",
    "base_layer_id": "Original layer",
    "block_id": "Tag component",
    "case_sensitive": "Match case",
    "checksum": "Content check",
    "child_id": "Child class",
    "class_id": "Class",
    "closed": "Closed list",
    "code": "Code",
    "column_name": "Column",
    "condition": "Condition",
    "constraints": "Restrictions",
    "data_source": "Source",
    "data_type": "Value type",
    "definition": "Definition",
    "definition_id": "Definition",
    "dialect": "Expression language",
    "discipline_id": "Discipline",
    "document_id": "Document",
    "element_id": "Element",
    "expression": "Expression",
    "external_name": "External name",
    "field": "Field",
    "fixed_value": "Fixed value",
    "format": "Value format",
    "from_id": "Start",
    "from_role": "Start role",
    "id": "Identifier",
    "key_position": "Key position",
    "kind": "Kind",
    "language": "Language",
    "layer_id": "Layer",
    "length": "Length",
    "level": "Level",
    "limitation": "Limitation",
    "list_id": "Code list",
    "match_mode": "Match method",
    "maximum": "Maximum",
    "minimum": "Minimum",
    "name": "Name",
    "new_value": "New value",
    "nullable": "May be empty",
    "occurrence_id": "Occurrence",
    "old_value": "Previous value",
    "owner_id": "Owner",
    "package_id": "Package",
    "parent_id": "Parent class",
    "payload": "Contents",
    "position": "Position",
    "profile": "Profile",
    "profile_version": "Profile version",
    "project_id": "Project",
    "purpose": "Purpose",
    "reason": "Reason",
    "regex": "Pattern",
    "relation": "Relationship",
    "revision": "Revision",
    "role": "Role",
    "row_count": "Rows",
    "rule_id": "Rule",
    "schema_version": "Format version",
    "sequence_id": "Sequence",
    "sequence_scope": "Sequence scope",
    "settings": "Settings",
    "source_id": "Source",
    "stage_id": "Stage",
    "state": "Requirement",
    "status": "Status",
    "symbol": "Symbol",
    "table_name": "Table",
    "target_id": "Linked entry",
    "target_table": "Linked table",
    "template_id": "Template",
    "to_id": "End",
    "to_role": "End role",
    "type": "Type",
    "unit_id": "Unit",
    "version": "Version"
}
TERMS = {
    "tag": "Position",
    "equipment": "Equipment",
    "document": "Document",
    "general": "General",
    "required": "Required",
    "optional": "Optional",
    "notApplicable": "Not applicable",
    "undetermined": "Undecided",
    "active": "Active",
    "retired": "Retired",
    "base": "Base",
    "corporate": "Corporate",
    "customer": "Customer",
    "project": "Project",
    "text": "Text",
    "integer": "Integer",
    "decimal": "Decimal",
    "boolean": "Yes or no",
    "date": "Date",
    "datetime": "Date and time",
    "full": "Exact match",
    "installed": "Installed equipment",
    "documented": "Documentation",
    "list": "Code list",
    "asciiDigits": "Digits",
    "key": "Identifier",
    "positive": "Positive integer",
    "count": "Count",
    "en": "English",
    "ru": "Russian",
    "@tag": "Tagging",
    "@unassigned": "Not assigned",
    "inherited": "From class",
    "discipline": "Discipline",
    "source": "Source",
    "example": "Example",
    "enum": "Allowed values",
    "ref": "Reference",
    "refs": "References",
    "target": "Linked entry",
    "nullable": "May be empty",
    "unique": "Unique",
    "primary": "Primary key",
    "scope": "Scope",
    "size": "Length",
    "Tagging \u00b7 outside stages": "Tagging",
    "Not assigned": "Not assigned"
}

_GENERATED = re.compile(r"(?:[a-f0-9]{32}|[A-Fa-f0-9]{8}-(?:[A-Fa-f0-9]{4}-){3}[A-Fa-f0-9]{12})")
_TERMS = {"role", "state", "from_role", "to_role", "language", "status", "kind", "level",
          "data_type", "match_mode", "relation", "limitation", "type", "purpose"}
_STRUCTURED = {"format", "condition", "constraints", "settings", "payload"}


def caption(key):
    return tr(FIELDS.get(key, TABLE_LABELS.get(key, TERMS.get(key, "Value"))))


def term(value):
    if isinstance(value, bool):
        return tr("Yes" if value else "No")
    if value is None:
        return "—"
    return tr(TERMS[value]) if value in TERMS else str(value)


def _object(value):
    if isinstance(value, str) and value.startswith("{"):
        try:
            obj = json.loads(value)
        except (ValueError, RecursionError):
            return {}
        return obj if isinstance(obj, dict) else {}
    return {}


class Reading:
    """Produce presentation labels without substituting data in the package."""

    def __init__(self, data):
        self.data = data
        self.spec = specification(version_of(data))["tables"]
        self.by_id = {table: {r["id"]: r for r in rows if "id" in r} for table, rows in data.items()}
        self.dictionary = dictionary_titles(data)
        self.names = {}
        for table, rows in self.by_id.items():
            self.names[table] = {key: self._name(table, row, index) for index, (key, row) in enumerate(rows.items(), 1)}

    def _name(self, table, row, index):
        if table in ("Layers", "Sources") and row["id"] in self.dictionary:
            return self.dictionary[row["id"]]
        if table in ("Layers", "Sources") and row["id"] == "project":
            name = row["name"]
            return tr("Published project") if _GENERATED.fullmatch(name) else name
        if table in ("Layers", "Sources") and row["id"] in ("customer", "corporate"):
            if row["name"].lower() == row["id"]:
                return term(row["id"])
        code = row.get("code") or row.get("symbol")
        if table == "Attributes":
            code = _object(row.get("format")).get("code")
        if table == "ListValues":
            code = " · ".join(filter(None, (self.by_id["Lists"].get(row["list_id"], {}).get("name"), code)))
        name = row.get("name")
        if row["id"] in ("@tag", "@unassigned"):
            name = term(row["id"])
        parts = list(dict.fromkeys(v for v in (code, name) if isinstance(v, str) and v))
        return " · ".join(parts) or tr("Row {0}").format(index)

    def title(self, table, key):
        row = self.by_id.get(table, {}).get(key)
        if row is None:
            return ""
        if table in ("Requirements", "DocumentRequirements"):
            return " · ".join(self.cell(table, row, k, row[k]) for k in
                              ("class_id", "attribute_id", "document_id", "stage_id") if k in row)
        return self.names[table][key]

    def structured(self, key, value):
        if key in ("payload", "settings"):
            return tr("Included in the file")
        data = _object(value)
        parts = []
        for field, item in data.items():
            if field not in FIELDS and field not in TERMS or item in (None, ""):
                continue
            if field in ("inherited", "discipline", "source") and isinstance(item, str):
                target = {"inherited": "Classes", "discipline": "Disciplines", "source": "Sources"}[field]
                text = self.names.get(target, {}).get(item, tr("Included in the file"))
            elif field == "enum" and isinstance(item, list):
                text = ", ".join(term(t) for t in item if isinstance(t, str))
            elif isinstance(item, (bool, str, int, float)) and not _GENERATED.search(str(item)):
                text = term(item) if field in _TERMS or isinstance(item, bool) else str(item)
            else:
                continue
            parts.append(caption(field) + " · " + text)
        return " / ".join(parts) or tr("Included in the file")

    def cell(self, table, row, field, value):
        if field == "profile" and value == "Synapse":
            return tr("Basic format")
        if value is None:
            return "—"
        if isinstance(value, list):
            return ", ".join(self.title(table, key) or tr("Included in the file") for key in value)
        if field == "id":
            return self.title(table, value) if _GENERATED.search(value) or value in TERMS else value
        if field == "project_id" and _GENERATED.search(value):
            return tr("Published project")
        if field == "checksum":
            return tr("Included in the file")
        if field in ("table_name", "column_name", "target_table", "field"):
            return caption(value)
        if field == "type" and table == "Schema":
            return caption("match_mode" if value == "mode" else value)
        if field in _TERMS or isinstance(value, bool):
            return term(value)
        if field in _STRUCTURED:
            return self.structured(field, value)
        if field in ("new_value", "old_value"):
            if _object(value):
                return self.structured(field, value)
            if row.get("field") in _TERMS:
                return term(value)
        if field == "name" and row.get("id") in ("@tag", "@unassigned"):
            return term(row["id"])
        if field == "name" and table in ("Layers", "Sources"):
            return self.names[table][row["id"]]
        ref = self.spec[table].get("refs", {}).get(field)
        target = row.get("target_table") if field == "target_id" else ref.partition(".")[0] if ref else None
        if target:
            return self.title(target, value) or tr("Included in the file")
        if field.endswith("_id") and _GENERATED.search(str(value)):
            return tr("Included in the file")
        return value

    def values(self):
        """Return only changed display cells. All links and searches retain their raw targets."""
        return {table: [{key: label for key, value in row.items() if key != "package_id" and value is not None
                         and (label := self.cell(table, row, key, value)) != value} for row in rows]
                for table, rows in self.data.items() if table != "StandardSnapshot"}


def describe_changes(result, left, right):
    """Add display text for the web comparison while retaining the machine-readable changes."""
    old, new = Reading(left), Reading(right)
    for change in result["rows"]:
        table, key = change["group"], change["key"]
        if table == "evidencePolicy":
            continue
        title = new.title(table, key) or old.title(table, key) or change["title"]
        change["label"] = " · ".join(filter(None, (caption(table), title)))
        for field in change["fields"]:
            column = field["path"][0]
            field["label"] = caption(column)
            for name, book in (("before", old), ("after", new)):
                row = book.by_id.get(table, {}).get(key, {})
                field[name + "Label"] = book.cell(table, row, column, field[name])
            if field["beforeLabel"] == field["afterLabel"] and field["before"] != field["after"]:
                field["afterLabel"] = tr("Different content")
    for source in result["sources"]:
        source["label"] = tr("Published project") if _GENERATED.search(source["project"]) else source["project"]
    return result
