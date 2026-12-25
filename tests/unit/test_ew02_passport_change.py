"""EW-02: passport requirement R2→R3 change and recipient recheck basis."""
import json
import unittest
from pathlib import Path

from src.adapters.projects import ProjectStore
from src.exchange.contract import validate
from src.exchange.edwall import verify
from src.exchange.package import package
from src.server.comparison import compare_packages

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT.parent / ".local/codex/qa/EW02-ST-D2-notApplicable-passport-E22-24-4287a0cbc99044c5"
STORE = EV / "store"
KEY = "b688fbe17b9c4e72a9d3b7cdbda1f88c"
DOC_KEY = "7f5b90618b094c7095da77eebb40e23e/030078017ea7488d9de7403515bfce64/8f8e26c937084fd0ab35370c4c1a245d"


HAS_EVIDENCE = (EV / 'store').is_dir() and (EV / 'recheck-basis.json').is_file()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class PassportChangeTests(unittest.TestCase):
    def test_r2_to_r3_contains_isolated_passport_document_requirement_change(self):
        store = ProjectStore(STORE)
        r2 = package(store, KEY, "R2", "EDWall-3D", "1.1.0")
        r3 = package(store, KEY, "R3", "EDWall-3D", "1.1.0")
        validate(r3)
        verify(r3)
        old = next(row for row in r2["DocumentRequirements"] if row["id"] == DOC_KEY)
        new = next(row for row in r3["DocumentRequirements"] if row["id"] == DOC_KEY)
        self.assertEqual(old["state"], "required")
        self.assertEqual(new["state"], "optional")
        self.assertIn("Поставка с паспортом", old["condition"])
        self.assertIn("passport optional at supply", new["condition"])
        comparison = compare_packages(r2, r3)
        self.assertEqual(len(comparison["rows"]), 3)
        self.assertEqual({row["group"] for row in comparison["rows"]},
                         {"DocumentRequirements", "Sources"})
        change = next(row for row in comparison["rows"] if row["group"] == "DocumentRequirements")
        self.assertEqual(change["flags"], ["changed"])
        state_change = next(field for field in change["fields"] if list(field["path"]) == ["state"])
        self.assertEqual((state_change["before"], state_change["after"]), ("required", "optional"))
        self.assertEqual(len(r3["DocumentRequirements"]), len(r2["DocumentRequirements"]))

    def test_recheck_basis_has_three_separate_old_pin_recipients_and_no_claims(self):
        basis = json.loads((EV / "recheck-basis.json").read_text(encoding="utf-8"))
        self.assertEqual(set(basis["recipients"]), {"3D", "Audit", "Handover"})
        for recipient in basis["recipients"].values():
            self.assertTrue(recipient["recheckRequired"])
            self.assertFalse(recipient["acknowledgedForR3"])
        self.assertEqual(basis["change"]["beforeState"], "required")
        self.assertEqual(basis["change"]["afterState"], "optional")
        self.assertIn("not a receiver-issued confirmation", basis["scope"])
        self.assertEqual(len(basis["recipients"]["3D"]["priorReceipts"]), 16)


if __name__ == "__main__":
    unittest.main()
