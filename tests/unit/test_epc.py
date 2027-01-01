"""EPC 1.2 training boundaries. No project files or network services required."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.exchange import epc
from src.exchange.recheck import _compare, digest, grounds, parse, SLOTS
from src.server import authority
from src.server.access import Denied, exclusive
from src.server.service import Service


class EvidenceTests(unittest.TestCase):
    def test_exact_effective_date_and_ambiguity(self):
        terms = [dict(code="OP", revision="00", effective="2026-01-10"),
                 dict(code="OP", revision="01", effective="2026-10-01"),
                 dict(code="EX", revision="00", effective="2026-01-10")]
        for day, revision in [("2026-09-30", "00"), ("2026-10-01", "01"), ("2026-10-02", "01")]:
            self.assertEqual(epc.applicable(terms, "OP", day)["revision"], revision)
        self.assertRaises(ValueError, epc.applicable, terms, "OP", "2026-01-09")
        self.assertRaises(ValueError, epc.applicable, terms + [terms[1]], "OP", "2026-10-01")

    def test_duplicate_keys_and_caller_selected_inventory(self):
        self.assertRaises(ValueError, parse, b'{"revision":"00","revision":"01"}')
        self.assertRaises(ValueError, epc.load, Path.cwd(), "LAB", {"../other": "0"*64})
        self.assertRaises(ValueError, epc.paths, "../other")
        self.assertRaises(ValueError, epc.table, b"id;id\none;two\n")

    def test_unit_code_and_exclusion_are_checked_independently(self):
        previous = {("C", s): dict(unit=None, source=s + " / field", state="required") for s in SLOTS}
        classes = {("C", "P"): {s: dict(unit="mm" if s == "A1" else None,
                                         propertyId=s, required=True) for s in SLOTS}}
        assets = {"position": dict(classId="C", sourceCode="P")}
        old = dict(assets, rejected=dict(classId="C", sourceCode="bad")), previous, classes
        current = deepcopy(previous)
        current["C", "A1"]["unit"] = "mm"
        new = assets, current, classes
        delta = dict(removed=["rejected"], added=[], units=1, slotUnits=1, rules=8)
        self.assertEqual(_compare(old, new, delta, {"rejected"})["changedUnits"], 1)
        self.assertRaises(ValueError, _compare, old, new, delta, set())
        self.assertRaises(ValueError, _compare, old, (assets, previous, classes), delta, {"rejected"})
        assets["position"]["sourceCode"] = "p"
        self.assertRaises(ValueError, _compare, old, new, delta, {"rejected"})

    def test_ground_is_partial_and_actor_bound(self):
        proof = dict(projectCode="LAB", objectId="T1", ds="DS", edition="03", passportSha256="a"*64,
                     tagsSha256="b"*64, checks=dict(removed=["bad"]), request=dict(packageId="HO-1"),
                     tag="P-100", sourceCode="P", classId="C", objectRevision="01", correctionId="TD",
                     pins=dict(parentSha256="c"*64, currentSha256="d"*64, requestSha256="e"*64))
        at = "2026-12-30T18:00:00+00:00"
        self.assertRaises(ValueError, grounds, proof, "OTHER-R07", at)
        self.assertRaises(ValueError, grounds, proof, "LAB-R07", at[:-6])
        data = grounds(proof, "LAB-R07", at)
        self.assertEqual([r["purpose"] for r in data["routes"]], ["E24"])
        self.assertEqual(data["routes"][0]["parentSha256"], "c"*64)
        for field in ("relations", "criticalIssues"):
            self.assertEqual(data[field], dict(complete=False, items=[]))


class NamedCaseTests(unittest.TestCase):
    def setUp(self):
        self.office = self.enterContext(exclusive(Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.db = self.office.db
        self.service = Service(self.office)
        roles = dict(writer=["R07"], owner=["R05"], operator=["R17"], approver=["R05"],
                     contracts=["R16"], issuer=["R07"], supplier=["R10"])
        self.tokens = {name: self.office.issue(name) for name in roles}
        self.scope = dict(project="LAB", module="M01", contract="CT", package="PK", discipline="ME",
                          object_type="standard", organization="EPC", revision="01", object_id="S001")
        technical = dict(module="M01", discipline="ME", contract="CT", package="PK", revision="01",
                         line="S001", change="DEV-04", model="P", slot="A1", proposals=[], unit="mm",
                         approval="04.07", replyDue="2026-01-29")
        self.body = epc.encode(technical)
        self.enterContext(patch.object(epc, "load", return_value={}))
        self.enterContext(patch.object(epc, "compile_case", return_value=(
            dict(tag="P-100"), dict(technicalSha256=digest(self.body)), technical)))
        record = dict(id="line", scope=self.scope,
                      trainingCase=dict(root="example", pins={}, kind="DEV-04", projectId="id"))
        grants = []
        for user, status, actions in (
                ("writer", "draft", ["prepare"]), ("contracts", "review", ["compare_contract", "review"]),
                ("approver", "reviewed", ["approve"]), ("issuer", "approved", ["publish_approved"]),
                ("issuer", "published", ["issue_technical", "card"])):
            grants.append(dict(id=user+status, account=user, role=roles[user][0], record="line",
                               fields=["title", "source"], actions=["search", *actions],
                               scope=dict(self.scope, status=status)))
        authority.configure(self.db, dict(principals=roles, projects={k:["LAB"] for k in roles},
                                          records=[record], assignments=grants))
        for grant in grants:
            self.post("owner", "authorize", assignment=grant["id"])
            self.post("operator", "activate", assignment=grant["id"])
        self.epochs = {name:self.post(name, "list")["register"]["epoch"] for name in roles}
        self.source = self.post("writer", action="search")["rows"][0]["fields"]["source"]
        self.step("writer", "prepare", 1)
        self.args = dict(action="issue_technical", source=self.source, version="5", record="line")

    def post(self, user, op="standard", **data):
        data.setdefault("generation", getattr(self, "epochs", {}).get(user, 1))
        return self.service.request(self.tokens[user], dict(op=op, **data))

    def step(self, user, action, version):
        self.post(user, action=action, record="line", version=str(version), reason="Source verified")

    def complete(self):
        self.post("contracts", action="compare_contract", record="line", source=self.source, version="2")
        self.step("contracts", "review", 2)
        self.step("approver", "approve", 3)
        self.step("issuer", "publish_approved", 4)

    def test_check_precedes_review_and_issue(self):
        self.assertRaises(Denied, self.step, "contracts", "review", 2)
        self.assertRaises(Denied, self.post, "issuer", **self.args)
        self.complete()
        self.assertEqual(self.post("issuer", **self.args)["document"].encode(), self.body)
        self.assertNotIn("technical", str(self.post("issuer", action="card", record="line")))

    def test_wrong_scope_forgery_and_tampering_leave_no_decision(self):
        self.complete()
        before = list(self.db.iterdump())
        for delta in (dict(project="OTHER"), dict(source="0"*64), dict(version="4"),
                      dict(record="other"), dict(actor="writer"), dict(document="forged")):
            self.assertRaises(Denied, self.post, "issuer", **dict(self.args, **delta))
        for actor in ("supplier", "writer", "contracts", "operator"):
            self.assertRaises(Denied, self.post, actor, **self.args)
        self.assertEqual(before, list(self.db.iterdump()))
        with self.db:
            self.db.execute("UPDATE training_cases SET content='{}'")
        self.assertRaises(Denied, self.post, "issuer", **self.args)

    def test_repeat_stable_until_withdrawal(self):
        self.complete()
        first = self.post("issuer", **self.args)
        self.service = Service(self.office)
        before = list(self.db.iterdump())
        self.assertEqual(self.post("issuer", **self.args), dict(first, duplicate=True))
        self.assertEqual(before, list(self.db.iterdump()))
        self.post("operator", "withdraw", assignment="issuerpublished")
        self.assertRaises(Denied, self.post, "issuer", **self.args)
        self.epochs["issuer"] = self.post("issuer", "list")["register"]["epoch"]
        self.assertRaises(Denied, self.post, "issuer", **self.args)

    def test_supplier_cannot_be_granted_a_case(self):
        spec = dict(id="bad", account="supplier", record="line", role="R10", actions=["card"],
                    fields=["title"], scope=dict(self.scope, status="published"))
        self.assertRaises(Denied, authority.configure, self.db, dict(assignments=[spec]))
