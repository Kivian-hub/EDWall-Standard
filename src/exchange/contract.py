"""Logical exchange package, version 1.0.0. No filesystem or database writes."""

import json
import re
from pathlib import Path

VERSION = "1.0.0"
PATH = Path(__file__).resolve().parents[2] / "schemas" / "exchange" / VERSION / "schema.json"
SPEC = json.loads(PATH.read_text(encoding="utf-8"))
TABLES = SPEC["tables"]


class PackageError(ValueError):
    """The caller must reject the entire package."""


def columns(name):
    return {**SPEC["common"], **TABLES[name]["columns"]}


def valid(value, kind):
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
    return value in SPEC["enums"][kind]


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


def schema_rows(package_id):
    """Derive the package dictionary from the trusted schema, including its own fields."""
    for name, spec in TABLES.items():
        constraints = {k: v for k, v in spec.items() if k not in ("columns", "primary")}
        for pos, (field, kind) in enumerate(columns(name).items(), 1):
            primary = spec["primary"]
            rules = dict(constraints) if pos == 1 else {}
            base = kind.removesuffix("?")
            if base in SPEC["enums"]:
                rules["enum"] = SPEC["enums"][base]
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


def check_keys(name, rows):
    spec = TABLES[name]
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
            if not valid(row[field], kind):
                raise PackageError(f"{where}.{field}: expected {kind}, got {row[field]!r}")
        for key, values in zip(keys, seen):
            value = tuple(row[k] for k in key)
            if value in values:
                raise PackageError(f"{where}: duplicate {key} = {value!r}")
            values.add(value)
        index[tuple(row[k] for k in spec["primary"])] = row
    return index


def check_links(name, row, indexes, where):
    spec = TABLES[name]
    for field, ref in spec.get("refs", {}).items():
        value = row[field]
        if value is None:
            continue
        table, column = ref.split(".")
        if TABLES[table]["primary"] != [column]:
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
        if name == "Overrides" and row["field"] not in TABLES[table]["columns"]:
            raise PackageError(f"{where}.field: unknown {table}.{row['field']}")
    group = spec.get("exactly_one")
    if group and sum(row[k] is not None for k in group) != 1:
        raise PackageError(f"{where}: expected exactly one of {group}")


def validate(package):
    """Validate one decoded package without modifying it. Fail on the first error."""
    if not isinstance(package, dict):
        raise PackageError("Package: expected named tables")
    check_names(package, TABLES, "Package")
    indexes = {}
    for name in TABLES:
        if not isinstance(package[name], list):
            raise PackageError(f"{name}: expected list of rows")
        indexes[name] = check_keys(name, package[name])

    manifest = package["Manifest"]
    check_names([row["table_name"] for row in manifest], TABLES, "Manifest")
    header = manifest[0]
    if header["schema_version"] != VERSION:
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
    expected = {(r["table_name"], r["column_name"]): r for r in schema_rows(package_id)}
    check_names(indexes["Schema"], expected, "Schema")
    for key, row in expected.items():
        if indexes["Schema"][key] != row:
            raise PackageError(f"Schema: modified definition of {key}")
