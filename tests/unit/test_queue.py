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
from src.demo import station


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

    def test_conflicts_and_repeated_rows(self):
        sources = example()+[upload("ISM Attributes.csv","Id,Name,Description\n001,Rate,{null}")]
        raw = json.dumps(sources)
        tables, report = merge(raw,{})
        self.assertEqual(report["conflictCount"],2)
        self.assertTrue(report["errors"])
        choices = {r["token"]:"incoming" if r["field"]=="Name" else "earlier" for r in report["conflicts"]}
        result, final = merge(raw,{},choices)
        self.assertFalse(final["errors"])
        self.assertNotEqual(final["fingerprint"],report["fingerprint"])
        self.assertEqual(result["ISM Attributes"][0]["Name"],"Rate")
        self.assertIn("Description",result["ISM Attributes"][0])
        self.assertTrue(merge(json.dumps(sources[::-1]),{},choices)[1]["errors"])
        raw = json.dumps([upload("ISM Attributes.csv","Id,Name,_ACTION\nA,Name,\nA,,delete")])
        _, report = merge(raw,{})
        choice, = report["conflicts"]
        self.assertEqual(choice["field"],"_ACTION")
        result, final = merge(raw,{},{choice["token"]:"incoming"})
        self.assertFalse(final["errors"])
        self.assertEqual(result["ISM Attributes"],[])
        raw = json.dumps([upload("ISM Extensions X.csv",
              "TargetNode,DefaultNamespacePrefix,PropertyName,PropertyValue\nA,site,Code,1\n,,Code,2\nB,,Code,3")])
        values, report = merge(raw,{})
        self.assertFalse(report["errors"])
        self.assertEqual(merge(raw,values)[0],values)

    def test_reconcile(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        office = self.enterContext(exclusive(root))
        user = office.issue("test")
        office.set_role("test","Creator")
        service = Service(office)
        req = dict(project="",mode="new",name="Check")
        def submit(items):
            req.update(files=json.dumps(items))
            result = service.request(user,dict(op="ismPreview",**req))
            self.assertFalse(result["errors"])
            return service.request(user,dict(op="ismApply",fingerprint=result["fingerprint"],**req))
        base = example()+[
            upload("ISM N&N Templates.csv","Id,ApplicableFor\nTAG,Validation"),
            upload("ISM N&N Elements.csv","Id,FixedValue\nD,-\nP,P"),
            upload("ISM N&N Template Elements.csv","Template_Id,Id\nTAG,D\nTAG,P\nTAG,D"),
            upload("ISM Functional Class Naming Tpl.csv","Class_Id,Id\nPUMP,TAG"),
            upload("ISM Extension Namespaces.csv","Prefix,Uri\nsite,urn:demo:site")]
        project = submit(base)["id"]
        def call(op, **args):
            return service.request(user,dict(op=op,project=project,**args))
        first = call("open")
        pump = next(iter(first["naming"]))
        self.assertEqual(len(first["naming"][pump][0]["parts"]),3)
        self.assertIn("namespace/site", first["model"]["definitions"])
        call("take",generation=first["generation"])
        req.update(project=project,mode="active",generation=first["generation"],started=call("open")["lock"]["started"])
        submit([upload("ISM Functional Class Attributes.csv","Class_Id,Id,_ACTION\nPUMP,001,delete"),
                upload("ISM Attributes.csv","Id,Description,Name\n001,{null},Rate"),
                upload("ISM Functional Classes.csv","Id,Name\nPUMP,Pump")])
        changed = call("open")
        self.assertFalse(any(k.startswith("property/") for k in changed["model"]["definitions"]))
        attr, = changed["attributes"].values()
        self.assertEqual((attr["ru"],attr["definition"]),("Rate","Rate"))
        self.assertIn("Pump",changed["classes"][0])
        self.assertEqual(changed["catalog"]["classes"][0]["id"],pump)
        req.update(generation=changed["generation"])
        submit([upload("ISM Attributes.csv","Id,_ACTION\n001,delete")])
        self.assertFalse(call("open")["attributes"])
        call("discard",generation=call("open")["generation"])
        self.assertEqual(first["model"],call("open")["model"])

    def test_invalid(self):
        for content in ("Id,ID\n1,2","Id,_ACTION\n001,Other","Name\nБез кода","Id,Name\n,Без кода"):
            _,r = merge(json.dumps([upload("ISM Attributes.csv",content)]),{})
            self.assertTrue(r["errors"])
        with self.assertRaisesRegex(ValueError,"A2"):
            merge(json.dumps([upload("a.xlsx",sheet([["Id"],["=2+2"]]))]),{})
        _,r = merge(json.dumps(example()[:1]),{})
        self.assertEqual(len(r["errors"]),2)

    def test_atomic(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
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
