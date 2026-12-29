"""Compare the old and addressed E04 variants on the same tracked PS-01 parent."""
import json
import unittest
from unittest.mock import patch

from src.exchange.e22 import read_wire
from src.exchange.reader import read_package
from tests.fixtures.training_wire import PARENT, NATIVE, PAYLOAD, digest, model_wires
from tests.fixtures.wire_checks import INTEGRATION, inspect_package, verify_closure

OLD_SHA = "62db8082ec099a4397bc84c5ffaf49d5a2a861e79240c26297e495eeed4cbd69"
NEW_SHA = "027b9d46bd74e080b48357a4e4a212c365802823e545d69d03ef7d46cc0e02d6"
E03_SHA = "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2"


class E04AlignmentModelTests(unittest.TestCase):
    def setUp(self):
        self.old, self.new = model_wires()
        self.parent = inspect_package(*read_wire(PARENT), project_id="PS-01", purpose="E03", training=True)

    def check_route(self, wire, pin, version, suffix):
        raw, files = wire
        self.assertEqual(digest(raw), pin)
        m = json.loads(raw)
        self.assertEqual((m["projectId"], m["packageId"], m["revision"], m["scope"]),
                         ("PS-01", "STD-2-L03-fixture-E04" + suffix, "1", "equipment-loads"))
        self.assertEqual((m["profileVersion"], m["payloadVersion"]), (version, version))
        self.assertEqual(m["inputs"][0]["manifestSha256"], E03_SHA)
        self.assertEqual(self.parent.manifest_sha256, E03_SHA)
        checked = inspect_package(raw, files, project_id="PS-01", purpose="E04", training=True,
                                  expected_profile_version=version, expected_scope="equipment-loads",
                                  expected_manifest_sha256=pin)
        self.assertEqual(checked.manifest_sha256, pin)
        chain = verify_closure(checked, lambda ref: self.parent, training=True)
        self.assertEqual([p.package_id for p in chain], ["STD-2-L03-fixture", m["packageId"]])

    def test_original_route_with_common_parent(self):
        self.check_route(self.old, OLD_SHA, "0.1.0", "")

    def test_both_pins_are_independent_of_directory_order(self):
        parent, files = read_wire(PARENT)
        for order in ((NATIVE, PAYLOAD), (PAYLOAD, NATIVE)):
            with self.subTest(order=order):
                listing = {name: files[name] for name in order}
                with patch("tests.fixtures.training_wire.read_wire", return_value=(parent, listing)):
                    old, new = model_wires()
                self.assertEqual(digest(old[0]), OLD_SHA)
                self.assertEqual(digest(new[0]), NEW_SHA)
                self.assertEqual(digest(new[1][NATIVE]), digest(files[NATIVE]))

    def test_model_policy_matches_native_classes_stage_document_and_relation(self):
        self.check_route(self.new, NEW_SHA, "0.2.0", "-MODEL")
        raw, files = self.new
        payload = json.loads(files[PAYLOAD])
        self.assertEqual(payload["recipient"], "Handover")
        self.assertEqual(payload["publicationSha256"], "655ec74e2cdf85b77155dbc7b81b3ceee8a29f23983b163b69bcd52bf3d30e0a")
        self.assertEqual(digest(files[NATIVE]), "1b3d103631ea5371c9008efdc964c7e7b040cc4b31ff6955efc4bbc870c77f08")
        native = read_package(PARENT / "files" / NATIVE)
        self.assertEqual(len(payload["geometry"]), 4)
        self.assertEqual({g["classId"] for g in payload["geometry"]},
                         {c["id"] for c in native["Classes"] if c["role"] != "document"})
        self.assertEqual({g["state"] for g in payload["geometry"]}, {"required"})
        self.assertEqual(next(c for c in payload["completeness"] if c["category"] == "geometry")["state"], "required")
        doc, = payload["documents"]
        rel, = payload["relations"]
        self.assertEqual((doc["ruleId"], doc["stageId"]), (native["DocumentRequirements"][0]["id"], payload["stageId"]))
        self.assertEqual(rel["ruleId"], native["Relations"][0]["id"])

    def test_rejects_old_pin_scope_and_wrong_profile_before_preview(self):
        trusted = dict(expected_scope="equipment-loads", expected_manifest_sha256=NEW_SHA,
                       expected_profile_version="0.2.0")
        for wrong in (dict(expected_scope="other"), dict(expected_manifest_sha256=OLD_SHA),
                      dict(expected_profile_version="0.1.0")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                inspect_package(*self.new, project_id="PS-01", purpose="E04", training=True, **(trusted | wrong))
        self.check_route(self.new, NEW_SHA, "0.2.0", "-MODEL")


if INTEGRATION:
    from handover.e04_draft import DraftE04Trust, inspect_draft_e04

    class HandoverPreviewTests(unittest.TestCase):
        def test_receiver_requires_current_pin_and_known_applicability(self):
            _, wire = model_wires()
            def preview(pin):
                trust = DraftE04Trust(project_id="PS-01", scope="equipment-loads", manifest_sha256=pin,
                                      profile_version="0.2.0")
                return inspect_draft_e04(*wire, trust=trust)
            with self.assertRaises(ValueError):
                preview(OLD_SHA)
            checked = preview(NEW_SHA)
            self.assertEqual(checked.scope, "equipment-loads")
            self.assertEqual(checked.unknown, ())
            self.assertEqual({g["state"] for g in checked.geometry}, {"required"})
            checked.require_known_applicability()
