"""EW-02 R3: corrected recheck basis and R3-addressed E02/E04 wire packages."""
import hashlib
import json
import unittest
from pathlib import Path

from src.exchange.e22 import _contracts, read_wire

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT.parent / ".local/codex/qa"
EV = QA / "EW02-R3-E02-E04-wire-f4137346f5ac407a"
PREV = QA / "EW02-ST-D2-notApplicable-passport-E22-24-4287a0cbc99044c5"
KEY = "b688fbe17b9c4e72a9d3b7cdbda1f88c"
WIRE = EV / "r3-wire"
SHA = lambda b: hashlib.sha256(b).hexdigest()


HAS_EVIDENCE = (EV / 'r3-wire').is_dir()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class R3WireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _contracts()
        from edwall_contracts.package import inspect_package
        from edwall_contracts.standard import inspect_standard
        cls.inspect_package = staticmethod(inspect_package)
        cls.inspect_standard = staticmethod(inspect_standard)

    def check(self, purpose, manifest_sha, old_manifest_sha):
        raw, files = read_wire(WIRE / purpose)
        self.assertEqual(SHA(raw), manifest_sha)
        self.assertNotEqual(SHA(raw), old_manifest_sha)
        manifest = json.loads(raw)
        self.assertEqual((manifest["purpose"], manifest["projectId"], manifest["revision"]),
                         (purpose, KEY, "R3"))
        self.assertEqual(len(manifest), 16)
        checked = self.inspect_package(raw, files, project_id=KEY, purpose=purpose, training=True)
        self.assertEqual(checked.manifest_sha256, manifest_sha)
        self.assertEqual(checked.revision, "R3")
        std = self.inspect_standard(files["data/native.xlsx"], "xlsx",
                                    expected_version="1.1.0", expected_project=KEY)
        self.assertEqual(std.revision, "R3")
        self.assertEqual(SHA(files["data/native.xlsx"]),
                         "e035149e0686a3791f1ea3b66448a687864ab5d5bc66313e0e6b243ae482a9db")
        self.assertEqual(std.publication_sha256,
                         "d703f72a61a1b20c3365f58922020501b1d3cf2983e9f053d87132926d95004c")
        return checked, manifest, files

    def test_e02_and_e04_share_the_same_r3_e03_parent_and_validate(self):
        from edwall_contracts.package import verify_closure
        e03 = self.check("E03", "696ce0bf8d6930f511606fbaa144e685c3d985475bdefed1045464578be58d0b",
                         "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2")
        parent = e03[0]
        for purpose, manifest_sha, old in (
                ("E02", "4ca1f70c62d781090149bc8550d814ac93ed3cc7633c182e20e00ddeddab7f74",
                 "a87af484dd718eca06ab660f996fc34b7a7712e7846bca41ec3e7cac765a2731"),
                ("E04", "6f7dee5c7b1f08391e261995bed17650a6976a2e5f41d600fd408d00f51df5d6",
                 "02cfa8ec4807ac3a98e40831fab08013449fba33b3999a8e91a4b455107adf90")):
            with self.subTest(purpose=purpose):
                checked, manifest, files = self.check(purpose, manifest_sha, old)
                self.assertEqual(manifest["inputs"], [{
                    "projectId": KEY, "packageId": "STD-2-L03-fixture", "revision": "R3",
                    "kind": "standard", "manifestSha256": "696ce0bf8d6930f511606fbaa144e685c3d985475bdefed1045464578be58d0b"}])
                chain = verify_closure(checked, lambda ref: parent if ref.identity == parent.identity else None,
                                       training=True)
                self.assertEqual([p.package_id for p in chain], ["STD-2-L03-fixture", checked.package_id])
                self.assertEqual(SHA(files["data/payload.json"]),
                                 "3b1a6659ad174139c3564b0b826613ef4766796b0da46aef97a4f19134b630ca")
                self.assertEqual(json.loads(files["data/payload.json"])["publicationSha256"],
                                 "d703f72a61a1b20c3365f58922020501b1d3cf2983e9f053d87132926d95004c")

    def test_recheck_basis_corrected_to_r2_export_sha(self):
        before = (EV / "recheck-basis.before-fix.json").read_bytes()
        after = (PREV / "recheck-basis.json").read_bytes()
        self.assertEqual(SHA(before), "0847bae98fe145a71f183f622d4e02f02ef0232069e8ff9051c29e62edbbacd6")
        self.assertEqual(SHA(after), "51c0f301f6e80d88e724b0ecc80f85c1fb600edfa81d3cc739dcf4d64cf3e963")
        a, b = json.loads(before), json.loads(after)
        self.assertEqual(a["change"]["oldStandardFileSha256"],
                         "482df01e37aafd197a643d14ed5ccb0ad596ffda748b03169a18e88d7680b73c")
        self.assertEqual(b["change"]["oldStandardFileSha256"],
                         "2b2b888970f80c384af96647816e31a457ca8928299df286c947f5b0ba80f80c")
        r2 = QA / "EW02-ST-D2-first-slice-238f2bd59e2b4e9b/exports/portable_EDWall-3D_1.1.0_R2.xlsx"
        self.assertEqual(SHA(r2.read_bytes()), b["change"]["oldStandardFileSha256"])
        self.assertEqual({k: v for k, v in a.items() if k != "change"},
                         {k: v for k, v in b.items() if k != "change"})

    def test_three_independent_recheck_responses_hash_match(self):
        cases = (
            ("3D", QA.parents[3] / "3D/.local/codex/exchange/ew02-st-d2-r3-recheck/recheck-response.json",
             "1dfa84afe8efddac0cedcf8b6e6b00f5aad31ef10e7e7d75be7fa7447c7cf4ac",
             "ew02-3d-recheck-42143431239ba5402a231bf6"),
            ("Audit", QA.parents[3] / "Audit/.local/checks/ew02-r3-recheck/recheck-response.json",
             "3e725bf258a68d7a31961805ecd1e4f14e302f4699253ad11e078ae857657845",
             "audit-recheck-r3-0847bae98fe145a7"),
            ("Handover", QA.parents[3] / "Handover/.local/checks/ew02-r3-handover-recheck/recheck-response.json",
             "ee727571add82cc33b40f277ecfadfd8c92555aeca3bee501b7c13a5b36756b8",
             "HO-EW02-R3-RECHECK-01"),
        )
        for recipient, path, digest, response_id in cases:
            with self.subTest(recipient=recipient):
                body = path.read_bytes()
                self.assertEqual(SHA(body), digest)
                data = json.loads(body)
                self.assertTrue(data["acknowledgedForR3"])
                self.assertTrue(data["recheckRequired"])
                self.assertFalse(data.get("acceptedForR3", data.get("r3Accepted", False)))
                self.assertIn(response_id, body.decode("utf-8"))
