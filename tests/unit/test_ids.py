"""Draft IDS exports retain text codes, published identities and an explicit loss review."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET

from src.adapters.projects import ProjectStore
from src.adapters.revisions import publication
from src.demo import publish
from src.exchange.contract import EDWALL, EDWALL_PROFILE
from src.exchange.extended import fingerprint
from src.exchange.files import save
from src.exchange.ids import IDS, XSD, draft, preview
from src.exchange.inspection import native_csv
from src.exchange.package import Package
from src.i18n import using_language
from src.model.profiles import settings
from src.model.standard import Attribute
from tools.ids_export import load, mapping, review


def published(folder):
    """Recreate the equipment rule from the control plant using fresh native IDs."""
    control = Path(__file__).parents[1] / "fixtures/control/project.json"
    source = json.loads(control.read_bytes())
    store = ProjectStore(folder)
    project = store.create("Synthetic equipment", "PUMP")
    with store.edit_classes(project) as editor:
        pump = editor.create("equipment", "PUMP", "Pump").id
        pos = editor.create("tag", "PUMP", "Position").id
        doc = editor.create("document", "PASS", "Pump passport").id
    with store.edit_standard(store.open(project.id)) as model:
        model.profiles["Synapse"] = settings({}, "ECMAScript", 2048)
        stage = model.add_term("stages", source["stages"]["SUPPLY"])
        source_id = model.add_term("sources", "Vendor")
        owner = model.add_term("disciplines", "Mechanical")
        field = model.save_attribute(Attribute("DESIGN", "Код исполнения", "Design code", en="Design code",
                                                kind="list", values=source["lists"]["DESIGNS"]))
        model.assign(field, stage, owner, source_id)
        key = "/".join((pump, field, stage))
        model.decide(key, "required", "Equipment selection")
        model.decide("/".join((pos, field, stage)), "undetermined", "Not decided")
        model.documents["/".join((pos, doc, stage))] = dict(state="required", discipline=owner, reason="Passport")
    publish(store, store.open(project.id))
    tables = Package(publication(store, project.id, "R1"), EDWALL_PROFILE, EDWALL).assemble()
    target = dict(entity="IFCPUMP", propertySet="TrainingSupply", baseName="DesignCode", dataType="IFCIDENTIFIER")
    return store, tables, dict(packageId=tables["Manifest"][0]["package_id"], ifcVersion="IFC4",
                               stageId=stage, properties={key: target})


class Projection(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.store, self.rows, self.choices = published(self.home / "db")
        self.key = next(iter(self.choices["properties"]))
        self.project = self.rows["Manifest"][0]["project_id"]

    def test_matching_xml_for_three_input_formats_and_two_languages(self):
        folder = save(self.rows, self.home / "Csv", "CSV")
        book = save(self.rows, self.home / "Equipment.xlsx", "XLSX")
        archive = self.home / "Equipment.zip"
        archive.write_bytes(native_csv(self.rows))
        reference = None
        for lang, warning in (("en", "No independent validation"), ("ru", "Независимая проверка")):
            with using_language(lang):
                for path in (folder, book, archive):
                    with self.subTest(lang=lang, path=path.name):
                        rows = load(path)
                        plan = preview(rows, self.choices)
                        self.assertIn(warning, review(plan))
                        self.assertFalse(plan["blocked"] or plan["fullCompliance"] or plan["independentValidation"])
                        self.assertEqual(len(plan["supported"]), 1)
                        self.assertEqual(plan["supported"][0]["ruleId"], self.key)
                        self.assertEqual({reason for cell in plan["omitted"] for reason in cell["reasons"]},
                                         {"role", "unmapped", "undetermined", "document"})
                        raw = draft(rows, self.choices, plan["reviewSha256"])
                        if reference is None:
                            reference = raw, plan
                        self.assertEqual(reference, (raw, plan))
                        doc = ET.fromstring(raw)
                        ns = {"i": IDS, "xs": XSD}
                        spec, = doc.findall("i:specifications/i:specification", ns)
                        self.assertEqual(spec.get("identifier"), self.key)
                        scope = spec.find("i:applicability", ns)
                        self.assertEqual(scope.attrib, {"minOccurs": "0", "maxOccurs": "unbounded"})
                        self.assertEqual(scope.findtext("i:entity/i:name/i:simpleValue", namespaces=ns), "IFCPUMP")
                        prop = spec.find("i:requirements/i:property", ns)
                        self.assertEqual(prop.attrib, {"dataType": "IFCIDENTIFIER", "cardinality": "required"})
                        self.assertEqual(prop.findtext("i:propertySet/i:simpleValue", namespaces=ns), "TrainingSupply")
                        self.assertEqual(prop.findtext("i:baseName/i:simpleValue", namespaces=ns), "DesignCode")
                        enum = prop.findall("i:value/xs:restriction/xs:enumeration", ns)
                        self.assertEqual([v.get("value") for v in enum], ["001", "002"])

    def test_no_silent_relaxation_of_a_selected_rule(self):
        before = preview(self.rows, self.choices)
        target = self.choices["properties"][self.key]
        position = next(r["id"] for r in self.rows["Requirements"] if r["role"] == "tag")
        for selected in ({}, {position: target}, {**self.choices["properties"], position: dict(target, entity="IFCVALVE")}):
            altered = dict(self.choices, properties=selected)
            plan = preview(self.rows, altered)
            self.assertTrue(plan["blocked"])
            with self.assertRaises(ValueError):
                draft(self.rows, altered, plan["reviewSha256"])
        changed = dict(self.choices, properties={self.key: dict(target, baseName="Another")})
        with self.assertRaisesRegex(ValueError, "changed"):
            draft(self.rows, changed, before["reviewSha256"])
        self.assertEqual(before, preview(self.rows, self.choices))

    def test_bad_mapping_stops_before_xml(self):
        target = self.choices["properties"][self.key]
        position = next(r["id"] for r in self.rows["Requirements"] if r["role"] == "tag")
        for change in (dict(packageId="R2"), dict(ifcVersion="IFC2X3"), dict(stageId="supply"),
                       dict(properties={"missing": target}), dict(properties={position: target, self.key: target}),
                       dict(properties={self.key: dict(target, dataType="IFCINTEGER")}),
                       dict(properties={self.key: dict(target, entity="PUMP")}),
                       dict(properties={self.key: dict(target, baseName="X" * 256)}),
                       dict(properties={self.key: dict(target, propertySet="Test\nSupply")}),
                       dict(properties={self.key: dict(target, codes=["003"])})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                preview(self.rows, self.choices | change)
        file = self.home / "Mapping.json"
        file.write_text('{"properties":{"same":1,"same":2}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            mapping(file)

    def test_recomputed_digest_does_not_authorize_changed_table(self):
        rows = deepcopy(self.rows)
        rows["ListValues"][0]["name"] = "Altered"
        value = fingerprint(rows)
        for table in rows.values():
            for row in table:
                row["package_id"] = value
        with self.assertRaisesRegex(ValueError, "tables differ"):
            preview(rows, dict(self.choices, packageId=value))

    def test_critical_evidence_and_replaced_code_keep_earlier_publication(self):
        before = preview(self.rows, self.choices)
        first = draft(self.rows, self.choices, before["reviewSha256"])
        with self.store.edit_standard(self.store.open(self.project)) as model:
            field = self.key.split("/")[1]
            model.save_attribute(replace(model.attributes[field], values={"001": "Main", "003": "Other"}), field)
            model.decide(self.key, "required", "Supply", evidence="certificate", criticality="blocking")
        publish(self.store, self.store.open(self.project))
        rows = Package(publication(self.store, self.project, "R2"), EDWALL_PROFILE, EDWALL).assemble()
        with self.assertRaisesRegex(ValueError, "mapping"):
            preview(rows, self.choices)
        updated = dict(self.choices, packageId=rows["Manifest"][0]["package_id"])
        plan = preview(rows, updated)
        self.assertTrue(plan["blocked"])
        self.assertIn("evidence", next(r["reasons"] for r in plan["omitted"] if r["ruleId"] == self.key))
        for lang, expected in (("en", "Certificate"), ("ru", "Сертификат")):
            with using_language(lang):
                self.assertIn(expected, review(plan))
        with self.assertRaises(ValueError):
            draft(rows, updated, plan["reviewSha256"])
        again = Package(publication(self.store, self.project, "R1"), EDWALL_PROFILE, EDWALL).assemble()
        self.assertEqual(first, draft(again, self.choices, before["reviewSha256"]))
