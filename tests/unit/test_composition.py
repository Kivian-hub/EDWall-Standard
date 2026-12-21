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
from src.demo import station
from src.demo import publish


class Composition(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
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

    def test_two_workbooks_and_equivalent_csv(self):
        from io import BytesIO
        from openpyxl import Workbook
        from tests.unit.test_queue import upload
        sheets = [
            ("ISM Functional Class Attributes",["Id","Class_Id"],["SITE_REF","SITE"]),
            ("ISM Functional Classes",["Name","Id"],["Local station","SITE"]),
            ("ISM Attributes",["Id","Name"],["SITE_REF","Local reference"]),
        ]
        def workbook(name, tables):
            book = Workbook()
            book.remove(book.active)
            for title, header, values in tables:
                sheet = book.create_sheet(title)
                sheet.append(header)
                sheet.append(values)
            raw = BytesIO()
            book.save(raw)
            book.close()
            return upload(name,raw.getvalue())
        books = [workbook("links.xlsx",sheets[:2]),workbook("library.xlsx",sheets[2:])]
        csv = [upload(name+".csv",",".join(header)+"\n"+",".join(values))
               for name,header,values in reversed(sheets)]
        customer = self.call(self.base,"create",name="Customer",code="",edition="R1")["id"]
        self.update(customer,"75")
        publish(self.store,self.store.open(customer))
        self.pins.append(dict(id=customer,revision="R1"))
        sources = []
        for label,source in (("Books",books),("CSV",csv)):
            params = dict(files=json.dumps(source),mode="new",name=label)
            preview = self.call("", "ismPreview", **params)
            self.assertFalse(preview["errors"])
            key = self.call("", "ismApply", **params, fingerprint=preview["fingerprint"])["id"]
            first = self.call(key,"open")
            sources.append(first["model"]["definitions"]["ism"])
            data,plan = self.plan(key,self.pins)
            self.assertEqual(plan["unresolved"],0)
            self.call(key,"discard",generation=data["generation"])
            self.assertEqual(self.call(key,"open")["model"],first["model"])
            self.commit(key,self.pins)
            self.office.grant(key,"guest","reader")
            loaded = self.service.request(self.reader,dict(op="open",project=key))
            self.assertEqual(loaded["attributes"][self.attr]["high"],"75")
            self.assertIn("SITE",{c["code"] for c in loaded["catalog"]["classes"]})
            with self.assertRaises(Denied):
                self.service.request(self.reader,dict(op="take",project=key,generation=loaded["generation"]))
        self.assertEqual(sources[0],sources[1])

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

    def test_three_synapse_editions(self):
        self.three_editions()

    def three_editions(self, inspect_site=None):
        import re
        from src.exchange.contract import EXTENDED
        from src.exchange.extended import definitions
        from src.exchange.package import package
        from src.exchange.reader import read_package
        from src.exchange.files import save
        from tests.unit.test_extended import plant

        base = plant(self.store).id
        self.office.grant(base,"admin","editor")
        origin = self.store.read_standard(base)
        motor = next(c.id for c in self.store.read_classes(base).classes if c.code=="MOTOR")
        origin.profiles["Synapse"]["mappings"]["Classes/"+motor] = "Synapse-T-MOTOR"
        unit = next(k for k,v in origin.attributes.items() if v.code=="UNIT")
        sites = [self.call(base,"create",name=name,code="")["id"]
                 for name in ("Accept","Exception","Defer")]
        original = {}
        for site in sites:
            self.commit(site, [dict(id=base,revision="R1")])
            with self.store.edit_standard(self.store.open(site)) as m:
                m.profiles["Synapse"] = origin.profiles["Synapse"]
            publish(self.store,self.store.open(site))
            original[site] = package(self.store,site,"R1","Synapse",EXTENDED)
        with self.store.edit_standard(self.store.open(sites[1])) as m:
            m.override(unit,"project",replace(m.attributes[unit], length="3", example="140"),"Test exception")
        with self.store.edit_standard(self.store.open(base)) as m:
            m.save_attribute(replace(m.attributes[unit],length="5",example="01140"),unit)
        publish(self.store,self.store.open(base))
        pins = [dict(id=base,revision="R2")]
        self.commit(sites[0],pins)
        _,preview = self.plan(sites[1],pins)
        choices = {str(i):"project" for i,r in enumerate(preview["rows"]) if r["conflict"]}
        self.assertTrue(choices)
        self.commit(sites[1],pins,choices)
        self.plan(sites[2],pins)
        info = self.call(sites[2],"open")
        self.call(sites[2],"discard",generation=info["generation"])
        with tempfile.TemporaryDirectory(dir=self.office.root) as folder:
            for n,site in enumerate(sites):
                if n<2:
                    publish(self.store,self.store.open(site))
                rev = "R2" if n<2 else "R1"
                data = package(self.store,site,rev,"Synapse",EXTENDED)
                meta = definitions(data)["composition"]
                self.assertEqual(set(meta),{"pins"})
                self.assertEqual(meta["pins"][0]["revision"],rev)
                codes = {r["id"]:r["code"] for r in data["Classes"]}
                masks = {codes[r["class_id"]]:r["expression"] for r in data["ClassRules"]}
                prefix = ("01140","140","1140")[n]
                self.assertTrue(re.fullmatch(masks["PUMP"],prefix+"-UP-001A"))
                self.assertTrue(re.fullmatch(masks["MOTOR"],prefix+"-EM-020B"))
                self.assertFalse(re.fullmatch(masks["MOTOR"],prefix+"-UP-001A"))
                self.assertFalse(re.fullmatch(masks["PUMP"],prefix+"-EM-020B"))
                for fmt in ("CSV","XLSX"):
                    path = save(data,Path(folder)/(site+fmt),fmt)
                    self.assertEqual(read_package(path),data)
                self.assertEqual(package(self.store,site,"R1","Synapse",EXTENDED), original[site])
                if inspect_site:
                    inspect_site(prefix, {"R1":original[site], rev:data})
