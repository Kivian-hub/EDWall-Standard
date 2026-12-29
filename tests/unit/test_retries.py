"""A retry preserves the first effect. Identical independent actions stay independent."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.demo import station
from src.server.access import Denied, exclusive
from src.server.service import Service, Conflict


class Retries(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.office = self.enterContext(exclusive(self.home))
        self.key = station(self.office.store).id
        self.db = self.office.db
        self.tokens = {}
        for who, role in (("alex", "Creator"), ("sam", "Creator"), ("boss", "Administrator")):
            self.tokens[who] = self.office.issue(who)
            self.office.set_role(who, role)
            self.office.grant(self.key, who, "editor")
        self.service = Service(self.office)

    def call(self, op, who="alex", **fields):
        return self.service.request(self.tokens[who], dict(op=op, project=self.key, **fields))

    def test_new_and_repeated_projects(self):
        for op in ("create", "demo"):
            request = dict(name="Station", code="", operationId="first-" + op)
            result = self.call(op, **request)
            self.service = Service(self.office)
            self.assertEqual(result, self.call(op, cancelId="new-connection", **request))
            with self.assertRaises(Conflict):
                self.call(op, **dict(request, name="Changed"))
            self.assertNotEqual(result, self.call(op, who="sam", **request))
            self.assertNotEqual(result, self.call(op, **dict(request, operationId="another-" + op)))
            self.office.grant(result["id"], "alex", "none")
            with self.assertRaises(Denied):
                self.call(op, **request)
            self.office.grant(result["id"], "alex", "editor")
            self.office.set_role("alex", "Reader")
            with self.assertRaises(Denied):
                self.call(op, **request)
            self.office.set_role("alex", "Creator")
        self.assertNotEqual(self.call("create", name="Station", code=""),
                            self.call("create", name="Station", code=""))

    def test_one_commit_on_simultaneous_submits(self):
        def send(_):
            return self.call("create", name="Model", code="A", operationId="A-001")
        with ThreadPoolExecutor(2) as pool:
            first, second = list(pool.map(send, range(2)))
        self.assertEqual(first, second)
        self.assertEqual(len(self.office.store.catalog()[0]), 2)
        with self.assertRaises(Conflict):
            self.call("demo", operationId="A-001")

    def test_rejection_and_rollback(self):
        for key in ("", " ", "x"*97, "a b", None):
            with self.assertRaises(ValueError):
                self.call("create", name="Model", code="A", operationId=key)
        request = dict(name="Unit", code="", operationId="007")
        with patch("src.server.retries.record", side_effect=OSError):
            with self.assertRaises(OSError):
                self.call("create", **request)
        self.assertEqual(len(self.office.store.catalog()[0]), 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0], 3)
        self.assertEqual(self.call("create", **request), self.call("create", **request))

    def test_attachment_and_job(self):
        for op, fields, table in [("attach", dict(name="Note", content="A"), "attachments"),
                                  ("jobStart", dict(kind="totals"), "jobs")]:
            fields["operationId"] = "start-" + op
            result = self.call(op, **fields)
            # The fixture changes grants directly on the worker's connection.
            # Keep the worker from observing a grant halfway through replacement.
            with self.service.lock:
                self.assertEqual(result, self.call(op, **fields))
                self.assertEqual(self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 1)
                self.office.grant(self.key, "alex", "reader")
                with self.assertRaises(Denied):
                    self.call(op, **fields)
                self.office.grant(self.key, "alex", "editor")
            if op == "attach":
                self.call("detach", id=result["id"])
                with self.assertRaises(Conflict):
                    self.call(op, **fields)
            else:
                import time
                for _ in range(100):
                    if self.call("jobs")["items"][0]["state"] == "done":
                        break
                    time.sleep(.01)
                self.assertEqual(self.call("jobs")["items"][0]["state"], "done")

    def test_retries_do_not_rewrite_audit_or_timestamp(self):
        def twice(op, who="alex", **fields):
            fields["operationId"] = "one-" + op
            first = self.call(op, who, **fields)
            after = self.db.total_changes
            self.assertEqual(first, self.call(op, who, **fields))
            self.assertEqual(self.db.total_changes, after)
        twice("open")
        generation = self.call("open")["generation"]
        self.call("take", generation=generation)
        twice("saveWork", generation=generation)
        self.call("discard", generation=generation)
        self.call("take", generation=generation)
        with self.assertRaises(Conflict):
            self.call("saveWork", generation=generation, operationId="one-saveWork")
        twice("permission", "boss", projects=self.key, subject="sam", right="read", decision="deny")
        twice("placePermission", "boss", folder="public", shortcut="", subject="sam",
              placeRight="browse", decision="deny")
        self.call("team", "boss", title="Team")
        team = next(iter(self.call("access", "boss")["teams"]))
        twice("join", "boss", team=team, name="sam")
        twice("leave", "boss", team=team, name="sam")
        folder = self.call("folder", folder="", title="Models")["id"]
        twice("renameFolder", folder=folder, title="Revised")
        twice("link", folder=folder)
