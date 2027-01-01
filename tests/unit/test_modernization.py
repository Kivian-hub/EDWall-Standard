"""Regression checks for scoped publication, time-bound E02 and independent copies."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from src.exchange.issued import assess, collisions, digest, encode, evaluate, validate
from src.portable.engine import Workspace
from src.server import authority
from src.server.access import Denied, exclusive
from src.server.service import Service


def range_policy():
    first = dict(id="RG01", prefix="AA", code="HV", start=7000, end=7020,
                 recipient="V01", status="issued", effective="2026-09-01", decision="first", revision="1.1")
    rule = dict(classId="valve", code="HV", propertyId="size", unit="mm", dn=["50", "80"],
                revision="1.1", effective="2026-09-01", ranges=["RG01"], sourceMask="AA-HV-[0-9]{4}")
    return dict(schema="edwall.standard.range/1", purpose="E02", recipient="Audit",
                       projectId="Alpha", sources={"table": "a"*64}, digits=4, pbs={"AA": []},
                       versions=[rule, dict(rule, revision="1.1a", effective="2026-10-20",
                                            ranges=["RG01", "RG04"])],
                       ranges=[first, dict(first, id="RG03", start=7011, end=7030, status="requested"),
                               dict(first, id="RG04", revision="1.1a", effective="2026-10-20",
                                    recipient="V02", start=7200, end=7220)])


class IssuedRulesTests(unittest.TestCase):
    def setUp(self):
        self.policy = range_policy()
        self.row = dict(tag="AA-HV-7204", pbs="AA", classId="valve", code="HV", dn=80, unit="mm",
                        propertyId="size", revision="1.1a", date="2026-10-20", recipient="V02",
                        projectId="Alpha", document="8101", documentRevision="02")

    def test_historical_read_and_boundary(self):
        old = dict(self.row, revision="1.1", date="2026-10-19", documentRevision="01")
        snapshot = deepcopy(self.policy)
        self.assertEqual(collisions(self.policy)[0]["count"], 10)
        self.assertEqual(assess(self.policy, old), ["RANGE"])
        self.assertEqual(assess(self.policy, self.row), [])
        self.assertEqual(assess(self.policy, dict(self.row, date="2026-10-21")), [])
        self.assertEqual(evaluate(self.policy, [old, self.row])[0]["errors"], ["RANGE"])
        self.assertEqual(self.policy, snapshot)
        self.assertTrue(all(r["errors"] == ["DUPLICATE"] for r in evaluate(self.policy, [self.row]*2)))
        self.policy["versions"][0]["ranges"].append("RG03")
        with self.assertRaises(ValueError):
            validate(self.policy)

    def test_matching_text_alone_never_sufficient(self):
        for key, value, reason in (("dn", 175, "DN"), ("dn", None, "DN"), ("recipient", "V01", "RECIPIENT"),
                                   ("pbs", "BB", "PBS"), ("classId", "other", "classId"),
                                   ("unit", "cm", "unit"), ("propertyId", "other", "propertyId"),
                                   ("tag", "AA-HV-7204 ", "MASK"), ("projectId", "Beta", "PROJECT")):
            with self.subTest(field=key, value=value):
                self.assertIn(reason, assess(self.policy, dict(self.row, **{key: value})))


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.office = self.enterContext(exclusive(self.root))
        self.service = Service(self.office)
        roles = dict(issuer=["R07", "R06"], owner=["R05"], approver=["R05"], verifier=["R06"],
                     publisher=["R07"], operator=["R17"], supplier=["R10"])
        self.tokens = {user: self.office.issue(user) for user in roles}
        self.scope = dict(project="Alpha", organization="V01", contract="CT-01", discipline="IM",
                          module="M01", package="RDL", revision="1.1a", object_type="standard", object_id="1")
        self.policy = range_policy()
        self.source = encode(self.policy)
        record = dict(id="object", scope=self.scope, source=digest(self.source),
                      fields=dict(title="First", internal="hidden", attachment="proof", E02=self.policy))
        grants = []
        for name, state, actions, role in [
                ("issuer", "draft", ["prepare"], "R07"),
                ("issuer", "review", ["review"], "R06"),
                ("verifier", "review", ["review", "return"], "R06"),
                ("approver", "reviewed", ["approve"], "R05"),
                ("publisher", "approved", ["publish_approved"], "R07"),
                ("issuer", "published", ["issue_range"], "R07"),
                ("supplier", "published", ["search", "card", "export", "save", "count"], "R10")]:
            grants.append(dict(id=name+state, account=name, role=role, record="object", actions=actions,
                               fields=["E02"] if "issue_range" in actions else ["title"],
                               scope=dict(self.scope, status=state)))
        authority.configure(self.office.db, dict(principals=roles, projects={k:["Alpha"] for k in roles},
                                                 records=[record], assignments=grants))
        self.assertRaises(Denied, self.post, "operator", op="activate", assignment="issuerdraft")
        for grant in grants:
            for user, op in (("owner", "authorize"), ("operator", "activate")):
                self.post(user, op=op, assignment=grant["id"])
        self.epoch = {name:self.post(name, op="list")["register"]["epoch"] for name in roles}

    def post(self, name, op="standard", **data):
        data.setdefault("generation", getattr(self, "epoch", {}).get(name, 1))
        return self.service.request(self.tokens[name], dict(op=op, **data))

    def step(self, name, action, version):
        self.post(name, action=action, record="object", version=str(version), reason="Examined source")

    def test_four_people_and_revocation(self):
        self.step("issuer", "prepare", 1)
        before = list(self.office.db.iterdump())
        self.assertRaises(Denied, self.step, "issuer", "review", 2)
        self.assertRaises(Denied, self.step, "publisher", "publish_approved", 2)
        self.assertEqual(before, list(self.office.db.iterdump()))
        self.step("verifier", "review", 2)
        self.step("approver", "approve", 3)
        request = dict(action="issue_range", record="object")
        self.assertRaises(Denied, self.post, "issuer", **request)
        self.step("publisher", "publish_approved", 4)
        self.assertEqual(len(authority.history(self.office.db, "object")), 4)
        self.assertRaises(Denied, self.post, "issuer", project="Beta", **request)
        self.assertRaises(Denied, self.post, "supplier", **request)
        result = self.post("issuer", project="Alpha", **request)
        self.assertEqual(result["document"].encode(), self.source)
        self.assertEqual(result["sha256"], digest(self.source))
        self.assertEqual(self.post("supplier", action="search", query="hidden")["count"], 0)
        self.assertEqual(self.post("supplier", action="card")["rows"][0]["fields"], {"title":"First"})
        for key in self.scope:
            self.assertRaises(Denied, self.post, "supplier", action="export", record="object", **{key:"other"})
        self.assertRaises(Denied, self.post, "supplier", action="attachment", record="object")
        self.assertRaises(Denied, self.post, "supplier", op="catalogue")
        self.post("supplier", action="save", title="mine")
        self.post("operator", op="withdraw", assignment="supplierpublished")
        self.assertRaises(Denied, self.post, "supplier", action="search")
        self.epoch["supplier"] = self.post("supplier", op="list")["register"]["epoch"]
        self.assertEqual(self.post("supplier", action="count")["count"], 0)
        self.assertRaises(Denied, self.post, "supplier", action="reopen", title="mine")

    def test_return_cannot_be_approved(self):
        self.step("issuer", "prepare", 1)
        self.step("verifier", "return", 2)
        self.assertRaises(Denied, self.step, "approver", "approve", 3)


class CopyTests(unittest.TestCase):
    def test_sample_is_an_independent_reopenable_draft(self):
        workspace = Workspace({})
        try:
            source = workspace.request(dict(op="demo"))["id"]
            body = workspace.request(dict(op="export", project=source, revision="R2", destination="Synapse",
                                          schemaVersion="1.0.0", format="XLSX"))
            files = json.dumps([dict(name="example.xlsx", data=base64.b64encode(body).decode())])
            view = workspace.request(dict(op="viewFile", files=files))
            self.assertEqual(len(view["tables"]), 22)
            key = workspace.request(dict(op="copyFile", files=files, name="Another",
                                         code="", fingerprint=view["fingerprint"]))["id"]
            self.assertNotEqual(source, key)
            saved = {entry["name"]:base64.b64decode(entry["bytes"]) for entry in workspace.changes()}
        finally:
            workspace.close()
        reopened = Workspace(saved)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.office.store.read_standard(key).basis["checksum"], view["fingerprint"])
        draft = reopened.request(dict(op="open", project=key))
        self.assertTrue(draft["take"])
        reopened.request(dict(op="take", project=key, generation=draft["generation"]))
        self.assertIn("edit", reopened.request(dict(op="open", project=key))["actions"])
