# EDWall contributors, Apache-2.0. Adapted for in-package exchange.

"""Pinned Standard dictionaries and native package inspection."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .validation import DECIMAL, digest, parse, require

from .tabular import read_tables

DICTIONARIES = Path(__file__).with_name("dictionaries")
VERSIONS = ("1.0.0", "1.1.0", "2.0.0")
EDWALL_3D = "1.1.0"
IDENTITY_FIELDS = ("package_id", "project_id", "revision", "schema_version", "profile", "profile_version")


@dataclass(frozen=True)
class StandardInput:
    project_id: str
    revision: str
    schema_version: str
    profile: str
    profile_version: str
    package_id: str
    file_sha256: str
    logical_sha256: str
    publication_sha256: str | None
    tables: dict


def _dictionary(version):
    return json.loads((DICTIONARIES / f"standard-{version}.json").read_bytes())


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _cell(text, kind, enums, at):
    require(isinstance(text, str) and text, at, kind)
    base = kind.removesuffix("?")
    if text == r"\N":
        require(kind.endswith("?"), at, kind)
        return None
    if base in ("positive", "count"):
        require(re.fullmatch(r"0|[1-9][0-9]{0,15}", text), at, base)
        value = int(text)
        require(value <= 2**53 - 1 and (base == "count" or value > 0), at, base)
        return value
    if base == "boolean":
        require(text in ("false", "true"), at, base)
        return text == "true"
    if text == r"\E":
        value = ""
    elif text.startswith("\\\\"):
        value = text[1:]
    else:
        require(not text.startswith("\\"), at, "encoded text")
        value = text
    if base == "key":
        require(value, at, base)
    elif base == "decimal":
        require(re.fullmatch(DECIMAL, value), at, base)
    elif base != "text":
        require(value in enums[base], at, base)
    return value


def _typed_tables(raw_tables, schema, definitions):
    tables, indexes = {}, {}
    for name, definition in definitions.items():
        columns = {"package_id": "key", **definition["columns"]}
        raw = raw_tables[name]
        require(raw and raw[0] == list(columns), "standard." + name + ".headers", "ordered dictionary columns",
                "DICTIONARY_MISMATCH")
        rows, index = [], {}
        unique = [definition["primary"], *definition.get("unique", ())]
        seen = [set() for fields in unique]
        for i, raw_row in enumerate(raw[1:], start=2):
            at = f"standard.{name}[{i}]"
            require(len(raw_row) == len(columns), at, "all cells")
            row = {field: _cell(value, kind, schema["enums"], at + "." + field)
                   for (field, kind), value in zip(columns.items(), raw_row)}
            for fields, previous in zip(unique, seen):
                identity = tuple(row[field] for field in fields)
                require(identity not in previous, at, "unique keys")
                previous.add(identity)
            index[tuple(row[field] for field in definition["primary"])] = row
            rows.append(row)
        tables[name], indexes[name] = rows, index
    return tables, indexes


def _check_schema(index, schema, package_id):
    expected = {}
    for name, definition in schema["tables"].items():
        columns = {"package_id": "key", **definition["columns"]}
        primary = definition["primary"]
        for position, (column, kind) in enumerate(columns.items(), 1):
            base = kind.removesuffix("?")
            constraints = {k: v for k, v in definition.items() if k not in ("columns", "primary")} if position == 1 else {}
            if base in schema["enums"]:
                constraints["enum"] = schema["enums"][base]
            expected[name, column] = {
                "package_id": package_id, "table_name": name, "column_name": column,
                "position": position, "type": base, "nullable": kind.endswith("?"),
                "key_position": primary.index(column) + 1 if column in primary else None,
                "constraints": _json(constraints) if constraints else None,
            }
    require(index == expected, "standard.Schema", "pinned column dictionary", "DICTIONARY_MISMATCH")


def _check_references(tables, indexes, definitions, package_id):
    for name, rows in tables.items():
        definition = definitions[name]
        for i, row in enumerate(rows, start=2):
            at = f"standard.{name}[{i}]"
            require(row["package_id"] == package_id, at, "same package ID")
            for field, reference in definition.get("refs", {}).items():
                value = row[field]
                if value is None:
                    continue
                table = reference.split(".")[0]
                target = indexes[table].get((value,))
                require(target is not None, at + "." + field, "existing reference")
                role = definition.get("roles", {}).get(field)
                if role:
                    expected_role = row[role[1:]] if role.startswith("@") else role
                    require(target["role"] == expected_role, at + "." + field, "matching role")
            if "targets" in definition:
                table = row["target_table"]
                require(table in definition["targets"] and (row["target_id"],) in indexes[table],
                        at + ".target_id", "existing allowed target")
                if name == "Overrides":
                    require(row["field"] in definitions[table]["columns"], at + ".field", "existing column")
            if "exactly_one" in definition:
                require(sum(row[field] is not None for field in definition["exactly_one"]) == 1,
                        at, "exactly one value")


def _logical_digest(tables):
    hashes = [digest(_json([name, {k: v for k, v in row.items() if k != "package_id"}]).encode("utf-8"))
              for name, rows in tables.items() for row in rows]
    return digest("".join(sorted(hashes)).encode("ascii"))


def _check_publication(tables, indexes, header):
    chunks = sorted(tables["StandardSnapshot"], key=lambda row: row["position"])
    require(chunks and all(row["position"] == i and 0 < len(row["payload"]) <= 12000
                           for i, row in enumerate(chunks, 1)), "standard.StandardSnapshot", "complete chunks")
    raw = "".join(row["payload"] for row in chunks).encode("utf-8")
    checksum = digest(raw)
    require(indexes["Sources"].get(("project",), {}).get("checksum") == checksum,
            "standard.StandardSnapshot", "pinned publication digest", "DIGEST_MISMATCH")
    publication = parse(raw)
    require(isinstance(publication, dict) and isinstance(publication.get("publication"), dict),
            "standard.StandardSnapshot", "publication identity")
    event = publication["publication"]
    require((publication.get("project"), publication.get("revision"), event.get("revision"), event.get("state")) ==
            (header["project_id"], header["revision"], header["revision"], "published"),
            "standard.StandardSnapshot", "published revision")
    require(isinstance(publication.get("standard"), str) and
            isinstance(parse(publication["standard"].encode("utf-8")), dict) and
            isinstance(publication.get("catalog"), dict), "standard.StandardSnapshot", "standard and catalog")
    positions = {}
    for row in tables["ClassRules"]:
        positions.setdefault(row["class_id"], []).append(row["position"])
        require(row["dialect"] == "ECMAScript" and row["match_mode"] == "full" and row["case_sensitive"] and
                bool(row["expression"]) != bool(row["limitation"]) and
                row["limitation"] in (None, "length", "dialect") and len(row["expression"] or "") <= 2048,
                "standard.ClassRules", "supported mask or declared limitation")
    require(all(sorted(group) == list(range(1, len(group) + 1)) for group in positions.values()),
            "standard.ClassRules", "contiguous mask positions")
    return checksum


def inspect_standard(raw, file_format, *, expected_version, expected_project=None):
    """Inspect one native profile explicitly selected by the receiver.

    E03 consumers must request 1.1.0. A Synapse 2.0.0 experiment must request
    its own version. This API locates a native publication; it does not activate it.
    """
    require(expected_version in VERSIONS, "standard.version", "supported native version", "UNSUPPORTED_SCHEMA")
    raw_tables = read_tables(raw, file_format)
    for version in VERSIONS:
        schema = _dictionary(version)
        if raw_tables.keys() == schema["tables"].keys():
            require(version == expected_version, "standard.version", "selected native version", "UNSUPPORTED_SCHEMA")
            break
    else:
        require(False, "standard.tables", "all dictionary tables including empty tables", "DICTIONARY_MISMATCH")

    definitions = schema["tables"]
    tables, indexes = _typed_tables(raw_tables, schema, definitions)
    manifest = indexes["Manifest"]
    require({(name,) for name in definitions} == manifest.keys(), "standard.Manifest", "one row per table")
    header = manifest["Manifest",]
    package_id = header["package_id"]
    require(header["schema_version"] == version, "standard.version", "dictionary version", "UNSUPPORTED_SCHEMA")
    if version in (EDWALL_3D, "2.0.0"):
        profile = ("EDWall-3D", "1") if version == EDWALL_3D else ("Synapse", "2")
        require((header["profile"], header["profile_version"]) == profile, "standard.profile", "selected profile",
                "UNSUPPORTED_SCHEMA")
    if expected_project is not None:
        require(header["project_id"] == expected_project, "standard.project", "selected project", "PROJECT_MISMATCH")
    for (name,), row in manifest.items():
        require(all(row[field] == header[field] for field in IDENTITY_FIELDS), "standard.Manifest", "one package identity")
        require(row["row_count"] == len(tables[name]), "standard.Manifest.row_count", "matching table count")
    _check_schema(indexes["Schema"], schema, package_id)
    _check_references(tables, indexes, definitions, package_id)
    logical_sha = _logical_digest(tables)
    if version in (EDWALL_3D, "2.0.0"):
        require(logical_sha == package_id, "standard.package_id", "typed package fingerprint", "DIGEST_MISMATCH")
    publication_sha = _check_publication(tables, indexes, header) if version == EDWALL_3D else None
    return StandardInput(header["project_id"], header["revision"], version, header["profile"],
                         header["profile_version"], package_id, digest(raw), logical_sha, publication_sha, tables)
