"""EW-04 alignment: re-confirm E04 PS-01/1 and the addressed model-required PS-01 variant."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

from src.exchange.e22 import _contracts

ROOT = Path(__file__).resolve().parents[2]
EDWALL = ROOT.parents[1]
EV = ROOT.parent / ".local/codex/qa/EW04-alignment-model-E04-c5f6cfa2a0c24179"
OLD = ROOT.parent / ".local/codex/qa/EW02-E04-wire-d203ba3bd5e04980/e04-package"
E03 = ROOT.parent / ".local/codex/qa/AU8-STD-2-L03-fixture-5b7fb28e10b041da/package"
NEW = EV / "e04-model-required"
SHA = lambda b: hashlib.sha256(b).hexdigest()
OLD_SHA = "02cfa8ec4807ac3a98e40831fab08013449fba33b3999a8e91a4b455107adf90"
NEW_SHA = "4e9c6103f9a4a3be6e4b7d100a311a6d3e41980cf6bb1597479b70913a8ea938"
E03_SHA = "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2"


def read(folder):
    folder = Path(folder)
    raw = (folder / "manifest.json").read_bytes()
    files = {p.relative_to(folder / "files").as_posix(): p.read_bytes()
             for p in (folder / "files").rglob("*") if p.is_file()}
    return raw, files


HAS_EVIDENCE = NEW.is_dir() and OLD.is_dir() and E03.is_dir()


@unittest.skipUnless(HAS_EVIDENCE, 'optional local EW evidence fixtures are not present in a clean clone')
class E04AlignmentModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _contracts()
        from edwall_contracts.package import inspect_package
        cls.inspect_package = staticmethod(inspect_package)

    def parent(self):
        raw, files = read(E03)
        return self.inspect_package(raw, files, project_id="PS-01", purpose="E03", training=True)

    def test_e04_ps01_1_is_reconfirmed_and_its_root_matches_the_common_root(self):
        from edwall_contracts.package import verify_closure
        raw, files = read(OLD)
        self.assertEqual(SHA(raw), OLD_SHA)
        m = json.loads(raw)
        self.assertEqual((m["projectId"], m["packageId"], m["revision"], m["scope"]),
                         ("PS-01", "STD-2-L03-fixture-E04", "1", "equipment-loads"))
        self.assertEqual(m["profileVersion"], "0.1.0")
        self.assertEqual(m["inputs"][0]["manifestSha256"], E03_SHA)
        checked = self.inspect_package(raw, files, project_id="PS-01", purpose="E04", training=True)
        self.assertEqual(checked.manifest_sha256, OLD_SHA)
        chain = verify_closure(checked, lambda ref: self.parent() if ref.identity == self.parent().identity else None,
                               training=True)
        self.assertEqual([p.package_id for p in chain], ["STD-2-L03-fixture", "STD-2-L03-fixture-E04"])
        ledger = json.loads((EDWALL / ".local/ew04/alignment.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger["candidate"]["E04"]["manifestSha256"], OLD_SHA)
        self.assertEqual(ledger["commonRoot"]["manifestSha256"], E03_SHA)

    def test_model_required_e04_is_addressed_020_ps01_and_requires_geometry(self):
        from edwall_contracts.package import verify_closure
        raw, files = read(NEW)
        self.assertEqual(SHA(raw), NEW_SHA)
        m = json.loads(raw)
        self.assertEqual((m["projectId"], m["packageId"], m["revision"], m["scope"], m["profileVersion"], m["payloadVersion"]),
                         ("PS-01", "STD-2-L03-fixture-E04-MODEL", "1", "equipment-loads", "0.2.0", "0.2.0"))
        self.assertEqual(m["inputs"][0]["manifestSha256"], E03_SHA)
        payload = json.loads(files["data/payload.json"])
        self.assertEqual(payload["recipient"], "Handover")
        self.assertEqual(payload["publicationSha256"], "655ec74e2cdf85b77155dbc7b81b3ceee8a29f23983b163b69bcd52bf3d30e0a")
        self.assertEqual(len(payload["geometry"]), 4)
        self.assertEqual({g["state"] for g in payload["geometry"]}, {"required"})
        self.assertEqual(next(c for c in payload["completeness"] if c["category"] == "geometry")["state"], "required")
        self.assertEqual(len(payload["documents"]), 1)
        self.assertEqual(len(payload["relations"]), 1)
        changed = self.inspect_package(raw, files, project_id="PS-01", purpose="E04", training=True,
                                       expected_profile_version="0.2.0", expected_scope="equipment-loads",
                                       expected_manifest_sha256=NEW_SHA)
        self.assertEqual(changed.manifest_sha256, NEW_SHA)
        chain = verify_closure(changed, lambda ref: self.parent() if ref.identity == self.parent().identity else None,
                               training=True)
        self.assertEqual([p.package_id for p in chain], ["STD-2-L03-fixture", "STD-2-L03-fixture-E04-MODEL"])
        self.assertNotEqual(NEW_SHA, OLD_SHA)
        self.assertEqual(SHA(files["data/native.xlsx"]),
                         "1b3d103631ea5371c9008efdc964c7e7b040cc4b31ff6955efc4bbc870c77f08")

    def test_handover_draft_preview_accepts_the_model_required_variant(self):
        raw, files = read(NEW)
        if str(EDWALL / "Handover/src") not in sys.path:
            sys.path.insert(0, str(EDWALL / "Handover/src"))
        from handover.e04_draft import DraftE04Trust, inspect_draft_e04
        preview = inspect_draft_e04(raw, files, trust=DraftE04Trust(
            project_id="PS-01", scope="equipment-loads", manifest_sha256=NEW_SHA, profile_version="0.2.0"))
        self.assertEqual(preview.scope, "equipment-loads")
        self.assertEqual(preview.unknown, ())
        self.assertEqual({g["state"] for g in preview.geometry}, {"required"})
        preview.require_known_applicability()


if __name__ == "__main__":
    unittest.main()
