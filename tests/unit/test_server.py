"""Independent clients, direct database checks, no browser dependency."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from src.server.access import exclusive
from src.server.http import listen
from src.demo import station


def request(port, token, op, status=200, headers=None, **fields):
    conn = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request("POST", "/api", json.dumps(dict(op=op, **fields)),
                     {"Content-Type": "application/json", "Authorization": "Bearer " + token,
                      **(headers or {})})
        res = conn.getresponse()
        body = json.loads(res.read())
        if status is None:
            return res.status
        if res.status != status:
            raise AssertionError((op, res.status, body))
        return body
    finally:
        conn.close()


def edit(info, name):
    key, a = next((k, a) for k, a in info["attributes"].items() if a["code"] == "UNIT")
    return dict(project=info["id"], generation=info["generation"], reason="Условное изменение",
                attribute=key, definition=a["definition"], name=name, example=a["example"], length=a["length"])


class Server(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2] / ".local/tmp"
        root.mkdir(parents=True, exist_ok=True)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(dir=root)))
        office = self.enterContext(exclusive(folder))
        self.office = office
        self.a, self.b = [station(office.store).id for _ in range(2)]
        self.keys = {}
        for user, role in dict(alex="editor", bob="editor", ira="reviewer", guest="reader").items():
            self.keys[user] = office.issue(user)
            office.grant(self.a, user, role)
        office.grant(self.b, "guest", "editor")
        office.grant(self.b, "bob", "reviewer")
        server = self.enterContext(listen(office))
        self.port = server.server_port
        thread = threading.Thread(target=server.serve_forever, args=(0.03,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def call(self, user, op, status=200, **data):
        return request(self.port, self.keys[user], op, status, **data)

    def test_project_listing_reads_assigned_role_once_and_rechecks_next_request(self):
        from src.server import catalogue
        with patch.object(catalogue, "capacity", wraps=catalogue.capacity) as role:
            first = self.call("guest", "list")
            self.assertEqual(len(first["projects"]), 2)
            self.assertTrue(first["create"])
            self.assertEqual(role.call_count, 1)
            with self.office.db:
                self.office.db.execute("INSERT INTO capacities VALUES (?, ?)", ("guest", "Reader"))
            second = self.call("guest", "list")
            self.assertEqual(role.call_count, 2)
            self.assertFalse(second["create"])
            self.assertEqual({p["role"] for p in second["projects"]}, {"reader"})

    def test_graph_scope_generation_and_edit(self):
        info = self.call("guest", "open", project=self.a)
        fields = dict(project=self.a, generation=info["generation"], revision=info["revision"])
        first = self.call("guest", "relationships", **fields)
        self.call("ira", "relationships", 403, **fields)
        self.call("alex", "relationships", 403, **{**fields, "project": self.b})
        self.call("guest", "relationships", 409, **{**fields, "generation": 0})
        self.call("guest", "relationships", 409, **{**fields, "revision": "R0"})
        self.call("guest", "relationships", 422, root="missing", **fields)
        pair = info["catalog"]["installations"][0]
        change = dict(fields, action="connect", reason="Synthetic", tag=pair["tag_id"],
                      equipment=pair["equipment_id"])
        self.call("guest", "apply", 403, **change)
        self.call("alex", "apply", 422, **change)
        self.assertEqual(first, self.call("guest", "relationships", **fields))
        self.assertEqual(info["model"], self.call("guest", "open", project=self.a)["model"])

    def test_scopes(self):
        request(self.port, "invalid", "list", 403)
        for headers in ({"Host": "host.invalid"}, {"Origin": "http://host.invalid"}):
            self.call("alex", "list", 403, headers=headers)
        self.assertEqual(self.call("ira", "list")["projects"], [])
        self.assertEqual([r["id"] for r in self.call("alex", "list")["projects"]], [self.a])
        for op in ("open", "version", "preview", "edit", "review", "returned", "approved",
                   "published", "export", "inventory"):
            self.call("alex", op, 403, project=self.b)
            self.call("ira", op, 403, project=self.a)
            if op not in ("open", "version", "export", "inventory"):
                self.call("guest", op, 403, project=self.a, role="editor")
        before = self.call("guest", "open", project=self.a)
        params = edit(before, "Новый код")
        self.call("guest", "edit", 403, **params)
        self.call("alex", "preview", **params)
        self.assertEqual(before, self.call("guest", "open", project=self.a))
        self.call("alex", "edit", author="ira", **params)
        self.call("alex", "edit", 409, **params)
        self.call("bob", "preview", 409, **params)
        self.assertEqual(self.call("guest", "open", project=self.a)["events"][0]["author"], "alex")
        self.call("guest", "review", **dict(project=self.b, generation=before["generation"], reason="Тест"))
        self.call("ira", "open", 403, project=self.b)
        self.call("bob", "open", project=self.b)

    def test_race_and_failure(self):
        before = self.call("alex", "open", project=self.a)
        with patch("src.server.service.record", side_effect=sqlite3.OperationalError()):
            self.call("alex", "edit", 500, **edit(before, "Откат"))
        self.assertEqual(before, self.call("alex", "open", project=self.a))
        barrier = threading.Barrier(2)

        def save(user):
            barrier.wait(timeout=4)
            return self.call(user, "edit", None, **edit(before, user))

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(save, ("alex", "bob")))
        self.assertEqual(sorted(results), [200, 409])
        winner = ("alex", "bob")[results.index(200)]
        data = self.call("guest", "open", project=self.a)
        event, = data["events"]
        self.assertEqual(winner, event["author"])
        self.assertEqual(winner, data["attributes"][event["changes"]["attribute"]]["ru"])
        self.assertEqual(event["generation"], before["generation"] + 1)

    def test_lock_and_key_rotation(self):
        with self.assertRaises(sqlite3.OperationalError), exclusive(self.office.root):
            self.fail("second process")
        token = self.office.issue("alex", rotate=True)
        self.call("alex", "list", 403)
        request(self.port, token, "list")
        self.office.grant(self.a, "alex", "none")
        request(self.port, token, "open", 403, project=self.a)

    def test_review_authority_and_freeze(self):
        def step(user, op, status=200):
            self.call(user, op, status, project=self.a, reason="Основание",
                      generation=self.office.store.open(self.a).generation)

        step("alex", "review")
        info = self.call("ira", "open", project=self.a)
        for op in ("approved", "returned", "published"):
            step("alex", op, 403)
        for op in ("preview", "edit", "export", "inventory", "published"):
            step("ira", op, 403)
        self.call("alex", "edit", 403, **edit(info, "Исправление"))
        step("ira", "approved")
        step("bob", "edit", 403)
        step("ira", "published", 403)
        step("bob", "published")
        self.call("ira", "open", 403, project=self.a)
        self.call("alex", "edit", **edit(self.call("alex", "open", project=self.a), "Изменение"))
        self.assertEqual(self.call("alex", "open", project=self.a)["events"][-1]["revision"], "R2")

    def test_cancel_export(self):
        from src.server.download import checkpoint as original_checkpoint
        reached = threading.Event()
        proceed = threading.Event()

        def wait_at_checkpoint():
            reached.set()
            self.assertTrue(proceed.wait(5))
            original_checkpoint()

        with patch("src.server.download.checkpoint", wait_at_checkpoint):
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(self.call, "alex", "export", 409, project=self.a,
                                     revision="R1", destination="Synapse", schemaVersion="1.0.0",
                                     format="CSV", cancelId="cancel-export-1")
                self.assertTrue(reached.wait(5))
                self.assertEqual(self.call("alex", "cancel", cancelId="cancel-export-1"), {"cancelled": True})
                proceed.set()
                self.assertIn("Operation cancelled.", future.result(timeout=10)["error"])
        self.call("alex", "cancel", 422, cancelId="cancel-export-1")

    def test_totals_attachments_jobs(self):
        from hashlib import sha256
        from time import sleep
        total = self.call("guest", "totals", project=self.a)
        self.assertGreater(total["counts"]["classes"], 0)
        self.assertEqual(total["total"], sum(total["counts"].values()))
        self.assertEqual(self.call("guest", "attachments", project=self.a), {"items": []})
        self.call("guest", "attach", 403, project=self.a, name="notes.txt", content="hello")
        made = self.call("alex", "attach", project=self.a, name="notes.txt", content="hello")
        self.assertEqual(made["size"], 5)
        self.assertEqual(made["sha256"], sha256(b"hello").hexdigest())
        self.assertEqual(self.call("guest", "attachment", project=self.a, id=made["id"])["content"], "hello")
        self.assertEqual([x["name"] for x in self.call("guest", "attachments", project=self.a)["items"]], ["notes.txt"])
        self.call("alex", "attach", 422, project=self.a, name="", content="x")
        self.call("guest", "detach", 403, project=self.a, id=made["id"])
        self.assertEqual(self.call("alex", "detach", project=self.a, id=made["id"]), {"deleted": True})
        self.assertEqual(self.call("guest", "attachments", project=self.a), {"items": []})
        self.call("guest", "jobStart", 403, project=self.a, kind="totals")
        self.call("alex", "jobStart", 422, project=self.a, kind="review")
        job = self.call("alex", "jobStart", project=self.a, kind="totals")
        self.assertEqual(job["state"], "queued")
        items = []
        for _ in range(100):
            items = self.call("guest", "jobs", project=self.a)["items"]
            if items and items[0]["state"] in ("done", "error"):
                break
            sleep(0.05)
        done = items[0]
        self.assertEqual(done["state"], "done", done)
        self.assertEqual(done["result"]["total"], total["total"])
        self.call("guest", "attachment", 422, project=self.a, id="missing")
        html = (Path(__file__).resolve().parents[2] / "src/server/index.html").read_text(encoding="utf-8")
        for ident in ("totals", "attachments", "jobs", "totalsDialog", "attachmentsDialog", "jobsDialog"):
            self.assertIn('id="' + ident + '"', html)
