"""ST-03: legacy unit strings -> stable IDs, graph links, revisions and unit exchange."""
import copy
import tempfile
import unittest
from pathlib import Path

from src.exchange import unit_bridge
from src.model.graph import project
from src.model.standard import Attribute, Standard
from src.model.unit_migration import canonical_decimal, migrate, verify
from src.model.units import UnitError
from tests.fixtures.release13.graph_fixture import build_graph_inputs


def legacy_model():
    model = Standard()
    for key, attr in {
        "a1": Attribute("FLOW", "Расход", "d", kind="decimal", quantity="Расход",
                        unit="л/с", low="0,5", high="1e2", example="2,5"),
        "a2": Attribute("PRES", "Давление", "d", kind="decimal", quantity="Давление",
                        unit="МПа", low="0", high="10"),
        "a3": Attribute("TEMP", "Температура", "d", kind="decimal", quantity="Температура",
                        unit="°C", low="-40", high="120", example="20"),
        "a4": Attribute("CFIHOS-1", "Внешний", "d", kind="decimal",
                        quantity="CFIHOS · Voltage", unit="V", example="400"),
        "a5": Attribute("CFIHOS-2", "Внешний 2", "d", kind="decimal",
                        quantity="CFIHOS · Voltage", unit="kV"),
        "a6": Attribute("NOTE", "Текст", "d"),
    }.items():
        model.attributes[key] = attr
    return model


class UnitMigration(unittest.TestCase):
    def setUp(self):
        self.model = legacy_model()
        self.before = self.model.encode()
        self.result = migrate(self.model)

    def test_model_bytes_unchanged_and_idempotent(self):
        self.assertEqual(self.model.encode(), self.before)
        again = migrate(self.model, self.result.registry)
        self.assertEqual(again.counts(), {"skipped": 1, "unchanged": 5})
        self.assertEqual(self.result.registry.snapshot(), again.registry.snapshot())
        self.assertEqual(migrate(legacy_model()).registry.snapshot(),
                         self.result.registry.snapshot())

    def test_counts_and_stable_ids(self):
        self.assertEqual(self.result.counts(), {"migrated": 5, "skipped": 1})
        entries = {e["code"]: e for e in self.result.entries}
        self.assertEqual(entries["FLOW"]["unit_id"], "U-LS")
        self.assertEqual(entries["FLOW"]["property_id"], "P-a1")
        self.assertEqual(entries["FLOW"]["route"], "catalogue")
        self.assertEqual(entries["CFIHOS-1"]["route"], "legacy")
        self.assertNotEqual(entries["CFIHOS-1"]["unit_id"], entries["CFIHOS-2"]["unit_id"])
        self.assertEqual(entries["NOTE"]["reason"], "not numeric")
        self.assertEqual(verify(self.model, self.result.registry), [])

    def test_values_and_ranges_keep_original_unit(self):
        registry = self.result.registry
        spec = registry.properties_by_attribute["FLOW"]
        self.assertEqual((spec.minimum, spec.maximum), ("0.5", "100"))
        value = registry.values["V-a1-example"]
        self.assertEqual((value.original_value, value.original_unit_id), ("2.5", "U-LS"))
        self.assertEqual(value.normalized_value, "2.5")
        self.assertEqual(registry.convert("1", "U-LS", "U-M3H").value, "3.6")
        self.assertEqual(registry.convert("0", "U-C-ABS", "U-K-ABS").value, "273.15")
        self.assertEqual(canonical_decimal(" -0,0 "), "0")

    def test_legacy_units_never_convert_implicitly(self):
        registry = self.result.registry
        a = self.result.entries[3]["unit_id"]
        b = self.result.entries[4]["unit_id"]
        with self.assertRaises(UnitError):
            registry.convert("1", a, b)

    def test_drift_on_later_revision_keeps_ids(self):
        later = legacy_model()
        later.attributes["a1"] = Attribute("FLOW", "Расход", "d", kind="decimal",
                                           quantity="Расход", unit="м³/ч")
        later.attributes["a7"] = Attribute("LEN", "Длина", "d", kind="decimal",
                                           quantity="Длина", unit="мм")
        result = migrate(later, self.result.registry)
        entries = {e["code"]: e for e in result.entries}
        self.assertEqual(entries["FLOW"]["status"], "drift")
        self.assertEqual(entries["FLOW"]["registered_unit_id"], "U-LS")
        self.assertEqual(entries["LEN"]["unit_id"], "U-MM")
        self.assertEqual(entries["PRES"]["property_id"], "P-a2")
        self.assertEqual([i["code"] for i in verify(later, result.registry)], ["UNIT_MISMATCH"])

    def test_verify_refuses_changed_strings(self):
        model = legacy_model()
        model.attributes["a2"] = Attribute("PRES", "Давление", "d", kind="decimal",
                                           quantity="Давление", unit="кПа", low="0", high="11")
        codes = sorted((i["attribute"], i["code"]) for i in verify(model, self.result.registry))
        self.assertEqual(codes, [("PRES", "RANGE_MISMATCH"), ("PRES", "UNIT_MISMATCH")])

    def test_exchange_round_trip_csv_and_xlsx(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, book = Path(tmp) / "csv", Path(tmp) / "units.xlsx"
            unit_bridge.write(self.result.registry, folder, "csv")
            unit_bridge.write(self.result.registry, book, "xlsx")
            for source, form in ((folder, "csv"), (book, "xlsx")):
                loaded = unit_bridge.read(source, form, self.model)
                self.assertTrue(unit_bridge.same(self.result.registry, loaded), form)
            other = legacy_model()
            other.attributes["a1"] = Attribute("FLOW", "Расход", "d", kind="decimal",
                                               quantity="Расход", unit="м³/ч")
            with self.assertRaises(ValueError):
                unit_bridge.read(folder, "csv", other)

    def test_graph_links_stable_ids_and_keeps_legacy_edge(self):
        data, model, catalog = build_graph_inputs()
        plain = project(model, catalog, project=data["id"], revision=data["revision"],
                        checksum=data["checksum"], state=data["state"])
        registry = migrate(model).registry
        linked = project(model, catalog, project=data["id"], revision=data["revision"],
                         checksum=data["checksum"], state=data["state"], registry=registry)
        plain_ids = {e["id"] for e in plain["edges"]}
        linked_ids = {e["id"] for e in linked["edges"]}
        self.assertLessEqual(plain_ids, linked_ids)
        added = linked_ids - plain_ids
        self.assertTrue(added)
        self.assertTrue(all(i.split(":")[0] in ("attribute_unit", "attribute_measure",
                                                "measure_unit") for i in added))
        self.assertEqual(linked, project(model, catalog, project=data["id"],
                                         revision=data["revision"], checksum=data["checksum"],
                                         state=data["state"], registry=registry))
        self.assertEqual(copy.deepcopy(model.encode()), model.encode())


if __name__ == "__main__":
    unittest.main()
