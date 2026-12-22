"""ST-02 units model: conversion, rounding, versions, refusals and exchange."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from src.exchange.contract import PackageError
from src.exchange.units import (
    TABLES, export_rows, import_rows, read_csv, read_xlsx, write_csv, write_xlsx,
)
from src.model.units import (
    PropertyUnitSpec, QuantityKind, Unit, UnitError, format_display, parse_canonical,
    parse_display,
)
from tests.fixtures.release13.graph_fixture import load, unit_fixture

ROOT = Path(__file__).resolve().parents[2]


class UnitsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = load("units_scenario.json")

    def setUp(self):
        self.registry = unit_fixture()

    def call_conversion(self, case):
        if case.get("normalize"):
            return self.registry.normalize(
                case["value"], case["from"], quantity_kind=case.get("quantity_kind"),
                precision=case.get("precision"), rounding=case.get("rounding"))
        return self.registry.convert(
            case["value"], case["from"], case["to"],
            quantity_kind=case.get("quantity_kind"),
            conversion_version=case.get("conversion_version"),
            precision=case.get("precision"), rounding=case.get("rounding"))

    def test_exact_conversions_and_formulas(self):
        self.assertTrue(self.scenario["synthetic"])
        for case in self.scenario["conversions"]:
            with self.subTest(case=case["id"]):
                result = self.call_conversion(case)
                expected = case["expected"]
                self.assertEqual(result.value, expected["value"])
                self.assertEqual(result.unit_id, expected["unit_id"])
                self.assertEqual(result.formula, expected["formula"])
                self.assertEqual(result.exact, expected["exact"])
                self.assertEqual(result.rounded, expected["rounded"])
                self.assertEqual(result.conversion_version, self.scenario["version"])
        # Synthetic acceptance example: 1 l/s -> 3.6 m3/h, °C/K and difference.
        self.assertEqual(self.registry.convert("1", "л/с", "м³/ч").value, "3.6")
        self.assertEqual(self.registry.convert("0", "U-C-ABS", "U-K-ABS").value, "273.15")
        self.assertEqual(self.registry.convert("10", "U-C-DIFF", "U-K-DIFF").value, "10")
        self.assertEqual(self.registry.convert("1", "U-KWH", "U-J").value, "3600000")

    def test_refusals(self):
        for case in self.scenario["refusals"]:
            with self.subTest(case=case["id"]):
                with self.assertRaises(UnitError) as caught:
                    if "add_alias" in case:
                        self.registry.add_alias(*case["add_alias"])
                    elif "add_exception" in case:
                        self.registry.add_exception(*case["add_exception"])
                    elif "store_value" in case:
                        item = case["store_value"]
                        self.registry.store_value(item["id"], item["attribute"],
                                                  item["value"], item["unit"])
                    elif "delete_unit" in case:
                        self.registry.delete_unit(case["delete_unit"])
                    elif "revise_unit" in case:
                        item = dict(case["revise_unit"])
                        unit_id = item.pop("id")
                        if "new_id" in item:
                            item = {"id": item["new_id"]}
                        self.registry.revise_unit(unit_id, **item)
                    else:
                        self.call_conversion(case)
                self.assertEqual(caught.exception.code, case["expected"])

    def test_display_and_canonical_encoding(self):
        exchange = self.scenario["exchange"]
        self.assertEqual(format_display("3.6", "ru-RU"), exchange["local_display"]["ru"])
        self.assertEqual(format_display("3.6", "en"), exchange["local_display"]["en"])
        self.assertEqual(parse_display("3,6", "ru-RU"), parse_canonical("3.6"))
        with self.assertRaises(UnitError) as caught:
            parse_display("3,6", "en")
        self.assertEqual(caught.exception.code, "INVALID_VALUE")
        with self.assertRaises(UnitError) as caught:
            parse_canonical("3,6")
        self.assertEqual(caught.exception.code, "INVALID_VALUE")
        for bad in ("01", "1.", ".5", "+1", "1e3", "NaN", ""):
            with self.assertRaises(UnitError):
                parse_canonical(bad)

    def test_stored_values_keep_originals(self):
        for case in self.scenario["values"]:
            with self.subTest(case=case["id"]):
                record = self.registry.store_value(case["id"], case["attribute"],
                                                   case["value"], case["unit"])
                expected = case["expected"]
                self.assertEqual(record.original_value, expected["original"])
                self.assertEqual(record.original_unit_id, expected["original_unit"])
                self.assertEqual(record.normalized_value, expected["normalized"])
                self.assertEqual(record.normalized_unit_id, expected["normalized_unit"])
                self.assertEqual(record.formula, expected["formula"])
                self.assertEqual(record.rounded, expected["rounded"])
                self.assertEqual(self.registry.display(record, "ru-RU"),
                                 expected["display_ru"])
                self.assertEqual(self.registry.display(record, "en"),
                                 expected["display_en"])

    def test_explicit_exception_requires_reason(self):
        bad = PropertyUnitSpec(
            id="P-BAD", attribute_code="TORQUE2", quantity_kind_id="Q-TORQUE",
            allowed_units=("U-J",), preferred_unit_id="U-J", conversion_version="1",
            exception_reason="")
        with self.assertRaises(UnitError) as caught:
            self.registry.add_property(bad)
        self.assertEqual(caught.exception.code, "EXCEPTION_REASON_REQUIRED")
        good = PropertyUnitSpec(
            id="P-TORQUE-2", attribute_code="TORQUE2", quantity_kind_id="Q-TORQUE",
            allowed_units=("U-J",), preferred_unit_id="U-J", conversion_version="1",
            exception_reason="Synthetic explicit report exception")
        self.registry.add_property(good)
        record = self.registry.store_value("V-TORQUE", "TORQUE2", "2", "U-J")
        self.assertEqual(record.normalized_value, "2")
        self.assertEqual(self.registry.exceptions[0]["reason"],
                         "Synthetic legacy dimension-only report")
        for row in self.registry.exceptions:
            self.assertTrue(row["reason"].strip())

    def test_versions_preserve_identifiers(self):
        clone = self.registry.clone_revision(self.scenario["versions"]["new_version"])
        self.assertEqual(sorted(clone.units), sorted(self.scenario["versions"]["preserved_unit_ids"]))
        self.assertEqual(sorted(clone.kinds), sorted(self.registry.kinds))
        self.assertEqual([p.id for p in clone.properties.values()],
                         [p.id for p in self.registry.properties.values()])
        self.assertEqual(clone.convert("36", "U-M3H", "U-LS").value, "10")
        with self.assertRaises(UnitError) as caught:
            clone.convert("1", "U-M3H", "U-LS", conversion_version="1")
        self.assertEqual(caught.exception.code, "CONVERSION_VERSION_MISMATCH")
        with self.assertRaises(UnitError) as caught:
            clone.store_value("V-NEW", "FLOW", "1", "U-M3H")
        self.assertEqual(caught.exception.code, self.scenario["exchange"]["version_mismatch"])
        # Editing metadata keeps the id; stored records and older rows do not change.
        stored = self.registry.store_value("V-META", "FLOW", "0.01", "U-M3S")
        before_snapshot = self.registry.snapshot()
        updated = self.registry.revise_unit("U-M3S", symbol="м³/с (new)", version="2")
        self.assertEqual(updated.id, "U-M3S")
        self.assertEqual(self.registry.values["V-META"], stored)
        self.assertEqual(stored.original_unit_id, "U-M3S")
        self.assertEqual(stored.normalized_value, "36.00")
        changed = self.registry.rows()
        self.assertEqual(changed["UnitValues"], json.loads(before_snapshot)["UnitValues"])
        self.assertNotEqual(changed["Units"], json.loads(before_snapshot)["Units"])
        # Unused units may be deleted; a used one is controlled.
        self.registry.add_unit(Unit(
            id="U-EXTRA", code="EXTRA", symbol="x", name_en="Extra",
            name_ru="Доп.", quantity_kind_id="Q-FLOW", dimension="L^3 T^-1"))
        self.registry.delete_unit("U-EXTRA")
        self.assertNotIn("U-EXTRA", self.registry.units)
        self.registry.add_unit(Unit(
            id="U-RET", code="RET", symbol="r", name_en="Retired",
            name_ru="Выведенная", quantity_kind_id="Q-FLOW", dimension="L^3 T^-1"))
        self.registry.retire_unit("U-RET")
        with self.assertRaises(UnitError) as caught:
            self.registry.resolve_unit("U-RET")
        self.assertEqual(caught.exception.code, "UNIT_RETIRED")
        with self.assertRaises(UnitError) as caught:
            self.registry.delete_unit("U-M3H")
        self.assertEqual(caught.exception.code, "UNIT_IN_USE")

    def test_csv_and_xlsx_roundtrip(self):
        for case in self.scenario["values"]:
            self.registry.store_value(case["id"], case["attribute"],
                                      case["value"], case["unit"])
        data = self.registry.rows()
        self.assertEqual(type(self.registry).from_rows(data).rows(), data)
        self.assertEqual(list(data), self.scenario["exchange"]["csv_xlsx_tables"])
        self.assertEqual(list(TABLES), list(data))
        self.assertEqual(self.registry.snapshot(),
                         json.dumps(data, ensure_ascii=False, sort_keys=True))
        self.assertIn("01", [row["alias"] for row in data["UnitAliases"]])
        self.assertTrue(any(row["original_value"] == "10" and row["normalized_value"] == "36.00"
                            for row in data["UnitValues"]))
        schema = json.loads((ROOT / "schemas/units/1.0.0/schema.json").read_text("utf-8"))
        self.assertEqual(list(schema["tables"]), list(TABLES))
        self.assertEqual(schema["tables"]["PropertyUnitSpecs"]["columns"]["precision"], "count?")
        folder = ROOT / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            base = Path(temp)
            csv_path = write_csv(self.registry, base / "units-csv")
            csv_registry = read_csv(csv_path)
            self.assertEqual(csv_registry.rows(), data)
            self.assertEqual(csv_registry.snapshot(), self.registry.snapshot())
            self.assertIn("36.00", (csv_path / "UnitValues.csv").read_text("utf-8"))
            xlsx_path = write_xlsx(self.registry, base / "units.xlsx")
            xlsx_registry = read_xlsx(xlsx_path)
            self.assertEqual(xlsx_registry.rows(), data)
            self.assertEqual(xlsx_registry.snapshot(), self.registry.snapshot())
            from openpyxl import load_workbook
            with xlsx_path.open("rb") as stream:
                book = load_workbook(stream, read_only=True, data_only=False)
                try:
                    for name in TABLES:
                        sheet = book[name]
                        for row in sheet.rows:
                            for cell in row:
                                self.assertEqual(cell.data_type, "s", (name, cell.coordinate))
                    alias_sheet = book["UnitAliases"]
                    rows = list(alias_sheet.rows)
                    header = [cell.value for cell in rows[0]]
                    alias_column = header.index("alias")
                    self.assertIn("01", [row[alias_column].value for row in rows[1:]])
                finally:
                    book.close()
            # CSV -> XLSX and XLSX -> CSV keep one canonical row set.
            converted = write_xlsx(csv_registry, base / "converted.xlsx")
            self.assertEqual(read_xlsx(converted).rows(), data)
            # Any invalid cell tuple re-imports only through strict typed decoding.
            broken = copy.deepcopy(data)
            broken["UnitValues"][0]["original_value"] = "3,6"
            with self.assertRaises(PackageError):
                import_rows(broken)
            broken = copy.deepcopy(data)
            del broken["UnitValues"]
            with self.assertRaises(PackageError):
                import_rows(broken)
