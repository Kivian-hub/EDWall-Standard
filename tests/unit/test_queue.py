"""Project terms here are synthetic and are unrelated to production ISM data."""
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from src.exchange.ism import merge
from src.server.access import exclusive, Denied
from src.server.service import Service, Conflict
from tests.fixtures.publication import station


def upload(name, content):
    raw = content.encode() if isinstance(content,str) else content
    return dict(name=name, data=b64encode(raw).decode())


def sheet(rows):
    book = Workbook()
    book.active.title="ISM Attributes"
    for row in rows:
        book.active.append(row)
    stream = BytesIO()
    book.save(stream)
    book.close()
    return stream.getvalue()


def example():
    return [upload("ism functional class attributes.csv","Id,Class_Id\n001,PUMP"),
            upload("ISM Functional Classes.csv","Name,iD\nНасос,PUMP"),
            upload("A.xlsx",sheet([["name","id","obsolete","Description","Name ru-RU"],
                                   ["Flow","001",False,"  X\nY  ","Расход"]]))]


class Queue(unittest.TestCase):
    def test_merge(self):
        queue = example()
        a,r = merge(json.dumps(queue),{})
        self.assertFalse(r["errors"])
        self.assertEqual(r["counts"],{"add":3})
        value = a["ISM Attributes"][0]
        self.assertEqual(value,{"Id":"001","Name":"Flow","Obsolete":"false","Description":"  X\nY  ",
                                "Name ru-RU":"Расход"})
        again, report = merge(json.dumps(queue[::-1]),a)
        self.assertEqual(again,a)
        self.assertEqual(report["counts"]["skip"],3)
        updates = [upload("ISM Attributes.csv",
                          "Id,Name,Description,_ACTION,Unknown\n001,,{null},,Z\n,,X,Note,\n002,Y,,Ignore,\n"),
                   upload("ISM Functional Class Attributes.csv","Class_Id,Id,_ACTION\nPUMP,001,Delete")]
        b,r = merge(json.dumps(updates),a)
        self.assertTrue(r["warnings"])
        self.assertEqual(r["counts"],dict(update=1,clear=1,skip=2,delete=1))
        self.assertNotIn("Description",b["ISM Attributes"][0])
        self.assertIn("Description",a["ISM Attributes"][0])
        self.assertEqual(b["ISM Attributes"][0]["Name"],"Flow")
        self.assertFalse(b["ISM Functional Class Attributes"])

    def test_invalid(self):
        for content in ("Id,ID\n1,2","Id,_ACTION\n001,Other","Name\nБез кода","Id,Name\n,Без кода"):
            _,r = merge(json.dumps([upload("ISM Attributes.csv",content)]),{})
            self.assertTrue(r["errors"])
        with self.assertRaisesRegex(ValueError,"A2"):
            merge(json.dumps([upload("a.xlsx",sheet([["Id"],["=2+2"]]))]),{})
        _,r = merge(json.dumps(example()[:1]),{})
        self.assertEqual(len(r["errors"]),2)

    def test_atomic(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path(".local/tmp").resolve())))
        office = self.enterContext(exclusive(root))
        p = station(office.store)
        service = Service(office)
        author = office.issue("alex")
        reader = office.issue("reader")
        office.grant(p.id,"alex","editor")
        office.grant(p.id,"reader","reader")
        req = dict(project=p.id,generation=p.generation)
        service.request(author,dict(op="take",**req))
        def opened():
            return service.request(author,dict(op="open",**req))
        before = opened()
        req.update(mode="active",started=before["lock"]["started"])
        bad = example()
        bad[1]=upload("ISM Functional Classes.csv","Id,ID\nPUMP,2")
        req["files"]=json.dumps(bad)
        report = service.request(author,dict(op="ismPreview",**req))
        self.assertTrue(report["errors"][0].startswith("2 · "))
        with self.assertRaises(ValueError):
            service.request(author,dict(op="ismApply",fingerprint=report["fingerprint"],**req))
        self.assertEqual(before["model"],opened()["model"])
        req["files"]=json.dumps(example())
        with self.assertRaises(Conflict):
            service.request(author,dict(op="ismApply",fingerprint=report["fingerprint"],**req))
        req["fingerprint"]=service.request(author,dict(op="ismPreview",**req))["fingerprint"]
        with self.assertRaises(Denied):
            service.request(reader,dict(op="ismApply",**req))
        for mode in ("new","copy"):
            preview = service.request(author,dict(req,op="ismPreview",mode=mode))
            result = service.request(author,dict(req,op="ismApply",mode=mode,name="Условная копия",
                                                 fingerprint=preview["fingerprint"]))
            self.assertEqual(len(office.store.read_standard(result["id"]).definitions["ism"]),3)
            model = office.store.read_standard(result["id"])
            catalog = office.store.read_classes(result["id"])
            pump = next(c.id for c in catalog.classes if c.role=="tag" and c.code=="PUMP")
            attr = next(k for k,a in model.attributes.items() if a.code=="001")
            self.assertIn(f"property/{pump}/{attr}",model.definitions)
            if mode=="copy":
                self.assertEqual(office.store.read_classes(result["id"]),office.store.read_classes(p.id))
        service.request(author,dict(op="ismApply",**req))
        self.assertTrue(opened()["model"]["definitions"])
        self.assertFalse(office.store.read_standard(p.id).definitions)
        service.request(author,dict(op="accept",generation=p.generation+1,project=p.id))
        self.assertTrue(office.store.read_standard(p.id).definitions)
