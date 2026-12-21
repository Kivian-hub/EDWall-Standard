"""Logical exchange packages, versions 1.0.0 and 2.0.0. No filesystem or database writes."""

import json
import re
from pathlib import Path

VERSION = "1.0.0"
PATH = Path(__file__).resolve().parents[2] / "schemas" / "exchange" / VERSION / "schema.json"
SPEC = json.loads(PATH.read_text(encoding="utf-8"))
TABLES = SPEC["tables"]


class PackageError(ValueError):
    """The caller must reject the entire package."""


EXTENDED = "2.0.0"
EXTRA = {
    "Definitions": dict(primary=["id"], columns=dict(id="key", kind="key", payload="key")),
    "DefinitionChunks": dict(
        primary=["id"], unique=[["definition_id", "position"]],
        columns=dict(id="key", definition_id="key", position="positive", payload="key"),
        refs=dict(definition_id="Definitions.id")),
    "ClassProperties": dict(
        primary=["id"], unique=[["class_id", "attribute_id"]],
        columns=dict(id="key", class_id="key", role="role", attribute_id="key",
                     assigned_at_id="key", definition_id="key"),
        refs=dict(class_id="Classes.id", assigned_at_id="Classes.id", attribute_id="Attributes.id",
                  definition_id="Definitions.id"),
        roles=dict(class_id="@role", assigned_at_id="@role")),
    "ClassTemplates": dict(
        primary=["id"], unique=[["class_id", "position"], ["class_id", "template_id"]],
        columns=dict(id="key", class_id="key", role="role", assigned_at_id="key", assignment_id="key",
                     template_id="key", position="positive", purpose="purpose", expression="key?",
                     limitation="key?"),
        refs=dict(class_id="Classes.id", assigned_at_id="Classes.id", assignment_id="Definitions.id",
                  template_id="Definitions.id"),
        roles=dict(class_id="@role", assigned_at_id="@role")),
    "TemplateParts": dict(
        primary=["id"], unique=[["owner_id", "position"], ["owner_id", "occurrence_id"]],
        columns=dict(id="key", owner_id="key", position="positive", occurrence_id="key", element_id="key",
                     attribute_id="key?", sequence_id="key?", sequence_scope="key?", settings="key"),
        refs=dict(owner_id="ClassTemplates.id", occurrence_id="Definitions.id", element_id="Definitions.id",
                  attribute_id="Attributes.id")),
}
ALL_TABLES = TABLES | EXTRA
LAB_SPEC = dict(SPEC, version=EXTENDED, tables=ALL_TABLES, enums=dict(
    SPEC["enums"], role=[*SPEC["enums"]["role"], "general"], profile=["Synapse"],
    purpose=["None", "Validation", "Allocation", "Validation Allocation"]))


def specification(version):
    if version == EXTENDED:
        return LAB_SPEC
    if version == VERSION:
        return SPEC
    raise PackageError(f"Unsupported schema {version}")


def version_of(names):
    return EXTENDED if EXTRA.keys() & set(names) else VERSION


def columns(name):
    return {**SPEC["common"], **ALL_TABLES[name]["columns"]}


def valid(value, kind, schema=None):
    if value is None:
        return kind.endswith("?")
    kind = kind.removesuffix("?")
    if kind in ("positive", "count"):
        return type(value) is int and value >= (1 if kind == "positive" else 0)
    if kind == "boolean":
        return type(value) is bool
    if not isinstance(value, str):
        return False
    if kind == "text":
        return True
    if kind == "key":
        return value != ""
    if kind == "decimal":
        return re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", value) is not None
    if schema is None:
        schema = SPEC if kind == "profile" else LAB_SPEC
    return value in schema["enums"][kind]


def encode_cell(value, kind):
    """Canonical logical cell text before CSV quoting or XLSX string storage."""
    if not valid(value, kind):
        raise PackageError(f"Invalid {kind}: {value!r}")
    if value is None:
        return r"\N"
    if value == "":
        return r"\E"
    if type(value) is bool:
        return "true" if value else "false"
    text = str(value)
    return "\\" + text if text.startswith("\\") else text


def decode_cell(text, kind):
    if not isinstance(text, str) or not text:
        raise PackageError(f"Missing cell for {kind}")
    if text == r"\N":
        value = None
    elif text == r"\E":
        value = ""
    elif text.startswith("\\\\"):
        value = text[1:]
    elif kind.rstrip("?") in ("positive", "count") and re.fullmatch("[0-9]+", text):
        value = int(text)
    elif kind.rstrip("?") == "boolean":
        value = text == "true"
    else:
        value = text
    if encode_cell(value, kind) != text:
        raise PackageError(f"Noncanonical {kind}: {text!r}")
    return value


def schema_rows(package_id, version=VERSION):
    """Derive the package dictionary from the trusted schema, including its own fields."""
    schema = specification(version)
    for name, spec in schema["tables"].items():
        constraints = {k: v for k, v in spec.items() if k not in ("columns", "primary")}
        for pos, (field, kind) in enumerate(columns(name).items(), 1):
            primary = spec["primary"]
            rules = dict(constraints) if pos == 1 else {}
            base = kind.removesuffix("?")
            if base in schema["enums"]:
                rules["enum"] = schema["enums"][base]
            yield {
                "package_id": package_id, "table_name": name, "column_name": field,
                "position": pos, "type": base, "nullable": kind.endswith("?"),
                "key_position": primary.index(field) + 1 if field in primary else None,
                "constraints": json.dumps(rules, sort_keys=True, separators=(",", ":")) if rules else None,
            }


def check_names(actual, wanted, where):
    missing = sorted(set(wanted) - set(actual))
    extra = sorted(set(actual) - set(wanted))
    if missing or extra:
        raise PackageError(f"{where}: missing {missing}, unexpected {extra}")


def check_keys(name, rows, schema=SPEC):
    spec = ALL_TABLES[name]
    fields = columns(name)
    keys = [spec["primary"], *spec.get("unique", [])]
    seen = [set() for _ in keys]
    index = {}
    for i, row in enumerate(rows, 1):
        where = f"{name}[{i}]"
        if not isinstance(row, dict):
            raise PackageError(f"{where}: expected row")
        check_names(row, fields, where)
        for field, kind in fields.items():
            if not valid(row[field], kind, schema):
                raise PackageError(f"{where}.{field}: expected {kind}, got {row[field]!r}")
        for key, values in zip(keys, seen):
            value = tuple(row[k] for k in key)
            if value in values:
                raise PackageError(f"{where}: duplicate {key} = {value!r}")
            values.add(value)
        index[tuple(row[k] for k in spec["primary"])] = row
    return index


def check_links(name, row, indexes, where):
    spec = ALL_TABLES[name]
    for field, ref in spec.get("refs", {}).items():
        value = row[field]
        if value is None:
            continue
        table, column = ref.split(".")
        if ALL_TABLES[table]["primary"] != [column]:
            raise PackageError(f"{name}.{field}: invalid schema reference {ref}")
        target = indexes[table].get((value,))
        if target is None:
            raise PackageError(f"{where}.{field}: missing {ref} = {value!r}")
        role = spec.get("roles", {}).get(field)
        if role:
            expected = row[role[1:]] if role.startswith("@") else role
            if target["role"] != expected:
                raise PackageError(f"{where}.{field}: {value!r} requires role {expected}")
    if "targets" in spec:
        table, key = row["target_table"], row["target_id"]
        if table not in spec["targets"] or (key,) not in indexes[table]:
            raise PackageError(f"{where}.target_id: invalid {table}.{key}")
        if name == "Overrides" and row["field"] not in ALL_TABLES[table]["columns"]:
            raise PackageError(f"{where}.field: unknown {table}.{row['field']}")
    group = spec.get("exactly_one")
    if group and sum(row[k] is not None for k in group) != 1:
        raise PackageError(f"{where}: expected exactly one of {group}")


def validate(package):
    """Validate one decoded package without modifying it. Fail on the first error."""
    if not isinstance(package, dict):
        raise PackageError("Package: expected named tables")
    version = version_of(package)
    schema = specification(version)
    tables = schema["tables"]
    check_names(package, tables, "Package")
    indexes = {}
    for name in tables:
        if not isinstance(package[name], list):
            raise PackageError(f"{name}: expected list of rows")
        indexes[name] = check_keys(name, package[name], schema)

    manifest = package["Manifest"]
    check_names([row["table_name"] for row in manifest], tables, "Manifest")
    header = manifest[0]
    if version == EXTENDED and (header["profile"], header["profile_version"]) != ("Synapse", "2"):
        raise PackageError("Manifest: expected Synapse profile 2")
    if header["schema_version"] != version:
        raise PackageError(f"Manifest: unsupported schema {header['schema_version']}")
    for row in manifest:
        name = row["table_name"]
        for field in ("package_id", "project_id", "revision", "schema_version", "profile", "profile_version"):
            if row[field] != header[field]:
                raise PackageError(f"Manifest[{name}]: inconsistent {field}")
    package_id = header["package_id"]
    for name, rows in package.items():
        for i, row in enumerate(rows, 1):
            where = f"{name}[{i}]"
            if row["package_id"] != package_id:
                raise PackageError(f"{where}: mixed package_id")
            check_links(name, row, indexes, where)

    for entry in manifest:
        name = entry["table_name"]
        if entry["row_count"] != len(package[name]):
            raise PackageError(f"Manifest[{name}]: wrong row_count")
    expected = {(r["table_name"], r["column_name"]): r for r in schema_rows(package_id, version)}
    check_names(indexes["Schema"], expected, "Schema")
    for key, row in expected.items():
        if indexes["Schema"][key] != row:
            raise PackageError(f"Schema: modified definition of {key}")
    if version == EXTENDED:
        from src.exchange.extended import verify
        verify(package)
