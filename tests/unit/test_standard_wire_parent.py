"""Synthetic Standard wire parent inspection and E12/E16 verify_closure tests (training)."""
import json
import sys
import unittest
from pathlib import Path

import os
ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = Path(os.environ.get('EDWALL_CONTRACTS_SRC', str(ROOT.parent.parent / 'Contracts' / 'src')))
if str(CONTRACTS) not in sys.path:
    sys.path.insert(0, str(CONTRACTS))
try:
    from edwall_contracts.package import inspect_package, verify_closure  # noqa: E402
    HAS_CONTRACTS = True
except ModuleNotFoundError:
    HAS_CONTRACTS = False
from src.exchange.e22 import read_wire  # noqa: E402

PARENT = ROOT / "tests/fixtures/standard_wire_ps01"
CLOSURE = ROOT / "tests/fixtures/standard_wire_closure"
PARENT_MANIFEST_SHA = "623ca932685b08f72db48f6f98346aa2ebe53541c7f31e1a76ab275a1a2b0ff2"
PARENT_PUBLICATION_SHA = "655ec74e2cdf85b77155dbc7b81b3ceee8a29f23983b163b69bcd52bf3d30e0a"
ROOT_SHA = {"E12": "06b61456088041e737b5756cfe75cca8016624e3b5cc8172b7f106fa1fe87ce9",
            "E16": "29a3c9d4b99864f1895475c2ef45c0c08d8f3d0ac66c9a44c8eef1a06703b7ba"}


@unittest.skipUnless(HAS_CONTRACTS, 'optional local Contracts source is not present')
class StandardWireParentTests(unittest.TestCase):
    def inspect_parent(self):
        raw, files = read_wire(PARENT)
        checked = inspect_package(raw, files, project_id="PS-01", purpose="E03", training=True)
        return checked, raw, files

    def test_parent_is_a_complete_synthetic_standard_envelope(self):
        checked, raw, files = self.inspect_parent()
        self.assertEqual(len(json.loads(raw)), 16)
        self.assertEqual(checked.manifest_sha256, PARENT_MANIFEST_SHA)
        self.assertEqual((checked.project_id, checked.package_id, checked.revision),
                         ("PS-01", "STD-2-L03-fixture", "1"))
        self.assertEqual((checked.kind, checked.purpose), ("standard", "E03"))
        self.assertTrue(checked.synthetic)
        self.assertFalse(checked.partial)
        self.assertEqual(checked.inputs, ())
        payload = json.loads(files["data/payload.json"])
        self.assertEqual(payload["nativeVersion"], "1.1.0")
        self.assertEqual(payload["format"], "xlsx")
        self.assertEqual(payload["publicationSha256"], PARENT_PUBLICATION_SHA)
        self.assertEqual(len(payload["rules"]), 2)
        self.assertEqual(payload["rules"][1]["field"], "check_code")
        self.assertIn("data/native.xlsx", files)

    def test_closure_accepts_the_new_parent_for_updated_audit_roots(self):
        packages = {}
        for name in ("E11", "E12", "E16"):
            raw, files = read_wire(CLOSURE / name)
            checked = inspect_package(raw, files, project_id="PS-01",
                                      purpose=json.loads(raw)["purpose"], training=True)
            packages[checked.identity] = checked
        parent, _, _ = self.inspect_parent()
        packages[parent.identity] = parent
        for name in ("E12", "E16"):
            root = next(item for item in packages.values()
                        if item.package_id == "AU8-" + name + "-01")
            self.assertEqual(root.manifest_sha256, ROOT_SHA[name])
            chain = verify_closure(root, lambda reference: packages.get(reference.identity), training=True)
            self.assertEqual([item.package_id for item in chain],
                             ["STD-2-L03-fixture", "AU8-E11-01", "AU8-" + name + "-01"])
            self.assertEqual(chain[0].reference, parent.reference)
            self.assertEqual(chain[0].manifest_sha256, PARENT_MANIFEST_SHA)


if __name__ == "__main__":
    unittest.main()
