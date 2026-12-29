"""A local source reference can read a single published cell without opening an editor."""
from base64 import b64encode
from copy import deepcopy
from dataclasses import replace
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.adapters.revisions import publication
from src.demo import publish
from src.portable.engine import dispatch
from src.portable.source import ASSET, RULE
from tests.unit.test_inspection import plant


class PublishedSourceTest(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        store, project, params = plant(Path(folder))
        asset = params["assets"][1]
        snapshot = publication(store, project, "R1")
        prop = next(k for k, a in snapshot.model.attributes.items() if a.code == "POWER")
        with store.edit_standard(store.open(project)) as model:
            model.save_attribute(replace(model.attributes[prop], high="89"), prop)
        publish(store, store.open(project))
        self.db = store.path(project)
        self.original = self.db.read_bytes()
        self.standard = dict(revision="R1", publicationSha256=snapshot.checksum, stageId=params["stage"],
                             classId=asset["classId"], propertyId=prop,
                             requirementId="/".join([asset["classId"], prop, params["stage"]]))
        self.anchor = dict(project=project, site=asset["site"], position=asset["position"],
                           instance=asset["instance"], revision=asset["revision"], tag=asset["position"],
                           document="Motor-002", cell="sources.csv#B3", standard=self.standard)
        self.link = dict(schema="edwall.source.v1", module="Standard", position=2,
                         tag="stock-002", packet="0" * 64, anchor=self.anchor)
        self.row = dict(work_id=self.link["tag"], cost="88.0", currency="kW")
        self.row.update({key:self.anchor[field] for field,key in ASSET.items()})
        self.row.update({key:self.standard[field] for field,key in RULE.items()})
        self.compile_csv()

    def compile_csv(self, delimiter=",", duplicate=False):
        buf = StringIO(newline="")
        writer = csv.DictWriter(buf, fieldnames=self.row, delimiter=delimiter)
        writer.writeheader()
        writer.writerow(dict(self.row,work_id="stock-001",instance_id="SN-001",revision="A0"))
        writer.writerow(self.row)
        writer.writerow(dict(self.row,work_id="stock-003",instance_id="SN-003",site_id="South"))
        if duplicate:
            writer.writerow(self.row)
        self.csv = buf.getvalue().encode("utf-8-sig")
        self.anchor["source"] = sha256(self.csv).hexdigest()

    def read(self, **extra):
        request = dict(command="readSource", link=self.link, name=self.db.name,
                       database=b64encode(self.original).decode(), filename="sources.csv",
                       csv=b64encode(self.csv).decode())
        request.update(extra)
        result = json.loads(dispatch(json.dumps(request)))
        self.assertEqual(self.db.read_bytes(), self.original)
        self.assertNotIn("files",result)
        return result

    def test_frozen_requirement_after_changed_publication(self):
        for delimiter in [",", ";", "\t"]:
            self.compile_csv(delimiter)
            answer = self.read()
            self.assertEqual(answer["status"],200)
            rule = answer["body"]
            self.assertEqual((rule["subject"], rule["attribute"], rule["value"]), ("Motor","POWER","88.0"))
            self.assertEqual((rule["revision"],rule["low"],rule["high"],rule["unit"]), ("R1","1","90","kW"))
            self.assertEqual((rule["source"], rule["state"]), ("Supplier","required"))

    def test_reject_mixed_asset_revision_and_column(self):
        for field, reason in (("site","project"),("project","project"),("position","missing"),
                              ("instance","missing"),("revision","revision"),("document","document"),
                              ("tag","missing"),("cell","document"),("source","document")):
            changed = deepcopy(self.link)
            changed["anchor"][field] += "0"
            self.assertEqual(self.read(link=changed)["body"], {"reason":reason})
        self.assertEqual(self.read(filename="renamed.csv")["body"], {"reason":"document"})
        self.compile_csv(duplicate=True)
        self.assertEqual(self.read()["body"], {"reason":"document"})

    def test_reject_missing_or_different_snapshot(self):
        self.standard["revision"] = self.row["standard_revision"] = "R2"
        self.compile_csv()
        self.assertEqual(self.read()["body"], {"reason":"revision"})
        self.standard["revision"] = self.row["standard_revision"] = "R3"
        self.compile_csv()
        self.assertNotEqual(self.read()["status"],200)

    def test_reject_substituted_cell(self):
        self.standard["requirementId"] = self.row["requirement_id"] = "nonexistent"
        self.compile_csv()
        self.assertEqual(self.read()["body"], {"reason":"missing"})
