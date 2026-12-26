"""EW-02: passport requirement R2→R3 change and recipient recheck basis."""
import json
import unittest
from src.exchange.contract import validate
from src.exchange.edwall import verify
from src.exchange.package import package
from src.server.comparison import compare_packages
from tests.fixtures.station_revisions import setup_station
from tests.fixtures.training_wire import digest, revision_wire


class PassportChangeTests(unittest.TestCase):
    setUpClass = classmethod(setup_station)

    def test_r2_to_r3_contains_isolated_passport_document_requirement_change(self):
        r2 = package(self.store, self.key, "R2", "EDWall-3D", "1.1.0")
        r3 = package(self.store, self.key, "R3", "EDWall-3D", "1.1.0")
        validate(r3)
        verify(r3)
        old, = r2["DocumentRequirements"]
        new, = r3["DocumentRequirements"]
        self.assertEqual(old["id"], new["id"])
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

    def test_three_old_pins_are_stale_and_cannot_acknowledge_r3(self):
        old = revision_wire(self.exports, "R2")
        new = revision_wire(self.exports, "R3")
        recipients = {"3D": "E03", "Audit": "E02", "Handover": "E04"}
        receipts = [(recipient, digest(old[purpose][0]), i)
                    for recipient, purpose in recipients.items()
                    for i in range(16 if recipient == "3D" else 1)]
        self.assertEqual(len(set(receipts)), 18)
        for recipient, purpose in recipients.items():
            prior = {pin for name, pin, _ in receipts if name == recipient}
            self.assertEqual(prior, {digest(old[purpose][0])})
            self.assertNotIn(digest(new[purpose][0]), prior)
            self.assertEqual(json.loads(new[purpose][0])["revision"], "R3")
