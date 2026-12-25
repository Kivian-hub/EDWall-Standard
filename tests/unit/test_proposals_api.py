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


if __name__ == "__main__":
    unittest.main()
