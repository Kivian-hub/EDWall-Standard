"""Check the training mapping using only the repository's mapping and synthetic E12."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.adapters.cfihos_mapping import MAPPINGS, load_mappings, resolve_property

CLASS_ID = "CFIHOS-30000521"
PROPERTY_ID = "CFIHOS-40000524"
FIXTURE = Path(__file__).parents[1] / "fixtures/standard_wire_closure"


class CfihosPowerMappingTests(unittest.TestCase):
    def setUp(self):
        self.data = load_mappings()
        self.hit = resolve_property(CLASS_ID, "power", data=self.data)

    def test_direct_assignment_not_parent_or_alias(self):
        self.assertEqual(MAPPINGS.name, "property-mappings.json")
        self.assertEqual(self.hit["class"]["path"], ["centrifugal pump", "pump", "mechanical equipment class", "class"])
        self.assertEqual(self.hit["relation"], "direct-class-property")
        self.assertTrue(self.hit["inheritanceNote"].startswith("Not inherited from pump"))
        self.assertIsNone(resolve_property(CLASS_ID, "not-a-property"))
        self.assertIsNone(resolve_property("TRAINING-PARENT", "power"))
        self.assertIsNone(resolve_property(CLASS_ID, "rated power consumption"))

    def test_unique_selected_candidate_with_correct_dimension(self):
        target = self.hit["target"]
        self.assertEqual((target["code"], target["name"]), (PROPERTY_ID, "rated power consumption"))
        self.assertEqual((target["datatype"], target["unitDimensionCode"]), ("Number", "POWER"))
        chosen, = (item for item in self.data["reviewedPowerNamedClassProperties"] if item["selected"])
        self.assertEqual((chosen["code"], chosen["siUnit"]), (target["code"], "kilowatt"))
        assignment = self.hit["assignment"]
        self.assertEqual((assignment["sheet"], assignment["sourceRow"]), ("equipment class property", 845))
        self.assertEqual((assignment["siUnit"], assignment["imperialUnit"]), ("kilowatt", "kilowatt"))
        self.assertTrue(assignment["relevantForEquipment"])
        self.assertEqual(self.data["exactMatchesInPropertySheet"], 0)
        self.assertEqual(self.data["exactMatchesInClassPropertySheets"], 0)

    def test_ambiguous_mapping_is_rejected(self):
        self.data["mappings"].append(deepcopy(self.hit))
        self.data["mappings"][-1]["target"]["code"] = "TRAINING-CONFLICT"
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            resolve_property(CLASS_ID, "power", data=self.data)
        self.assertEqual(resolve_property(CLASS_ID, "power")["target"]["code"], PROPERTY_ID)

    def test_e12_and_e16_values_use_the_mapped_unit(self):
        for purpose in ("E12", "E16"):
            rows = json.loads((FIXTURE / purpose / "files/data/payload.json").read_bytes())["values"]
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual((row["classId"], row["propertyId"], row["unit"]), (CLASS_ID, "power", "kW"))
                hit = resolve_property(row["classId"], row["propertyId"])
                self.assertEqual(hit["unitAlignment"]["local"], row["unit"])
                self.assertEqual(hit["target"]["unitDimensionCode"], hit["unitAlignment"]["cfihosDimension"])

    def test_training_provenance_is_pinned(self):
        self.assertEqual(self.data["release"], "2.0.0")
        self.assertEqual(self.data["state"], "training-mapping-not-published")
        self.assertEqual(self.data["library"]["sha256"],
                         "32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318")
