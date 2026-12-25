"""EW-02: Standard receives E22-E24 proposal returns on training wire data."""
import json
import unittest
from pathlib import Path

from src.exchange.e22 import _contracts, read_wire
from src.exchange.proposals import ProposalInbox

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_E22 = ROOT / "tests/fixtures/e22_wire"
QA = ROOT.parent / ".local/codex/qa"
WIRE_E23 = QA / "EW02-ST-D2-notApplicable-passport-E22-24-4287a0cbc99044c5/wire/E23"
WIRE_E24 = QA / "EW02-ST-D2-notApplicable-passport-E22-24-4287a0cbc99044c5/wire/E24"
PARENT = QA / "AU8-STD-2-L03-fixture-5b7fb28e10b041da/package"
CASES = (
    ("E22", FIXTURE_E22, "ccd183fcd6676fb90bd4de0192ce252116b93f9919d8e21e4900255451bca3f9",
     "edwall-audit", "accepted"),
    ("E23", WIRE_E23, "44edf9f0f26fdd02836c3f9d716ccd5c9c1d663000455900f2428eeb81c1de0a",
     "edwall-3d", "draft"),
    ("E24", WIRE_E24, "eccc54b3550b42708e8d7abb218773febcc38a0472df8a40a719f538abaa1ccc",
     "edwall-handover", "draft"),
)


HAS_EVIDENCE = WIRE_E23.is_dir() and WIRE_E24.is_dir() and PARENT.is_dir()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class ProposalReturnTests(unittest.TestCase):
    def test_all_three_purposes_get_received_for_review_receipts(self):
        inbox = ProposalInbox()
        for purpose, folder, manifest_sha, producer, state in CASES:
            with self.subTest(purpose=purpose):
                raw, files = read_wire(folder)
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
        for purpose, folder, *_ in CASES:
            raw, files = read_wire(folder)
            first = inbox.accept(raw, files, project_id="PS-01", training=True)
            again = inbox.accept(raw, files, project_id="PS-01", training=True)
            self.assertTrue(first["accepted"])
            self.assertFalse(again["accepted"])
            self.assertTrue(again["duplicate"])
            self.assertEqual(again["receipt"], first["receipt"])
        self.assertEqual(len(inbox.events), 3)
        raw, files = read_wire(WIRE_E23)
        changed = json.loads(raw)
        changed["scope"] = "equipment-loads conflict probe"
        with self.assertRaises(Exception) as caught:
            inbox.accept(json.dumps(changed).encode("utf-8"), files, project_id="PS-01", training=True)
        self.assertIn("PACKAGE_REVISION_CONFLICT", str(caught.exception))
        self.assertEqual(len(inbox.events), 3)

    def test_e23_e24_closure_resolves_to_the_e03_parent(self):
        inspect_package, resolve_profile = _contracts()
        raw_parent, files_parent = read_wire(PARENT)
        parent = inspect_package(raw_parent, files_parent, project_id="PS-01", purpose="E03", training=True)
        self.assertEqual(parent.manifest_sha256, "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2")
        from edwall_contracts.package import verify_closure
        for purpose, folder, manifest_sha, producer, state in CASES:
            with self.subTest(purpose=purpose):
                raw, files = read_wire(folder)
                root = inspect_package(raw, files, project_id="PS-01", purpose=purpose, training=True)
                chain = verify_closure(root, lambda ref: parent if ref.identity == parent.identity else None,
                                       training=True)
                self.assertEqual([item.package_id for item in chain], ["STD-2-L03-fixture", root.package_id])
                profile = resolve_profile(root.kind, producer, "0.1.0", purpose)
                self.assertEqual(profile.recipient, "Standard")
                self.assertEqual(profile.state, state)


if __name__ == "__main__":
    unittest.main()
