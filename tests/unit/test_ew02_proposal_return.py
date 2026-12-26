"""EW-02: Standard receives E22-E24 proposal returns on training wire data."""
import json
import unittest
from src.exchange.e22 import read_wire
from src.exchange.proposals import ProposalInbox
from tests.fixtures.training_wire import PARENT, proposal
from tests.fixtures.wire_checks import configure_inbox, inspect_package, resolve_profile, verify_closure

CASES = (
    ("E22", "ccd183fcd6676fb90bd4de0192ce252116b93f9919d8e21e4900255451bca3f9",
     "edwall-audit", "accepted"),
    ("E23", "97f6cef88c9512d6871df957f57fef8f405b065faff3223d82e19f06661cb30d",
     "edwall-3d", "draft"),
    ("E24", "f642bdfc39b6824a9d9d72c64f346fa6d2e5f34cbba53227f21329aaeae034d3",
     "edwall-handover", "draft"),
)


class ProposalReturnTests(unittest.TestCase):
    setUpClass = classmethod(configure_inbox)

    def test_all_three_purposes_get_received_for_review_receipts(self):
        inbox = ProposalInbox()
        for purpose, manifest_sha, producer, state in CASES:
            with self.subTest(purpose=purpose):
                raw, files = proposal(purpose)
                result = inbox.accept(raw, files, project_id="PS-01", training=True)
                self.assertTrue(result["accepted"])
                self.assertFalse(result["duplicate"])
                receipt = result["receipt"]
                self.assertEqual(receipt["receiptId"], "rcpt-" + purpose.lower() + "-" + manifest_sha[:16])
                self.assertEqual((receipt["receiver"], receipt["status"]), ("Standard", "received_for_review"))
                self.assertEqual((receipt["purpose"], receipt["producer"]), (purpose, producer))
                self.assertEqual(receipt["manifestSha256"], manifest_sha)
                self.assertEqual(receipt["profileState"], state)
                self.assertEqual(receipt["changeCount"], 1)
                self.assertEqual(receipt["projectId"], "PS-01")
        self.assertEqual(len(inbox.events), 3)

    def test_repeat_is_idempotent_and_conflict_does_not_add_event(self):
        inbox = ProposalInbox()
        for purpose, *_ in CASES:
            raw, files = proposal(purpose)
            first = inbox.accept(raw, files, project_id="PS-01", training=True)
            again = inbox.accept(raw, files, project_id="PS-01", training=True)
            self.assertTrue(first["accepted"])
            self.assertFalse(again["accepted"])
            self.assertTrue(again["duplicate"])
            self.assertEqual(again["receipt"], first["receipt"])
        self.assertEqual(len(inbox.events), 3)
        raw, files = proposal("E23")
        changed = json.loads(raw)
        changed["scope"] = "equipment-loads conflict probe"
        with self.assertRaises(Exception) as caught:
            inbox.accept(json.dumps(changed).encode("utf-8"), files, project_id="PS-01", training=True)
        self.assertIn("PACKAGE_REVISION_CONFLICT", str(caught.exception))
        self.assertEqual(len(inbox.events), 3)

    def test_e23_e24_closure_resolves_to_the_e03_parent(self):
        raw_parent, files_parent = read_wire(PARENT)
        parent = inspect_package(raw_parent, files_parent, project_id="PS-01", purpose="E03", training=True)
        self.assertEqual(parent.manifest_sha256, "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2")
        for purpose, manifest_sha, producer, state in CASES:
            with self.subTest(purpose=purpose):
                raw, files = proposal(purpose)
                root = inspect_package(raw, files, project_id="PS-01", purpose=purpose, training=True)
                chain = verify_closure(root, lambda ref: parent if ref.identity == parent.identity else None,
                                       training=True)
                self.assertEqual([item.package_id for item in chain], ["STD-2-L03-fixture", root.package_id])
                profile = resolve_profile(root.kind, producer, "0.1.0", purpose)
                self.assertEqual(profile.recipient, "Standard")
                self.assertEqual(profile.state, state)


if __name__ == "__main__":
    unittest.main()
