"""Unit tests for E22/E23/E24 proposal intake operations on Service."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.demo import station
from src.server import service as srv, versions
from src.server.access import Denied, exclusive


class ProposalsApiTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        self.office = self.enterContext(exclusive(self.home))
        self.project = station(self.office.store)
        self.svc = srv.Service(self.office)
        self.editor_tok = self.office.issue("editor1")
        self.reader_tok = self.office.issue("reader1")
        self.reviewer_tok = self.office.issue("rev1")
        self.office.grant(self.project.id, "editor1", "editor")
        self.office.grant(self.project.id, "reader1", "reader")
        self.office.grant(self.project.id, "rev1", "reviewer")

    def test_submit_e22_e23_e24_returns_receipts(self):
        for purpose in ("E22", "E23", "E24"):
            with self.subTest(purpose=purpose):
                receipt = self.svc.request(self.editor_tok, {
                    "op": "proposalSubmit",
                    "project": self.project.id,
                    "purpose": purpose,
                    "manifest": {"purpose": purpose, "subjectId": f"subj-{purpose}"},
                    "files": {"data/payload.json": {"actorId": "actor-1", "changes": [{"op": "add"}]}},
                })
                self.assertEqual(receipt["receiptVersion"], "0.1.0")
                self.assertEqual(receipt["status"], "received_for_review")
                self.assertEqual(receipt["purpose"], purpose)
                self.assertEqual(receipt["subjectId"], f"subj-{purpose}")
                self.assertEqual(receipt["actorId"], "actor-1")
                self.assertEqual(receipt["changeCount"], 1)

    def test_rbac_denies_reader_and_reviewer_submit_allows_list(self):
        self.svc.request(self.editor_tok, {
            "op": "proposalSubmit",
            "project": self.project.id,
            "purpose": "E22",
            "manifest": {"purpose": "E22", "subjectId": "s1"},
            "changes": [{"id": 1}],
        })
        for tok in (self.reader_tok, self.reviewer_tok):
            with self.assertRaises(Denied):
                self.svc.request(tok, {
                    "op": "proposalSubmit",
                    "project": self.project.id,
                    "purpose": "E22",
                    "manifest": {"purpose": "E22"},
                })
            listed = self.svc.request(tok, {
                "op": "proposalsList",
                "project": self.project.id,
            })
            self.assertEqual(listed["count"], 1)
            self.assertEqual(listed["proposals"][0]["purpose"], "E22")

    def test_retired_project_denies_submit(self):
        with mock.patch.object(versions, "retired", return_value=True):
            with self.assertRaises(Denied):
                self.svc.request(self.editor_tok, {
                    "op": "proposalSubmit",
                    "project": self.project.id,
                    "purpose": "E23",
                    "manifest": {"purpose": "E23"},
                })

    def test_proposals_list_all_for_editor_and_reader(self):
        self.svc.request(self.editor_tok, {
            "op": "proposalSubmit",
            "purpose": "E24",
            "subjectId": "global-1",
            "actorId": "editor1",
            "changes": [{}, {}],
        })
        listed = self.svc.request(self.reader_tok, {"op": "proposalsList"})
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["proposals"][0]["subjectId"], "global-1")
        self.assertEqual(listed["proposals"][0]["changeCount"], 2)

    def test_invalid_purpose_rejected(self):
        with self.assertRaises(ValueError):
            self.svc.request(self.editor_tok, {
                "op": "proposalSubmit",
                "project": self.project.id,
                "purpose": "E99",
                "manifest": {"purpose": "E99"},
            })

    def test_cap_enforced(self):
        with mock.patch.object(self.svc, "MAX_PROPOSALS", 2):
            self.svc.request(self.editor_tok, {
                "op": "proposalSubmit",
                "project": self.project.id,
                "purpose": "E22",
            })
            self.svc.request(self.editor_tok, {
                "op": "proposalSubmit",
                "project": self.project.id,
                "purpose": "E23",
            })
            with self.assertRaises(ValueError):
                self.svc.request(self.editor_tok, {
                    "op": "proposalSubmit",
                    "project": self.project.id,
                    "purpose": "E24",
                })

    def test_repeat_after_lost_response_and_conflict(self):
        request = dict(op="proposalSubmit", project=self.project.id, purpose="E23", subjectId="001",
                       manifest=dict(packageId="PK-001", revision="R1"), changes=[{"value": "001"}])
        first = self.svc.request(self.editor_tok, request)
        restarted = srv.Service(self.office)
        listing = dict(op="proposalsList", project=self.project.id)
        self.assertEqual(restarted.request(self.reader_tok, listing)["proposals"], [first])
        with mock.patch.object(restarted, "MAX_PROPOSALS", 1):
            self.assertEqual(restarted.request(self.editor_tok, dict(request, cancelId="next")), first)
            with self.assertRaises(srv.Conflict):
                restarted.request(self.editor_tok, dict(request, changes=[{"value": "002"}]))
        self.assertEqual(restarted.request(self.reader_tok, listing)["proposals"], [first])
        self.office.grant(self.project.id, "editor1", "none")
        with self.assertRaises(Denied):
            restarted.request(self.editor_tok, request)
        self.assertEqual(restarted.request(self.editor_tok, {"op": "proposalsList"})["count"], 0)

    def test_repeated_summary_without_package_id_retains_one_receipt(self):
        request = dict(op="proposalSubmit", project=self.project.id, purpose="E22", subjectId="001")
        receipt = self.svc.request(self.editor_tok, request)
        self.assertEqual(self.svc.request(self.editor_tok, request), receipt)
        self.assertEqual(self.svc.request(self.reader_tok, {"op": "proposalsList"})["count"], 1)

    def test_receipt_and_history_are_atomic(self):
        request = dict(op="proposalSubmit", project=self.project.id, purpose="E24", operationId="OP-007")
        with mock.patch.object(srv.catalogue, "log", side_effect=OSError("Synthetic storage error")):
            with self.assertRaises(OSError):
                self.svc.request(self.editor_tok, request)
        self.assertEqual(self.svc.request(self.reader_tok, {"op": "proposalsList"})["count"], 0)
        receipt = self.svc.request(self.editor_tok, request)
        self.assertEqual(self.svc.request(self.editor_tok, request), receipt)
        with self.assertRaises(srv.Conflict):
            self.svc.request(self.editor_tok, dict(request, changes=[{"value": "007"}]))
        history = self.svc.request(self.reader_tok, dict(op="open", project=self.project.id))["versions"]["history"]
        self.assertEqual([e["author"] for e in history if e["state"] == "proposalSubmit"], ["editor1"])

    def test_missing_project_with_multiple_choices_cannot_share_a_receipt(self):
        other = self.office.store.create("Second", "S-2")
        self.office.grant(other.id, "editor1", "editor")
        request = dict(op="proposalSubmit", purpose="E22", subjectId="M-102")
        with self.assertRaises(ValueError):
            self.svc.request(self.editor_tok, request)
        self.svc.request(self.editor_tok, dict(request, project=other.id))
        self.assertEqual(self.svc.request(self.reader_tok, {"op": "proposalsList"})["count"], 0)

    def test_review_is_independent_revision_bound_and_idempotent(self):
        key = self.project.id
        for purpose in ("E22", "E23", "E24"):
            self.svc.request(self.editor_tok, dict(op="proposalSubmit", purpose=purpose,
                             project=key, packageId=purpose, revision="01", changes=[{"value":7}]))
        generation = self.office.store.open(key).generation
        data = dict(op="proposalReview", project=key, generation=generation, packageId="E22",
                    revision="01", decision="recommend", reason="Reviewed source")
        with self.assertRaises(Denied):
            self.svc.request(self.reviewer_tok, data)
        self.svc.request(self.editor_tok, dict(op="review", project=key, generation=generation, reason="Ready"))
        generation = self.office.store.open(key).generation
        data["generation"] = generation
        before = list(self.office.db.iterdump())
        for token in (self.reader_tok, self.editor_tok):
            with self.assertRaises(Denied):
                self.svc.request(token, data)
        with self.assertRaises(Denied):
            self.svc.request(self.reviewer_tok, dict(data, revision="02"))
        self.assertEqual(before, list(self.office.db.iterdump()))
        for purpose in ("E22", "E23", "E24"):
            request = dict(data, packageId=purpose, decision="return" if purpose == "E23" else "recommend")
            result = self.svc.request(self.reviewer_tok, request)
            self.assertEqual(result["actor"], "rev1")
            self.assertEqual(result["submittedBy"], "editor1")
            self.assertEqual(result, self.svc.request(self.reviewer_tok, request))
            with self.assertRaises(srv.Conflict):
                self.svc.request(self.reviewer_tok, dict(request, reason="Replace review"))
        items = self.svc.request(self.reader_tok, dict(op="proposalsList", project=key))["proposals"]
        self.assertEqual([x["review"]["decision"] for x in items], ["recommend", "return", "recommend"])
        self.assertEqual(self.office.store.open(key).generation, generation)

    def test_conflicting_project_cannot_be_saved_to_shared_inbox(self):
        with self.assertRaises((Denied, ValueError)):
            self.svc.request(self.editor_tok, dict(op="proposalSubmit", purpose="E24",
                                                 manifest=dict(projectId="private", subjectId="001")))
        self.assertEqual(self.svc.request(self.reader_tok, {"op": "proposalsList"})["count"], 0)


if __name__ == "__main__":
    unittest.main()
