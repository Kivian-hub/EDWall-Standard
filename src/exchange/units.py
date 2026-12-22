"""Canonical CSV/XLSX tables for the units contract, version 1.0.0."""
from pathlib import Path
import csv
import json

from src.exchange.contract import PackageError, decode_cell, encode_cell
from src.model.units import (
    PropertyUnitSpec, QuantityKind, Unit, UnitAlias, UnitError, UnitRegistry,
    ValueRecord,
)

PATH = Path(__file__).resolve().parents[2] / "schemas" / "units" / "1.0.0" / "schema.json"
SPEC = json.loads(PATH.read_text(encoding="utf-8"))
TABLES = SPEC["tables"]
NAMES = tuple(TABLES)


def columns(name):
    return TABLES[name]["columns"]


def export_rows(registry):
    return {
        "QuantityKinds": [dict(
            id=k.id, code=k.code, name_en=k.name_en, name_ru=k.name_ru,
            dimension=k.dimension, base_unit_id=k.base_unit_id,
            semantic=k.semantic or None, scope=k.scope, origin=k.origin,
            version=k.version, status=k.status)
            for k in sorted(registry.kinds.values(), key=lambda row: row.id)],
        "Units": [dict(
            id=u.id, code=u.code, symbol=u.symbol, name_en=u.name_en,
            name_ru=u.name_ru, quantity_kind_id=u.quantity_kind_id,
            dimension=u.dimension, scale=u.scale, offset=u.offset,
            semantic=u.semantic or None, scope=u.scope, origin=u.origin,
            version=u.version, status=u.status)
            for u in sorted(registry.units.values(), key=lambda row: row.id)],
        "UnitAliases": [dict(
            id=a.id, alias=a.alias, unit_id=a.unit_id, scope=a.scope)
            for a in sorted(registry.alias_records.values(), key=lambda row: row.id)],
        "PropertyUnitSpecs": [dict(
            id=p.id, attribute_code=p.attribute_code,
            quantity_kind_id=p.quantity_kind_id,
            allowed_units="|".join(p.allowed_units),
            preferred_unit_id=p.preferred_unit_id,
            minimum=p.minimum or None, maximum=p.maximum or None,
            precision=p.precision, rounding=p.rounding or None,
            conversion_version=p.conversion_version,
            exception_reason=p.exception_reason or None)
            for p in sorted(registry.properties.values(), key=lambda row: row.id)],
        "UnitValues": [dict(
            id=v.id, attribute_code=v.attribute_code,
            original_value=v.original_value, original_unit_id=v.original_unit_id,
            normalized_value=v.normalized_value,
            normalized_unit_id=v.normalized_unit_id,
            formula=v.formula, conversion_version=v.conversion_version,
            rounded=v.rounded)
            for v in sorted(registry.values.values(), key=lambda row: row.id)],
        "UnitExceptions": [dict(
            id=e["id"], from_kind=e["from_kind"], to_kind=e["to_kind"],
            reason=e["reason"], author=e.get("author") or None,
            registry_version=e["registry_version"])
            for e in sorted(registry.exceptions, key=lambda row: row["id"])],
    }


def _check_shape(tables, encoded):
    if not isinstance(tables, dict) or set(tables) != set(NAMES):
        raise PackageError(f"Units: missing or unexpected tables {sorted(set(tables or {}) - set(NAMES))}")
    decoded = {}
    for name in NAMES:
        fields = columns(name)
        rows = tables[name]
        if not isinstance(rows, list):
            raise PackageError(f"{name}: expected list of rows")
        result, seen = [], set()
        key = TABLES[name]["primary"]
        for pos, row in enumerate(rows, 1):
            where = f"{name}[{pos}]"
            if not isinstance(row, dict) or set(row) != set(fields):
                raise PackageError(f"{where}: expected fields {list(fields)}")
            typed = {}
            for field, kind in fields.items():
                try:
                    cell = row[field]
                    typed[field] = decode_cell(cell if encoded else encode_cell(cell, kind), kind)
                except ValueError as exc:
                    raise PackageError(f"{where}.{field}: {exc}") from exc
            identity = tuple(typed[field] for field in key)
            if identity in seen:
                raise PackageError(f"{where}: duplicate {key} = {identity!r}")
            seen.add(identity)
            result.append(typed)
        decoded[name] = result
    return decoded


def import_rows(tables, *, encoded=True):
    tables = _check_shape(tables, encoded)
    versions = {row["conversion_version"] for row in tables["PropertyUnitSpecs"]}
    versions.update(row["conversion_version"] for row in tables["UnitValues"])
    versions.update(row["registry_version"] for row in tables["UnitExceptions"])
    if len(versions) > 1:
        raise PackageError(f"Units: mixed conversion versions {sorted(versions)}")
    registry = UnitRegistry(next(iter(versions), "1"))
    try:
        for row in tables["QuantityKinds"]:
            registry.add_kind(QuantityKind(
                id=row["id"], code=row["code"], name_en=row["name_en"],
                name_ru=row["name_ru"], dimension=row["dimension"],
                base_unit_id=row["base_unit_id"],
                semantic=row["semantic"] or "", scope=row["scope"],
                origin=row["origin"], version=row["version"], status=row["status"]))
        for row in tables["Units"]:
            registry.add_unit(Unit(
                id=row["id"], code=row["code"], symbol=row["symbol"],
                name_en=row["name_en"], name_ru=row["name_ru"],
                quantity_kind_id=row["quantity_kind_id"],
                dimension=row["dimension"], scale=row["scale"], offset=row["offset"],
                semantic=row["semantic"] or "", scope=row["scope"],
                origin=row["origin"], version=row["version"], status=row["status"]))
        for row in tables["UnitAliases"]:
            registry.add_alias(row["id"], row["alias"], row["unit_id"], row["scope"])
        for row in tables["UnitExceptions"]:
            created = registry.add_exception(row["from_kind"], row["to_kind"],
                                             row["reason"], row["author"] or "")
            if created["id"] != row["id"]:
                raise PackageError("UnitExceptions: id mismatch")
        for row in tables["PropertyUnitSpecs"]:
            registry.add_property(PropertyUnitSpec(
                id=row["id"], attribute_code=row["attribute_code"],
                quantity_kind_id=row["quantity_kind_id"],
                allowed_units=tuple(row["allowed_units"].split("|")),
                preferred_unit_id=row["preferred_unit_id"],
                minimum=row["minimum"] or "", maximum=row["maximum"] or "",
                precision=row["precision"], rounding=row["rounding"] or "",
                conversion_version=row["conversion_version"],
                exception_reason=row["exception_reason"] or ""))
        for row in tables["UnitValues"]:
            registry.add_value_record(ValueRecord(
                id=row["id"], attribute_code=row["attribute_code"],
                original_value=row["original_value"],
                original_unit_id=row["original_unit_id"],
                normalized_value=row["normalized_value"],
                normalized_unit_id=row["normalized_unit_id"],
                formula=row["formula"],
                conversion_version=row["conversion_version"],
                rounded=row["rounded"]))
    except UnitError as exc:
        raise PackageError(str(exc)) from exc
    return registry


def _encoded_rows(name, rows):
    fields = columns(name)
    yield list(fields)
    for row in rows:
        yield [encode_cell(row[field], kind) for field, kind in fields.items()]


def write_csv(registry, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    data = export_rows(registry)
    for name in NAMES:
        with (folder / (name + ".csv")).open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerows(_encoded_rows(name, data[name]))
    return folder


def read_csv(folder):
    folder = Path(folder)
    files = {path.name for path in folder.iterdir() if path.is_file()}
    expected = {name + ".csv" for name in NAMES}
    if files != expected:
        raise PackageError(f"CSV: missing {sorted(expected - files)}, unexpected {sorted(files - expected)}")
    tables = {}
    for name in NAMES:
        with (folder / (name + ".csv")).open("r", encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            rows = list(reader)
        fields = list(columns(name))
        if not rows or rows[0] != fields:
            raise PackageError(f"{name}: incorrect headings or field order")
        for pos, row in enumerate(rows[1:], 1):
            if len(row) != len(fields):
                raise PackageError(f"{name}[{pos}]: incorrect field count")
        tables[name] = [dict(zip(fields, row)) for row in rows[1:]]
    return import_rows(tables)


def write_xlsx(registry, path):
    import xlsxwriter
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = export_rows(registry)
    options = {"strings_to_formulas": False, "strings_to_urls": False}
    with xlsxwriter.Workbook(str(path), options) as book:
        for name in NAMES:
            sheet = book.add_worksheet(name)
            sheet.set_column(0, len(columns(name)) - 1, 22)
            for i, row in enumerate(_encoded_rows(name, data[name])):
                for j, value in enumerate(row):
                    sheet.write_string(i, j, value)
    return path


def read_xlsx(path):
    from openpyxl import load_workbook
    with Path(path).open("rb") as stream:
        book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
        try:
            if tuple(book.sheetnames) != NAMES:
                raise PackageError(f"XLSX: expected sheets {list(NAMES)}")
            tables = {}
            for name in NAMES:
                sheet = book[name]
                sheet.reset_dimensions()
                rows = []
                for pos, row in enumerate(sheet.rows, 1):
                    if any(cell.data_type != "s" for cell in row):
                        raise PackageError(f"{name}[{pos}]: plain text without formulas required")
                    rows.append([cell.value for cell in row])
                fields = list(columns(name))
                if not rows or rows[0] != fields:
                    raise PackageError(f"{name}: incorrect headings or field order")
                for pos, row in enumerate(rows[1:], 1):
                    if len(row) != len(fields):
                        raise PackageError(f"{name}[{pos}]: incorrect field count")
                tables[name] = [dict(zip(fields, row)) for row in rows[1:]]
            return import_rows(tables)
        finally:
            book.close()
