import hashlib
import tempfile
import unittest
from pathlib import Path

from src.server.range_control import FILES
from src.server.range_setup import install


class RangeSetup(unittest.TestCase):
    def test_pins_separate_projects_and_failed_attempt_leaves_no_office(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out = base / "office"
            pins = {}
            for code in ("NPS", "KOT"):
                files = []
                for rel in FILES:
                    file = base / code / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text(code + rel, encoding="utf8")
                    files.append(hashlib.sha256(file.read_bytes()).hexdigest() + "  " + rel)
                manifest = base / code / "SHA256SUMS.txt"
                manifest.write_text("\n".join(files), encoding="utf8")
                pins[code] = hashlib.sha256(manifest.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                install(out, base, {**pins, "KOT": pins["NPS"]})
            self.assertFalse(out.exists())
            accounts, references = install(out, base, pins)
            self.assertEqual(len(set(accounts.values())), 16)
            self.assertEqual(len(references), 12)
            self.assertEqual(references["nps-r07"], "NPS-RDL-r07")
            self.assertNotIn("kot-owner", references)
            with self.assertRaises(FileExistsError):
                install(out, base, pins)

    def test_rotation_excludes_active_keys(self):
        from src.server.access import exclusive
        from src.server.range_setup import rotate
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with exclusive(root) as office:
                key = office.issue("nps-r07")
            with self.assertRaises(ValueError):
                rotate(root, "nps-r07")
            with exclusive(root) as office:
                self.assertEqual(office.identify(key)[0], "nps-r07")
