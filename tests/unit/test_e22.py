"""Minimal Standard E22 recipient slice tests on the AU8-E22-01 wire fixture."""
import copy
import json
import unittest
from pathlib import Path

from src.exchange.e22 import E22Inbox, IntakeConflict, _contracts, read_wire

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/fixtures/e22_wire"
MANIFEST_SHA = "ccd183fcd6676fb90bd4de0192ce252116b93f9919d8e21e4900255451bca3f9"
PAYLOAD_SHA = "7e1215e0878e5c375b22e5a274917415a4723ab6f242a5028dfffc8f42e257b2"


try:
    _contracts()
    HAS_CONTRACTS = True
except ModuleNotFoundError:
    HAS_CONTRACTS = False


@unittest.skipUnless(HAS_CONTRACTS, 'optional local Contracts source is not present')
class E22IntakeTests(unittest.TestCase):
    def setUp(self):
        self.raw, self.files = read_wire(FIXTURE)

    def edit(self, raw, change):
        value = json.loads(raw)
        change(value)
        return json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"

    def refused(self, raw=None, files=None, **options):
        inbox = E22Inbox()
        kwargs = {"project_id": "PS-01", "training": True, **options}
        with self.assertRaises(Exception) as caught:
            inbox.accept(self.raw if raw is None else raw,
                         self.files if files is None else files, **kwargs)
        return caught.exception

    def test_valid_proposal_gets_receipt_with_exact_identity(self):
        inbox = E22Inbox()
        result = inbox.accept(self.raw, self.files, project_id="PS-01", training=True)
        self.assertTrue(result["accepted"])
        self.assertFalse(result["duplicate"])
        receipt = result["receipt"]
        self.assertEqual(receipt["manifestSha256"], MANIFEST_SHA)
        self.assertEqual(receipt["payloadSha256"], PAYLOAD_SHA)
        self.assertEqual((receipt["projectId"], receipt["packageId"], receipt["revision"]),
                         ("PS-01", "AU8-E22-01", "R1"))
        self.assertEqual((receipt["kind"], receipt["purpose"], receipt["profileVersion"]),
                         ("proposal", "E22", "0.1.0"))
        self.assertEqual(receipt["receiver"], "Standard")
        _, resolve_profile = _contracts()
        self.assertEqual(receipt["profileState"], resolve_profile("proposal", "edwall-audit", "0.1.0", "E22").state)
        self.assertEqual(receipt["subjectId"], "CFIHOS-30000550")
        self.assertEqual(receipt["actorId"], "audit-operator")
        self.assertEqual(receipt["changeCount"], 1)
        self.assertEqual(receipt["status"], "received_for_review")
        self.assertEqual(receipt["inputs"], [{
            "projectId": "PS-01", "packageId": "STD-2-L03-fixture", "revision": "1",
            "kind": "standard",
            "manifestSha256": "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2",
        }])

    def test_exact_repeat_returns_same_receipt_without_new_event(self):
        inbox = E22Inbox()
        first = inbox.accept(self.raw, self.files, project_id="PS-01", training=True)
        again = inbox.accept(self.raw, self.files, project_id="PS-01", training=True)
        self.assertTrue(first["accepted"])
        self.assertFalse(again["accepted"])
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["receipt"], first["receipt"])
        self.assertEqual(len(inbox.events), 1)

    def test_conflicting_manifest_for_same_identity_is_refused(self):
        inbox = E22Inbox()
        inbox.accept(self.raw, self.files, project_id="PS-01", training=True)
        other = self.edit(self.raw, lambda m: m.__setitem__("scope", "equipment-loads revision conflict probe"))
        with self.assertRaises(IntakeConflict):
            inbox.accept(other, self.files, project_id="PS-01", training=True)
        self.assertEqual(len(inbox.events), 1)

    def test_profile_and_project_negatives(self):
        self.assertEqual(getattr(self.refused(project_id="PS-02"), "code", None), "PROJECT_MISMATCH")
        self.assertEqual(getattr(self.refused(training=False), "code", None), "ACCESS_DENIED")
        wrong = self.edit(self.raw, lambda m: m.__setitem__("purpose", "E23"))
        self.assertEqual(getattr(self.refused(wrong), "code", None), "UNSUPPORTED_SCHEMA")
        wrong = self.edit(self.raw, lambda m: m.__setitem__("producer", "edwall-3d"))
        self.assertEqual(getattr(self.refused(wrong), "code", None), "UNSUPPORTED_SCHEMA")

    def test_byte_and_inventory_negatives(self):
        broken = dict(self.files)
        broken["data/payload.json"] = broken["data/payload.json"] + b" "
        self.assertEqual(getattr(self.refused(files=broken), "code", None), "DIGEST_MISMATCH")
        missing = dict(self.files)
        del missing["data/payload.json"]
        self.assertIsNotNone(self.refused(files=missing))


if __name__ == "__main__":
    unittest.main()
