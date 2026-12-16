"""Isolated published fixtures. No customer or production data."""
import json
from dataclasses import replace
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from src.adapters.revisions import publication
from src.server.access import exclusive, Denied
from src.server.service import Service
from tests.fixtures.publication import station
from tests.unit.test_publication import publish


class Composition(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path(".local/tmp").resolve())))
        self.office = self.enterContext(exclusive(root))
        self.store = self.office.store
        self.token = self.office.issue("admin")
        self.office.set_role("admin", "Administrator")
        self.reader = self.office.issue("guest")
        self.office.set_role("guest", "Reader")
        self.service = Service(self.office)
        self.base = publish(self.store, station(self.store)).id
        self.office.grant(self.base, "admin", "editor")
        self.attr = next(k for k,v in self.store.read_standard(self.base).attributes.items() if v.code=="FLOW")
        self.project = self.call(self.base, "create", name="Synthetic site", code="")["id"]
        self.pins = [dict(id=self.base, revision="R1")]

    def call(self, key, op, **data):
        return self.service.request(self.token, dict(project=key, op=op, **data))

    def plan(self, key, pins, choices=None):
        p = self.call(key,"open")
        if not p["lock"]:
            self.call(key,"take",generation=p["generation"])
            p = self.call(key,"open")
        data = dict(generation=p["generation"], started=p["lock"]["started"], pins=json.dumps(pins),
                    choices=json.dumps(choices or {}),reason="Synthetic composition")
        result = self.call(key, "composePreview", **data)
        return dict(data,fingerprint=result["fingerprint"]), result

    def commit(self, key, pins, choices=None):
        data, result = self.plan(key, pins, choices)
        self.call(key, "composeSave", **data)
        p = self.call(key, "open")
        self.call(key,"accept",generation=p["generation"])
        return result

    def update(self, key, high):
        with self.store.edit_standard(self.store.open(key)) as m:
            m.override(self.attr,"project",replace(m.attributes[self.attr],high=high),"Test")

    def test_order_and_dependencies(self):
        for name, high in (("Region","80"),("Customer","75")):
            other = self.call(self.base,"create",name=name,code="",edition="R1")["id"]
            self.update(other,high)
            publish(self.store,self.store.open(other))
            self.pins.append(dict(id=other,revision="R1"))
        self.commit(self.project,self.pins)
        self.assertEqual(self.store.read_standard(self.project).attributes[self.attr].high,"75")
        data, plan = self.plan(self.project,self.pins[::-1])
        row = next(r for r in plan["rows"] if r["path"]==["attributes",self.attr,"high"])
        self.assertEqual((row["source"],row["result"]),(self.base,"100.00"))
        other = self.pins[-1]["id"]
        with self.assertRaises(ValueError):
            self.call(other,"retireStandard",generation=self.store.open(other).generation,reason="Test")
        for pins in (self.pins*2,[dict(id=self.base,revision="R8")],[dict(id=self.project,revision="R1")]):
            with self.assertRaises(ValueError):
                self.plan(self.project,pins)
        self.office.grant(self.project,"guest","reader")
        self.assertEqual(self.service.request(self.reader,dict(project=self.project,op="composition"))["items"],[])
        with self.assertRaises(Denied):
            self.service.request(self.reader,dict(project=self.project,op="composeSave",**data))
        self.call(self.project,"composeSave",**data)
        self.call(self.project,"undo",generation=data["generation"]+1)
        self.assertEqual(self.call(self.project,"open")["attributes"][self.attr]["high"],"75")

    def test_compare_files(self):
        import base64
        from src.exchange.files import save
        from src.exchange.package import package

        def files(key, fmt):
            package_rows = package(self.store,key,"R1","SQL")
            path = save(package_rows,self.office.root / ("example.xlsx" if fmt=="XLSX" else fmt),fmt)
            paths = [path] if path.is_file() else list(path.glob("*.csv"))
            return json.dumps([dict(name=f.name,data=base64.b64encode(f.read_bytes()).decode()) for f in paths])

        other = self.call(self.base,"create",name="Independent",code="",edition="R1")["id"]
        with self.store.edit_classes(self.store.open(other)) as writer:
            records = {c.code:c.id for c in self.store.read_classes(other).classes if c.role=="tag"}
            writer.rename(records["PUMP"],"New pump","Editor","Test")
            writer.set_parent(records["CHILD"],None)
            writer._db.execute("UPDATE class_record SET role='equipment' WHERE id=?", (records["CHILD"],))
            writer.create("tag","ALT","Насос")
        publish(self.store,self.store.open(other))
        a, b = files(self.base,"CSV"), files(other,"XLSX")
        before = self.store.catalog()
        generation = self.store.open(other).generation
        diff = self.call(other,"compareFiles",files=a,other=b,against="file",generation=generation)
        flags = {f for row in diff["rows"] for f in row["flags"]}
        self.assertTrue({"rename","role","removed","homonym"} <= flags)
        self.assertEqual(self.call(other,"compareFiles",files=b,against="R1",generation=generation)["rows"],[])
        self.assertEqual(self.store.catalog(),before)

    def test_deleted_class_conflict(self):
        self.commit(self.project,self.pins)
        key = next(c.id for c in self.store.read_classes(self.base).classes if c.code=="CHILD")
        with self.store.edit_classes(self.store.open(self.project)) as writer:
            writer.rename(key,"Local pump","Test","Exception")
        with self.store.edit_classes(self.store.open(self.base)) as writer:
            writer.retire(key)
        publish(self.store,self.store.open(self.base))
        new = [dict(id=self.base, revision="R2")]
        data, plan = self.plan(self.project,new)
        idx = next(i for i,r in enumerate(plan["rows"]) if r["conflict"])
        self.assertEqual(plan["rows"][idx]["path"],["classes",key])
        self.assertIsNone(plan["rows"][idx]["incoming"])
        self.commit(self.project,new,{str(idx):"project"})
        self.assertIn("Local pump",[c.name for c in self.store.read_classes(self.project).classes])

    def test_three_sites(self):
        projects = [self.project]+[self.call(self.base,"create",name=f"Test {i}",code="")["id"] for i in range(2)]
        for key in projects:
            self.commit(key,self.pins)
            publish(self.store,self.store.open(key))
        self.update(projects[1],"90")
        self.update(projects[2],"70")
        self.update(self.base,"90")
        publish(self.store,self.store.open(self.base))
        new = [dict(id=self.base,revision="R2")]
        for key in projects[:2]:
            self.assertEqual(self.commit(key,new)["unresolved"],0)
            self.assertEqual(self.store.read_standard(key).attributes[self.attr].high,"90")
        key = projects[2]
        data, plan = self.plan(key,new)
        self.assertEqual(plan["unresolved"],1)
        with self.assertRaises(ValueError):
            self.call(key,"composeSave",**data)
        idx = next(i for i,r in enumerate(plan["rows"]) if r["conflict"])
        data, result = self.plan(key,new,{str(idx):"project"})
        with patch("src.adapters.composition.check_links",side_effect=ValueError("Stop")):
            with self.assertRaises(ValueError):
                self.call(key,"composeSave",**data)
        self.assertEqual(self.call(key,"open")["generation"],data["generation"])
        copy = self.call(key,"composeCopy",name="Trial",**data)["id"]
        self.assertEqual(self.store.read_standard(copy).attributes[self.attr].high,"70")
        self.commit(key,new,{str(idx):"project"})
        self.assertEqual(self.store.read_standard(key).attributes[self.attr].high,"70")
        self.assertEqual(publication(self.store,key,"R1").model.attributes[self.attr].high,"100.00")
        with self.assertRaisesRegex(ValueError,"cycle"):
            self.plan(self.base,[dict(id=key,revision="R1")])
