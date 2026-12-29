"""Synthetic Synapse 2 standard and format-independent acceptance checks."""
from copy import deepcopy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import re
import tempfile
import unittest
from zipfile import ZipFile

from src.exchange.contract import LAB_SPEC, EXTENDED, PackageError, validate
from src.exchange.files import save
from src.exchange.extended import fingerprint
from src.exchange.package import package
from src.exchange.reader import read_package
from src.exchange.viewer import restore_attributes
from src.model import extensions, registers
from src.model.standard import Attribute
from src.server.access import exclusive
from src.server.service import Service
from src.demo import station
from tests.unit.test_conversion import upload
from src.demo import publish
from tests.unit.test_naming import seed as naming
from tests.unit.test_extensions import seed as forms


def plant(store, large=False, limited=False):
    project = station(store)
    with store.edit_classes(project) as w:
        w.enable_general()
        w.create("general", "ZONE", "Test area")
        if large:
            from src.adapters.classes import catalog
            pump = next(c.id for c in catalog(w._db).classes if c.code=="PUMP" and c.role=="tag")
            for n in range(2003):
                w.create("tag", f"SYN-{n:04}", f"Synthetic position {n}", pump if n<100 else None)
    cat = store.read_classes(project.id)
    pump = next(c.id for c in cat.classes if c.code == "PUMP" and c.role == "tag")
    with store.edit_standard(store.open(project.id)) as model:
        attrs = naming(model, cat, pump)
        records = model.definitions
        records["property/" + pump + "/" + attrs["TRAIN"]].update(validation="Enumeration", constraint="A\nB")
        records["property/" + pump + "/" + attrs["AREA"]].update(
            validation="RegularExpression", constraint="114[0-1]")
        records["property/" + pump + "/" + attrs["NUMBER"]]["size"] = "4"
        forms(model, cat, pump)
        extensions.save(model, dict(owner=pump, key="instance/Equipment",
            cells=json.dumps({"layout/Items":[{"field/Ref":"X01","field/Sizes":"1,10"}]})))

        def add(section, code, **kw):
            return registers.edit(model, dict(section=section, Id=code, **kw))
        if limited:
            motor = next(c.id for c in cat.classes if c.code == "MOTOR")
            unsupported = add("template","MotorAlternative",RegularExpression=r"EM-.{4}",ApplicableFor="Validation")
            add("naming","MotorAlternative",Template=unsupported,Target="class/"+motor)
        target = "class/" + pump
        taxonomy = add("taxonomy", "Site", Role="tag")
        node = add("node", "North", Parent=taxonomy)
        add("membership", "PumpSite", Node=node, Target=target)
        add("default", "DefaultTrain", Node=node, Target="attribute/"+attrs["TRAIN"], Value="B")
        records["template/Pump"]["Description"] = "North 🌍" * 5100
        alt = add("template", "Alternate", RegularExpression="ALT-[0-9]{3}", ApplicableFor="Validation")
        add("naming", "Alternate", Template=alt, Target=target, SortOrder="1")
        for use in ("Allocation", "None"):
            tpl = add("template", use, ApplicableFor=use)
            add("naming", use, Template=tpl, Target=target)
            elem = add("element", use, FixedValue="SKIP-" + use.upper())
            add("occurrence", use, Template=tpl, Element=elem)
        if large:
            from src.model.standard import Attribute
            for n in range(1705-len(model.attributes)):
                model.save_attribute(Attribute(f"ATTR-{n:04}",f"Test {n}","Synthetic specification"))
        model.validate_classes(cat)
    return publish(store, store.open(project.id))


class Extended(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        self.office = self.enterContext(exclusive(self.root))
        self.token = self.office.issue("owner")
        self.office.set_role("owner", "Creator")
        self.svc = Service(self.office)
        self.store = self.office.store
        self.p = plant(self.store)
        self.office.grant(self.p.id, "owner", "editor")
        self.data = package(self.store, self.p.id, "R1", "Synapse", EXTENDED)

    def test_effective(self):
        with self.assertRaises(ValueError):
            package(self.store, self.p.id, "R1", "Synapse")

        d = self.data
        schema = Path(__file__).resolve().parents[2] / "schemas/exchange/2.0.0/schema.json"
        self.assertEqual(LAB_SPEC, json.loads(schema.read_text(encoding="utf8")))
        self.assertEqual(len(d), 27)
        self.assertEqual(len(d["ClassProperties"]), 6)
        self.assertEqual(len(d["ClassTemplates"]), 8)
        for t in d["ClassTemplates"]:
            if t["purpose"] in ("None", "Allocation"):
                self.assertIsNone(t["expression"])
            elif t["position"] == 1:
                self.assertRegex("ALT-007", t["expression"])
            else:
                self.assertIsNone(t["limitation"])
                self.assertTrue(re.fullmatch(t["expression"], "1140-P+-001-A"))
                self.assertFalse(re.fullmatch(t["expression"], "1140-P+-01"))
                parts = [r for r in d["TemplateParts"] if r["owner_id"] == t["id"]]
                self.assertEqual(parts[4]["sequence_scope"], "Area, Code")
                self.assertEqual(parts[1]["element_id"], parts[3]["element_id"])
                self.assertNotEqual(parts[1]["occurrence_id"], parts[3]["occurrence_id"])

    def test_quantity_survives_shared_unit_symbol_and_missing_unit(self):
        expected = (
            Attribute("CFIHOS-SYN-1", "Base pressure", "Synthetic", kind="decimal",
                      quantity="CFIHOS · Pressure", unit="bar"),
            Attribute("CUSTOM-SYN-1", "Local pressure", "Synthetic", kind="decimal",
                      quantity="Project · Pressure", unit="bar"),
            Attribute("CFIHOS-SYN-2", "Independent number", "Synthetic", kind="decimal",
                      quantity="CFIHOS · Number"),
        )
        with self.store.edit_standard(self.p) as model:
            keys = [model.save_attribute(item) for item in expected]
        publish(self.store, self.store.open(self.p.id))
        rows = package(self.store, self.p.id, "R2", "Synapse", EXTENDED)
        for fmt, name in (("CSV", "csv"), ("XLSX", "synapse.xlsx")):
            restored = SimpleNamespace(attributes={})
            restore_attributes(restored, read_package(save(rows, self.root / name, fmt)))
            self.assertEqual([restored.attributes[key] for key in keys], list(expected))

    def test_signed_sources(self):
        from src.exchange.extended import integer_pattern
        from src.model.naming import render
        from itertools import product
        for source, pad, width in product((True, False), ("0","X","+"), (0,2,4)):
            pattern = integer_pattern({"size":"3"} if source else None,width,4,pad)
            element = {"MaxNumberOfCharacters":"4"}
            if width:
                element.update(MinNumberOfCharacters=str(width), PaddingCharacter=pad)
            for raw in (["1", "98", "003", "+1", "-23", "+123"] if source else ["1","98","003","0111"]):
                rendered = render("test", element, "Integer", raw)
                self.assertTrue(re.fullmatch(pattern, rendered), (pattern, rendered))
            for invalid in ("","A","12345","-","1-2"):
                self.assertFalse(re.fullmatch(pattern, invalid))

    def test_same_labels_in_two_synthetic_lists_survive_replacement(self):
        from dataclasses import replace
        from src.demo import sample_plant
        from src.exchange.contract import EDWALL, EDWALL_PROFILE, VERSION

        project = sample_plant(self.store)
        ids = {a.code: key for key, a in self.store.read_standard(project.id).attributes.items()
               if a.code in ("FLUID", "MAT")}
        self.assertEqual(len(ids), 2)
        original = package(self.store, project.id, "R2", "Synapse", EXTENDED)
        with self.store.edit_standard(project) as model:
            for key in ids.values():
                attr = model.attributes[key]
                model.save_attribute(replace(attr, ru="Категория", en="Category",
                                             values={**attr.values, "001": "Пример"}), key)
        project = publish(self.store, self.store.open(project.id))
        with self.store.edit_standard(project) as model:
            key = ids["FLUID"]
            attr = model.attributes[key]
            values = {code: value for code, value in attr.values.items() if code != "001"}
            model.save_attribute(replace(attr, values={**values, "002": "Пример"}), key)
        publish(self.store, self.store.open(project.id))

        unchanged = None
        archived = {}
        profiles = (("Synapse", VERSION), ("Synapse", EXTENDED), (EDWALL_PROFILE, EDWALL))
        def dictionary(rows):
            return {table: {r["id"]: {k: v for k, v in r.items() if k != "package_id"}
                            for r in rows[table]} for table in (
                                "Classes", "Relations", "Hierarchy", "Units", "Attributes", "Translations", "Lists")}
        for rev in ("R3", "R4"):
            data = package(self.store, project.id, rev, "Synapse", EXTENDED)
            lists = {row["list_id"]: row for row in data["ListValues"] if row["name"] == "Пример"}
            self.assertEqual(set(lists), set(ids.values()))
            self.assertEqual(len({r["id"] for r in lists.values()}), 2)
            self.assertEqual(lists[ids["FLUID"]]["code"], "001" if rev == "R3" else "002")
            self.assertEqual(lists[ids["MAT"]]["code"], "001")
            if unchanged:
                self.assertEqual(lists[ids["MAT"]]["id"], unchanged)
            unchanged = lists[ids["MAT"]]["id"]
            translations = {(row["target_id"], row["language"], row["name"])
                            for row in data["Translations"] if row["target_id"] in ids.values()}
            self.assertEqual(translations, {(key, lang, text) for key in ids.values()
                                            for lang, text in (("ru", "Категория"), ("en", "Category"))})
            for dest, version in profiles:
                selected = package(self.store, project.id, rev, dest, version)
                expected = {(r["list_id"], r["id"], r["code"], r["name"]) for r in data["ListValues"]}
                self.assertEqual(expected, {(r["list_id"], r["id"], r["code"], r["name"])
                                            for r in selected["ListValues"]})
                self.assertEqual(dictionary(selected), dictionary(data))
                if rev == "R3":
                    archived[version] = selected
                else:
                    self.assertEqual(dictionary(archived[version]), dictionary(selected))
                for fmt, suffix in (("CSV", ""), ("XLSX", ".xlsx")):
                    actual = read_package(save(selected, self.root / (rev + "-" + version + suffix), fmt))
                    self.assertEqual(actual, selected)
        for dest, version in profiles:
            self.assertEqual(package(self.store, project.id, "R3", dest, version), archived[version])
        self.assertEqual(package(self.store, project.id, "R2", "Synapse", EXTENDED), original)

    def test_incomplete_alternative(self):
        from src.i18n import using_language
        p = plant(self.store,limited=True)
        self.office.grant(p.id,"owner","editor")
        for lang,warning in (("en","The basic format does not support this expression syntax."),
                             ("ru","Базовый формат не поддерживает такой синтаксис выражения.")):
            with using_language(lang):
                result = self.svc.request(self.token,dict(op="inventory",destination="Synapse",
                    project=p.id, revision="R1",schemaVersion=EXTENDED))
            for part in (warning,"MOTOR","MotorAlternative","dialect"):
                self.assertIn(part,result["description"])
            notes = "\n".join(result["notes"])
            for label in (warning, "MOTOR", "MotorAlternative"):
                self.assertIn(label, notes)
            self.assertNotRegex(notes, r"dialect|template/|ClassTemplates")
            self.assertIn("без исполняемого правила" if lang == "ru" else "without an executable check", notes)

    def test_chunks_and_dialect(self):
        from src.exchange.extended import definitions, project
        model = self.store.read_standard(self.p.id)
        model.definitions["template/Alternate"].update(Description="North 🌍" * 5100, RegularExpression=r"ALT-.{3}")
        output = project(model,self.store.read_classes(self.p.id))
        self.assertGreater(len(output["DefinitionChunks"]), 1)
        output["DefinitionChunks"].reverse()
        self.assertEqual(definitions(output), model.definitions)
        for t in output["ClassTemplates"]:
            if t["template_id"] == "template/Alternate":
                self.assertIsNone(t["expression"])
                self.assertEqual(t["limitation"], "dialect")

    def test_reject(self):
        for table, field, value in (("TemplateParts","position",55), ("TemplateParts","element_id","unknown"),
                ("ClassTemplates","purpose","Allocation"), ("ClassTemplates","expression","^.*$"),
                ("ClassProperties","definition_id","template/Alternate"), ("Definitions","payload","{"),
                ("Manifest","profile_version","1")):
            with self.subTest(table=table, field=field), self.assertRaises(PackageError):
                d = deepcopy(self.data)
                d[table][0][field] = value
                key = fingerprint(d)
                for rows in d.values():
                    for row in rows:
                        row["package_id"] = key
                validate(d)

    def test_service(self):
        def request(**kw):
            return self.svc.request(self.token, kw)
        args = dict(destination="Synapse", project=self.p.id, revision="R1")
        self.assertTrue(request(op="inventory", **args)["blocked"])
        args["schemaVersion"] = EXTENDED
        self.assertIn("ClassTemplates", request(op="inventory", **args)["description"])
        for fmt in ("CSV", "XLSX"):
            path = save(self.data, self.root / ("initial.xlsx" if fmt == "XLSX" else "initial"), fmt)
            files = upload(path)
            view = request(op="viewFile", files=files)
            self.assertEqual(view["tables"], self.data)
            params = dict(files=files, fingerprint=view["fingerprint"])
            for dest in ("CSV", "XLSX"):
                raw = request(op="convertFile", format=dest, **params)
                output = self.root / (fmt + dest)
                if dest == "CSV":
                    with ZipFile(io.BytesIO(raw)) as z:
                        z.extractall(output)
                else:
                    output = output.with_suffix(".xlsx")
                    output.write_bytes(raw)
                self.assertEqual(read_package(output), self.data)
                reopened = upload(output)
                result = request(op="viewFile", files=reopened)
                self.assertEqual(result["fingerprint"],view["fingerprint"])
                key = request(op="copyFile", name=fmt+" to "+dest, code="",
                              files=reopened, fingerprint=result["fingerprint"])["id"]
                self.assertNotEqual(key,self.p.id)
                copied = self.store.read_standard(key)
                original = self.store.read_standard(self.p.id)
                self.assertEqual(copied.definitions, original.definitions)
                self.assertEqual(copied.rules, original.rules)
                self.assertEqual(copied.documents, original.documents)
        self.assertEqual(package(self.store,self.p.id,"R1","Synapse",EXTENDED),self.data)
