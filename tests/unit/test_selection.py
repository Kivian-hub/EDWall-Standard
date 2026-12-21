"""Personal reports never filter a Synapse publication."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from openpyxl import load_workbook

from src.exchange.package import package
from src.server.access import Denied, exclusive
from src.server.service import Service
from src.demo import station
from src.demo import publish


class Selection(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        office = self.enterContext(exclusive(root))
        self.store = office.store
        self.key = publish(self.store, station(self.store)).id
        self.api = Service(office)
        self.tokens = {}
        for user, role in (("reader","reader"), ("other","reader"), ("reviewer","reviewer")):
            self.tokens[user] = office.issue(user)
            office.grant(self.key, user, role)
        self.ref = next(uid for uid,a in self.store.read_standard(self.key).attributes.items() if a.code=="REF")
        self.rows = ["attributes/"+self.ref, "classes/missing"]
        self.data = dict(op="selectionReport", list="Test", version="1", revision="R1", format="CSV")
        self.call(op="favourites", version="0", lists=json.dumps({"Test":self.rows}))

    def call(self, user="reader", **data):
        return self.api.request(self.tokens[user], dict(project=self.key, **data))

    def test_matrix(self):
        from src.server.service import Conflict
        project = self.store.open(self.key)
        cat = self.store.read_classes(self.key)
        m = self.store.read_standard(self.key)
        classes = [c.id for c in cat.classes]
        attrs = list(m.attributes)
        stage = next(iter(m.stages))
        req = dict(op="matrixReport", generation=project.generation,stage=stage,
                   objects=json.dumps(classes),attributes=json.dumps(attrs))
        rows = list(csv.reader(io.StringIO(self.call(**req,format="CSV").decode("utf-8-sig"))))
        book = load_workbook(io.BytesIO(self.call(**req,format="XLSX")),read_only=True)
        try:
            self.assertEqual(rows,[[v or "" for v in r] for r in book["Matrix"].values])
        finally:
            book.close()
        self.assertEqual(len(rows),len(classes)*len(attrs)+1)
        self.assertEqual({r[8] for r in rows[1:]},set(classes))
        self.assertEqual({r[9] for r in rows[1:]},set(attrs))
        with self.assertRaises(Conflict):
            self.call(**dict(req,generation=0,format="CSV"))
        for invalid in ("[]", '["missing"]',json.dumps([self.ref,self.ref])):
            with self.assertRaises(ValueError):
                self.call(**dict(req,attributes=invalid,format="XLSX"))
        self.assertEqual(self.store.open(self.key),project)

    def test_report(self):
        before = package(self.store, self.key, "R1", "Synapse", "2.0.0")
        raw = self.call(**self.data)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        self.assertEqual([r["record_id"] for r in rows], self.rows)
        self.assertEqual([r["available"] for r in rows], ["yes","no"])
        self.assertTrue(rows[0]["name"].startswith("'="))
        excel = self.call(**dict(self.data, format="XLSX"))
        book = load_workbook(io.BytesIO(excel), read_only=True)
        try:
            self.assertEqual(book.sheetnames, ["Favourites"])
            sheet = book.active
            self.assertEqual(sheet["J2"].value, rows[0]["name"][1:])
            self.assertEqual(sheet["J2"].data_type, "s")
            self.assertEqual(sheet["G3"].value, "no")
        finally:
            book.close()
        self.assertEqual(package(self.store, self.key, "R1", "Synapse", "2.0.0"), before)

    def test_access(self):
        with self.assertRaises(Denied):
            self.call("reviewer", **self.data)
        with self.assertRaises(ValueError):
            self.call("other", **self.data)
        self.call(op="favourites", version="1", lists=json.dumps({"Test":[]}))
        with self.assertRaises(ValueError):
            self.call(**self.data)
        with self.assertRaises(ValueError):
            self.call(**dict(self.data, version="2"))
