"""Train the R2 to R3 pin transition without requiring old recipient workspaces."""
import json
import unittest

from src.exchange.edwall import payload, verify
from src.exchange.reader import read_package
from tests.fixtures.station_revisions import setup_station
from tests.fixtures.training_wire import digest, NATIVE, PAYLOAD, revision_wire, reference
from tests.fixtures.wire_checks import INTEGRATION, inspect_package, verify_closure

R3_PUBLICATION = "f02f161d75a17a0bf7283ebc34592ce2d7ad0ff3c3389e4b052833211555bebb"
R3_PAYLOAD = "fe69283e43c49e80c169f6db47aa8111c22bd35cb5fadae08ba1c2e0698e2d9c"
RECIPIENTS = {"3D": "E03", "Audit": "E02", "Handover": "E04"}


def require_response(response, recipient, raw):
    expected = reference(raw)
    if (response["recipient"] != recipient or response["pin"] != expected
            or json.loads(raw)["purpose"] != RECIPIENTS[recipient]
            or response["acknowledgedForR3"] is not True or response["recheckRequired"] is not True
            or response["acceptedForR3"] is not False):
        raise ValueError("Incorrect recipient, stale pin or acceptance claim")


class R3WireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        setup_station(cls)
        cls.old = revision_wire(cls.exports, "R2")
        cls.current = revision_wire(cls.exports, "R3")

    def check(self, purpose, wire):
        return inspect_package(*wire[purpose], project_id=self.key, purpose=purpose, training=True)

    def test_e02_and_e04_share_a_verified_new_parent(self):
        path = self.exports / "EDWall-3D_R3.xlsx"
        rows = read_package(path)
        verify(rows)
        self.assertEqual(digest(payload(rows).encode()), R3_PUBLICATION)
        parent = self.check("E03", self.current)
        stale = self.check("E03", self.old)
        for purpose, (raw, files) in self.current.items():
            with self.subTest(purpose=purpose):
                manifest = json.loads(raw)
                self.assertEqual(len(manifest), 16)
                self.assertEqual((manifest["purpose"], manifest["projectId"], manifest["revision"]),
                                 (purpose, self.key, "R3"))
                self.assertNotEqual(digest(raw), digest(self.old[purpose][0]))
                self.assertEqual(files[NATIVE], path.read_bytes())
                self.assertEqual(digest(files[PAYLOAD]), R3_PAYLOAD)
                self.assertEqual(json.loads(files[PAYLOAD])["publicationSha256"], R3_PUBLICATION)
                checked = self.check(purpose, self.current)
                self.assertEqual(checked.manifest_sha256, digest(raw))
                if purpose != "E03":
                    self.assertEqual(manifest["inputs"], [reference(self.current["E03"][0])])
                    chain = verify_closure(checked, lambda ref: parent, training=True)
                    self.assertEqual([p.package_id for p in chain], [parent.package_id, checked.package_id])
                    with self.assertRaises(ValueError):
                        verify_closure(checked, lambda ref: stale, training=True)
        if INTEGRATION:
            from src.exchange._wire.standard import inspect_standard
            native = inspect_standard(path.read_bytes(), "xlsx", expected_version="1.1.0", expected_project=self.key)
            self.assertEqual((native.revision, native.publication_sha256), ("R3", R3_PUBLICATION))

    def test_old_standard_pin_requires_exact_r2_file(self):
        expected = digest((self.exports / "EDWall-3D_R2.xlsx").read_bytes())
        stale = (self.exports / "EDWall-3D_R1.xlsx").read_bytes()
        for purpose, (raw, files) in self.old.items():
            self.assertNotEqual(expected, digest(stale))
            with self.assertRaises(ValueError):
                inspect_package(raw, files | {NATIVE: stale}, project_id=self.key, purpose=purpose, training=True)
            self.assertEqual(digest(files[NATIVE]), expected)
            self.assertEqual(self.check(purpose, self.old).revision, "R2")

    def test_three_simulated_acknowledgements_are_not_acceptance(self):
        for recipient, purpose in RECIPIENTS.items():
            checked = self.check(purpose, self.current)
            response = dict(recipient=recipient, acknowledgedForR3=True, recheckRequired=True,
                            acceptedForR3=False, pin=dict(projectId=checked.project_id, packageId=checked.package_id,
                            kind=checked.kind, revision=checked.revision, manifestSha256=checked.manifest_sha256))
            raw = self.current[purpose][0]
            for change in (dict(recipient="other"), dict(acceptedForR3=True), dict(acknowledgedForR3=False),
                           dict(pin=reference(self.old[purpose][0]))):
                with self.assertRaises(ValueError):
                    require_response(response | change, recipient, raw)
            require_response(response, recipient, raw)
