"""Integrated Standard release invariants on synthetic data."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from src.demo import station, publish
from src.exchange.units import import_rows, export_rows
from src.i18n import using_language
from src.model.unit_migration import canonical_decimal
from src.model.units import UnitRegistry, UnitError
from src.server.access import exclusive, Denied
from src.server.service import Service


class StandardRelease(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        office = self.enterContext(exclusive(self.root))
        self.store = office.store
        self.project = publish(self.store, station(self.store)).id
        self.svc = Service(office)
        self.reader = office.issue("reader")
        self.reviewer = office.issue("reviewer")
        for name in ("reader", "reviewer"):
            office.grant(self.project, name, name)

    def ask(self, op, **fields):
        return self.svc.request(self.reader, dict(op=op, project=self.project, **fields))

    def test_conversion(self):
        before = self.store.path(self.project).read_bytes()

        def convert(value, source, target):
            return self.ask("unitConversion", value=value, source=source, target=target)["value"]

        self.assertIn("U-LS", self.ask("unitConversion")["options"])
        self.assertEqual(convert("1", "U-LS", "U-M3H"), "3.6")
        self.assertEqual(convert("0", "U-C-ABS", "U-K-ABS"), "273.15")
        self.assertEqual(convert("12", "U-C-DELTA", "U-K-DELTA"), "12")
        for pair in (("U-LS", "U-K-ABS"), ("U-C-ABS", "U-K-DELTA"), ("U-M3H", "U-LS")):
            with self.assertRaises(ValueError):
                convert("1", *pair)
        with using_language("ru"):
            self.assertEqual(convert("1,5", "U-LS", "U-M3H"), "5,4")
            with self.assertRaisesRegex(ValueError, "десятичное"):
                convert("1.5", "U-LS", "U-M3H")
        self.assertEqual(before, self.store.path(self.project).read_bytes())

    def test_stable_graph(self):
        current = self.ask("open")
        result = self.ask("relationships", units="stable", revision="R1",
                          generation=current["generation"], root="measure/Q-FLOW")
        self.assertEqual({n["id"] for n in result["nodes"] if n["kind"] == "unit"},
                         {"unit/U-LS", "unit/U-M3H"})

    def test_local_envelope(self):
        for fmt in ("CSV", "XLSX"):
            request = dict(revision="R1", destination="Synapse", format=fmt, bundle="3.0.0")
            with self.assertRaises(Denied):
                self.svc.request(self.reviewer, dict(op="export", project=self.project, **request))
            with ZipFile(BytesIO(self.ask("export", **request))) as archive:
                meta = json.loads(archive.read("manifest.json"))
                self.assertEqual(meta["version"], "3.0.0")
                self.assertEqual(meta["format"], fmt)
                self.assertEqual(set(archive.namelist()), {"manifest.json", *meta["files"]})
                for file, digest in meta["files"].items():
                    self.assertEqual(sha256(archive.read(file)).hexdigest(), digest)

    def test_empty_and_legacy(self):
        self.assertFalse(import_rows(export_rows(UnitRegistry())).units)
        self.assertEqual(canonical_decimal("1e2"), "100")
        with self.assertRaises(UnitError):
            canonical_decimal("1e100000000")
