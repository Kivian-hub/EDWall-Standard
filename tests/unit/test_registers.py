"""Synthetic reference model for S13–S15."""
import base64
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from src.adapters.intrinsic import resolve
from src.adapters.projects import ProjectStore
from src.exchange.ism import merge
from src.model import registers, permissible
from src.model.tagging import Block


def synthetic():
    return {
        "ISM Taxonomies":[dict(Id="Plant|Area|Water",ClassIds="P"),dict(Id="Plant|Area"),
                          dict(Id="Plant",Concept="Functional"),dict(Id="Team|ME",ClassIds="P"),
                          dict(Id="Team",Concept="Functional")],
        "ISM Functional Class Attributes":[dict(Class_Id="P", Id="FLOW"),dict(Class_Id="P", Id="TYPE")],
        "ISM Life Cycle Types":[dict(Id=k, Concept="Functional", MaturityLevels="0,5,8") for k in ("A","B")],
        "ISM Maturity Levels":[dict(Id=k, Presence=p) for k,p in
                               zip("058", ("Optional", "Preferred", "Required"))],
        "ISM Functional Classes":[dict(Id="P", Name="Pump", LifeCycleType="A",
                                       **{"Name de-DE":"Pumpe","Name fr-FR":"Pompe","Name en-GB":"Pump"})],
        "ISM Attributes":[dict(Id="FLOW", UomClassId="V", **{"Presence 0":"Optional","Presence 5":"Preferred",
                             "Presence 8":"Required","Discipline 5":"ME"}),
                          dict(Id="TYPE", ValidationType="Enumeration", ValidationRule="T")],
        "ISM UoM Class Units":[dict(Class_Id="V",Id=k) for k in ("H","S")],
        "ISM UoM Units":[dict(Id=k, Symbol=s, System="Metric") for k,s in zip("HSM",("m³/h","l/s","m"))],
        "ISM UoM Classes":[dict(Id="V", Name="Volume flow")],
        "ISM Enumerations":[dict(Id="T|A|B+"),dict(Id="T|A"),dict(Id="T"),dict(Id="D|ME"),
                            dict(Id="D",Aspect="Enumerations.Disciplines")],
    }


def files(fmt):
    book = Workbook()
    book.remove(book.active)
    queue = []
    def push(name, payload):
        queue.append(dict(name=name, data=base64.b64encode(payload).decode()))
    for name, rows in synthetic().items():
        cols = sorted(set().union(*(r.keys() for r in rows)))
        data = [cols] + [[r.get(k,"") for k in cols] for r in rows]
        if fmt == "CSV":
            buffer = StringIO()
            csv.writer(buffer).writerows(data)
            push(name+".csv", buffer.getvalue().encode())
        else:
            sheet = book.create_sheet(name)
            for row in data:
                sheet.append(row)
    if fmt == "XLSX":
        buffer = BytesIO()
        book.save(buffer)
        push("sample.xlsx", buffer.getvalue())
    return json.dumps(queue)


class Registers(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        folder = self.enterContext(tempfile.TemporaryDirectory(dir=tmp))
        self.store = ProjectStore(Path(folder))
        project = self.store.create("Synthetic")
        self.key = project.id
        with self.store.edit_standard(project, include_classes=True) as (m, w):
            resolve(m,w,synthetic())
        self.model = self.store.read_standard(self.key)
        self.cat = self.store.read_classes(self.key)
        self.obj = self.cat.classes[0].id
        self.attrs = {v.code:k for k,v in self.model.attributes.items()}
        self.records = self.model.definitions

    def test_all_aspect_consumers(self):
        from tests.unit.test_extensions import seed
        seed(self.model,self.cat,self.obj)
        def add(section, code, **data):
            return registers.edit(self.model,dict(section=section, Id=code, **data))
        roles = {self.obj:"tag"}
        providers = {"Disciplines":"enumeration/D"}
        for aspect in registers.ASPECTS:
            if aspect in providers:
                continue
            key = add("enumeration",aspect,Aspect="Enumerations."+aspect)
            add("item",aspect,Parent=key,Code="A")
            providers[aspect] = key
        bindings = {**registers.ASPECT_FIELDS,
                    "level":{"Discipline":"Disciplines"}, "property":{"relation":"AssociationTypes"}}
        observed = set()
        add("convention","Site")
        add("template","Pattern",RegularExpression="A",ApplicableFor="Validation")
        for group,fields in bindings.items():
            target = next(k for k in self.records if k.startswith(group+"/"))
            for field,aspect in fields.items():
                observed.add(aspect)
                self.records[target][field] = "ME" if field=="Discipline" else "A"
                registers.validate(self.model,roles)
                back = registers.index(self.model,roles)["back"]
                self.assertIn(target,back[providers[aspect]])
                self.records[target][field] = "UNKNOWN"
                with self.assertRaisesRegex(ValueError,"Code missing"):
                    registers.validate(self.model,roles)
                del self.records[target][field]
        for role,aspect in registers.CLASS_ASPECT.items():
            observed.add(aspect)
            self.assertEqual(registers.aspect_fields("class",role)["classification"],aspect)
        aspect = "SchemaInstancePropertyBackingList"
        field = self.records["field/Type"]
        del field["Choices"]
        field["List"] = providers[aspect]
        self.model.validate_classes(self.cat)
        self.assertIn("field/Type",registers.index(self.model,roles)["back"][providers[aspect]])
        observed.add(aspect)
        self.assertEqual(observed,set(registers.ASPECTS))

    def test_document_gates_and_no_level(self):
        def add(section, code, **data):
            return registers.edit(self.model,dict(section=section, Id=code, **data))
        empty = add("level","{null}",Presence="Not Applicable")
        self.records["cycle/A"]["Levels"].append(empty)
        doc = self.obj+"/passport/design"
        self.model.documents[doc] = {}
        target = "document/"+doc
        for n in self.records["cycle/A"]["Levels"]:
            add("gate","D"+n,Target=target,Level=n)
        registers.validate(self.model,{self.obj:"tag"})
        for n,expect in [("4","Optional"),("5","Preferred"),("7","Preferred"),("8","Required"),("","Not Applicable")]:
            self.assertEqual(registers.evaluate(self.model,self.obj,n)[target]["Presence"],expect)
        self.records["cycle/A"]["Levels"].remove(empty)
        with self.assertRaisesRegex(ValueError,"outside the class"):
            registers.validate(self.model,{self.obj:"tag"})

    def test_queue(self):
        for fmt in ("CSV","XLSX"):
            data, result = merge(files(fmt), {})
            self.assertFalse(result["errors"])
            self.assertEqual(data,synthetic())
            with self.store.edit_standard(self.store.open(self.key), include_classes=True) as (m,w):
                resolve(m,w,data)
                self.assertEqual(m.definitions,self.records)

    def test_units(self):
        m = self.model
        attr = self.attrs["FLOW"]
        params = dict(attr=attr, owner=self.obj, minimum="0",maximum="1",dataType="Decimal",
                      measure="measure/V",unit="unit/H",examples="21.05")
        permissible.edit(m,self.cat,params)
        before = m.attributes[attr]
        registers.edit(m,dict(section="unit",key="unit/H",Symbol="m³/hr"))
        self.assertEqual(m.attributes[attr],before)
        self.assertIn("property / P / FLOW",registers.consequences(m,self.cat,"unit/H"))
        with self.assertRaisesRegex(ValueError,"not permitted"):
            permissible.edit(m,self.cat,dict(params,unit="unit/M"))
        permissible.edit(m,self.cat,params)
        del self.records["unit/H"]
        with self.assertRaisesRegex(ValueError,"still in use"):
            m.validate_classes(self.cat)

    def test_lists_and_masks(self):
        m = self.model
        attr = self.attrs["TYPE"]
        m.bind(self.obj,attr)
        rule = m.save_rule("Synthetic",[m.save_block(Block("Type",attr))])
        m.nominate(self.cat,self.obj,rule,"Test")
        self.assertIn(r"B\+",m.calculate(self.cat,self.obj,rule).expression)
        key = registers.path("item","T|A|B+")
        registers.edit(m,dict(section="item",key=key,Parent="enumeration/T",Code="001"))
        self.assertIn("001",m.calculate(self.cat,self.obj,rule).expression)
        self.assertIn("rule / Synthetic",registers.consequences(m,self.cat,key))
        self.assertEqual(len(registers.ASPECTS),17)
        m.validate_classes(self.cat)
        self.records[key]["Parent"] = key
        with self.assertRaisesRegex(ValueError,"cycle"):
            m.validate_classes(self.cat)

    def test_bulk_and_library_constraints(self):
        from dataclasses import replace
        child = replace(self.cat.classes[0], id="child", code="C")
        cat = replace(self.cat, classes=(*self.cat.classes, child))
        attr = self.attrs["FLOW"]
        base = dict(attr=attr, dataType="Decimal", roles="tag", minimum="0", maximum="1", size="5,2")
        def change(**kwargs):
            return permissible.edit(self.model,cat,dict(base, **kwargs))
        local = dict(owner=self.obj, label="Flow at inlet", alsoAssign=child.id)
        self.records.pop("property/"+self.obj+"/"+attr)
        change()
        change(**local)
        before = self.model.encode()
        with self.assertRaisesRegex(ValueError,"distinct classes"):
            change(**local, maximum="3")
        self.assertEqual(self.model.encode(),before)
        change(owner=child.id, maximum="2", label="Local")
        change(size="6,2", maximum="unbounded", followLibrary="yes")
        first = self.records["property/"+self.obj+"/"+attr]
        second = self.records["property/child/"+attr]
        self.assertEqual((first["size"],first["maximum"],first["label"]),("6,2","unbounded","Flow at inlet"))
        self.assertEqual((second["size"],second["maximum"],second["label"]),("6,2","2","Local"))
        before = self.model.encode()
        with self.assertRaisesRegex(ValueError,"not applicable"):
            change(roles="equipment", followLibrary="yes")
        self.assertEqual(self.model.encode(),before)

    def test_inherited_maturity(self):
        from dataclasses import replace
        child = replace(self.cat.classes[0], id="child", code="C")
        cat = replace(self.cat, classes=(*self.cat.classes, child), parents=((child.id, self.obj),))
        self.records["class/child"] = dict(self.records["class/"+self.obj], cycle="cycle/B")
        inherited = "property/"+self.obj+"/"+self.attrs["FLOW"]
        local = "property/child/"+self.attrs["FLOW"]
        doc = self.obj+"/passport/detail"
        self.model.documents[doc] = {}
        self.model.basis["propagate"] = True
        def preview():
            return registers.evaluate(self.model,child.id,"5",cat)
        self.assertEqual(preview()[inherited]["Presence"],"Preferred")
        self.assertIn("document/"+doc,preview())
        self.records[local] = dict(self.records[inherited], Presence="Required")
        self.model.basis["propagate"] = False
        self.assertNotIn(inherited,preview())
        self.assertNotIn("document/"+doc,preview())
        self.assertEqual(preview()[local]["Presence"],"Required")

    def test_levels_and_identity(self):
        m = self.model
        target = "class/" + self.obj
        self.assertEqual(len([k for k in self.records if k.startswith("translation/")]),3)
        conv = registers.edit(m,dict(section="convention",Id="SQL"))
        self.assertEqual(self.records[conv]["Separator"],":")
        for code in ("Pump","pump"):
            registers.edit(m,dict(section="mapping",Id=code,Target=target,Convention=conv,Code=code))
        m.validate_classes(self.cat)
        key = "property/"+self.obj+"/"+self.attrs["FLOW"]
        for n, expected in [("4","Optional"),("5","Preferred"),("7","Preferred"),("8","Required"),("",None)]:
            row = registers.evaluate(m,self.obj,n)[key]
            self.assertEqual(row.get("Presence"),expected)
        self.assertEqual(registers.evaluate(m,self.obj,"5")[key]["Discipline"],"ME")
        other = registers.edit(m,dict(section="convention",Id="Plant",Separator="|"))
        registers.edit(m,dict(section="mapping",Id="Third",Target=target,Convention=other,Code="001"))
        translation = next(k for k,r in self.records.items() if k.startswith("translation/") and r["Culture"]=="culture/de-DE")
        registers.edit(m,dict(section="translation",key=translation,Target=target,Culture="culture/de-DE",Name="Pumpe A"))
        m.validate_classes(self.cat)
        self.assertEqual(self.records[translation]["Target"],target)
        self.assertEqual(self.records["mapping/Third"]["Code"],"001")
        self.records["cycle/A"]["Role"]="document"
        with self.assertRaisesRegex(ValueError,"role mismatch"):
            m.validate_classes(self.cat)

    def test_taxonomy(self):
        m = self.model
        target = "class/" + self.obj
        attr = "attribute/" + self.attrs["FLOW"]
        water, team = [registers.path("node",k) for k in ("Plant|Area|Water","Team|ME")]
        params = dict(section="default", Target=attr, Node=team, Id="team")
        first = registers.edit(m,dict(params,Node=registers.path("node","Plant|Area"),Id="flow",Value="0"))
        for fields, message in [({}, "value or unit"), (dict(Unit="unit/M"),"not permitted"),
                                (dict(Value="bad"),"numeric"),(dict(Value="1"),"Plant.*Team")]:
            k = registers.edit(m,dict(params,**fields))
            with self.assertRaisesRegex(ValueError,message):
                m.validate_classes(self.cat)
            del self.records[k]
        second = registers.edit(m,dict(params,Unit="unit/H"))
        m.validate_classes(self.cat)
        roles = {self.obj:"tag"}
        self.assertEqual(registers.index(m,roles)["defaults"][target][attr],dict(Value=first,Unit=second))
        with self.store.edit_standard(self.store.open(self.key),include_classes=True) as (copy,writer):
            parent = writer.create("tag","EQ","Equipment")
            writer.set_parent(self.obj,parent.id)
            member = next(k for k,r in copy.definitions.items() if r.get("Node")==water)
            registers.edit(copy,dict(section="membership",key=member,remove="yes"))
        self.assertEqual(dict(self.store.read_classes(self.key).parents)[self.obj],parent.id)
        self.assertEqual(sum(k.startswith("membership/") for k in self.store.read_standard(self.key).definitions),1)
