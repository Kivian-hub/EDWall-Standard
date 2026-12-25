"""EW-03: resolve the CFIHOS 'power' semantic gap for centrifugal pump."""
import hashlib
import json
import sqlite3
import unittest
from pathlib import Path

from src.adapters.cfihos_mapping import MAPPINGS, load_mappings, resolve_property

ROOT = Path(__file__).resolve().parents[2]
STD = ROOT.parent
LIBSQL = STD / ".local/codex/legacy/Soma/.local/library/cfihos-2.0.0.sqlite"
CFIHOS_FIXTURE = STD.parent / "Audit/verification/fixtures/au6-cfihos-model/cfihos-2.0.0-test-model.json"
CLASS_ID = "CFIHOS-30000521"
PROPERTY_ID = "CFIHOS-40000524"


HAS_EVIDENCE = LIBSQL.is_file() and CFIHOS_FIXTURE.is_file()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class CfihosPowerMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mapping = load_mappings()
        cls.connection = sqlite3.connect(LIBSQL.as_uri() + "?mode=ro", uri=True)
        cls.addClassCleanup(cls.connection.close)

    def rows(self, sheet, where="", params=()):
        sql = "SELECT source_row, typed FROM record WHERE sheet=?"
        if where:
            sql += " AND " + where
        return [(source_row, json.loads(typed))
                for source_row, typed in self.connection.execute(sql, (sheet, *params))]

    def test_fixture_has_ten_resolved_properties_and_no_power(self):
        fixture = json.loads(CFIHOS_FIXTURE.read_text(encoding="utf-8"))
        names = sorted({item["property"] for item in fixture["classProperties"]
                        if item["className"] in fixture["hierarchyPaths"]["centrifugal pump"]})
        self.assertEqual(len(names), 10)
        self.assertNotIn("power", names)
        self.assertEqual(names, sorted(fixture["selection"]["properties"]))

    def test_full_cfihos_has_no_exact_power_but_assigns_a_kw_power_property(self):
        properties = self.rows("property")
        self.assertFalse([name for _, name in properties if name[1] == "power"])
        self.assertFalse(self.rows("equipment class property", "json_extract(typed,'$[2]')='power'"))
        self.assertFalse(self.rows("tag class property", "json_extract(typed,'$[2]')='power'"))
        prop = [v for _, v in properties if v[0] == PROPERTY_ID][0]
        self.assertEqual(prop[1], "rated power consumption")
        self.assertEqual(prop[2], "A power consumption at rated conditions.")
        self.assertEqual((prop[3], prop[4], prop[5]), ("Number", None, "POWER"))
        found = self.rows("equipment class property",
                          "json_extract(typed,'$[0]')=? AND json_extract(typed,'$[2]')=?",
                          (CLASS_ID, prop[1]))
        self.assertEqual(len(found), 1)
        source_row, value = found[0]
        self.assertEqual(source_row, 845)
        self.assertEqual(value[1], "centrifugal pump")
        self.assertTrue(value[3])
        self.assertEqual((value[5], value[6]), ("kilowatt", "kilowatt"))
        self.assertEqual(value[8], "STANDARD")

    def test_mapping_points_to_the_class_specific_power_property(self):
        self.assertEqual(MAPPINGS.name, "property-mappings.json")
        hit = resolve_property(CLASS_ID, "power")
        self.assertIsNotNone(hit)
        self.assertEqual((hit["target"]["code"], hit["target"]["name"]), (PROPERTY_ID, "rated power consumption"))
        self.assertEqual(hit["target"]["unitDimensionCode"], "POWER")
        self.assertEqual(hit["assignment"]["siUnit"], "kilowatt")
        self.assertEqual(hit["class"]["path"], ["centrifugal pump", "pump", "mechanical equipment class", "class"])
        self.assertEqual(len([r for r in self.mapping["mappings"]
                               if r["class"]["code"] == CLASS_ID and r["localPropertyId"] == "power"]), 1)
        self.assertIsNone(resolve_property(CLASS_ID, "not-a-property"))
        self.assertEqual(hit["relation"], "direct-class-property")
        self.assertTrue(hit["inheritanceNote"].startswith("Not inherited from pump"))


    def test_e12_power_values_use_the_mapped_unit(self):
        path = STD.parent / "Audit/.local/checks/au8-wire-v2-hub-receipted/AU8-E12-01/files/data/payload.json"
        values = json.loads(path.read_text(encoding="utf-8"))["values"]
        self.assertTrue(values)
        self.assertEqual({value["classId"] for value in values}, {CLASS_ID})
        self.assertEqual({value["propertyId"] for value in values}, {"power"})
        self.assertEqual({value["unit"] for value in values}, {"kW"})
        self.assertEqual(self.mapping["mappings"][0]["unitAlignment"]["local"], "kW")

    def test_library_hash_still_matches_mapping_provenance(self):
        h = hashlib.sha256()
        with LIBSQL.open("rb") as fh:
            for block in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(block)
        self.assertEqual(h.hexdigest(), self.mapping["library"]["sha256"])


if __name__ == "__main__":
    unittest.main()
