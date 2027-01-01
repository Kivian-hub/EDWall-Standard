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

    def test_display_links_are_limited_to_translated_ui_assets(self):
        def read(path, status):
            connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                self.assertEqual(response.status, status, path)
                return response.read().decode()
            finally:
                connection.close()

        for ui in ("atlas", "eims", "studio"):
            html = read("/?ui=" + ui + "&theme=auto&lang=ru", 200)
            self.assertIn('lang="ru"', html)
            self.assertIn('/app.js?lang=ru"', html)
        self.assertNotEqual(read("/app.js?lang=en", 200), read("/app.js?lang=ru", 200))
        for path in ("/?ui=other", "/?ui=studio&ui=atlas", "/?token=test", "/app.js?ui=studio",
                     "/api?lang=en", "/style.css?lang=ru"):
            read(path, 404)

    def call(self, user, op, status=200, **data):
        return request(self.port, self.keys[user], op, status, **data)

    def test_unavailable_model_provides_recovery_steps_without_revealing_the_result(self):
        for lang, guidance in (("en", "check the change log"), ("ru", "проверьте журнал изменений")):
            headers = {"X-Soma-Language": lang}
            denied = self.call("alex", "open", 403, project=self.b, headers=headers)
            unknown = self.call("alex", "open", 403, project="0" * 32, headers=headers)
            for reply in (denied, unknown):
                self.assertEqual({"error"}, set(reply))
                self.assertIn(guidance, reply["error"])
                self.assertNotIn(self.b, reply["error"])
            self.assertEqual(denied["error"].splitlines()[0], unknown["error"].splitlines()[0])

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

    def test_role_change_cannot_approve_own_submission(self):
        def step(user, action, status=200):
            self.call(user, action, status, project=self.a, reason="Review",
                      generation=self.office.store.open(self.a).generation)

        step("alex", "review")
        self.office.grant(self.a, "ira", "none")
        self.office.grant(self.a, "alex", "reviewer")
        actions = self.call("alex", "open", project=self.a)["actions"]
        self.assertNotIn("approved", actions)
        listed, = self.call("alex", "list")["projects"]
        self.assertEqual(listed["actions"], actions)
        self.assertIn("returned", actions)
        step("alex", "approved", 403)
        self.office.grant(self.a, "alex", "editor")
        self.office.grant(self.a, "ira", "reviewer")
        step("ira", "approved")
        step("bob", "published")

    def test_submission_needs_a_reviewer_with_effective_read_access(self):
        self.office.set_role("bob", "Administrator")
        details = dict(project=self.a, reason="Check equipment", generation=self.office.store.open(self.a).generation)
        before = self.call("alex", "open", project=self.a)
        self.assertEqual(before["reviewer"], "ira")
        self.call("bob", "permission", projects=self.a, right="read", subject="ira", decision="deny")
        unavailable = self.call("alex", "open", project=self.a)
        self.call("alex", "review", 422, **details)
        self.assertIsNone(unavailable["reviewer"])
        unchanged = self.call("alex", "open", project=self.a)
        for field in ("generation", "events", "state", "model"):
            self.assertEqual(unchanged[field], before[field])
        self.call("bob", "permission", projects=self.a, right="read", subject="ira", decision="reset")
        self.call("alex", "review", **details)
        self.assertIn("approved", self.call("ira", "open", project=self.a)["actions"])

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
        step("alex", "published", 403)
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

    def test_cancellation_guidance_is_localized_and_does_not_echo_ids(self):
        for language, expired, malformed in (
                ("en", "Check its result", "Refresh the page"),
                ("ru", "проверьте результат", "Обновите страницу")):
            headers = {"X-Soma-Language": language}
            message = self.call("alex", "cancel", 422, headers=headers,
                                cancelId="cancel-export-1")["error"]
            self.assertIn(expired, message)
            self.assertNotIn("cancel-export-1", message)
            message = self.call("alex", "list", 422, headers=headers, cancelId=" ")["error"]
            self.assertIn(malformed, message)

    def test_reference_survives_reopen_without_request_content(self):
        from src.i18n import using_language
        from src.support import server as support

        marker = "Private-project-3991"
        folder = self.office.root
        text = self.call("guest", "edit", 403, project=self.a, name=marker)["error"]
        number = text.split(" · ")[-1]
        self.assertRegex(number, support.NUMBER)
        self.assertIn("Reference number", text)
        self.assertIn("Save changes", support.lookup(folder, number))
        with using_language("ru"):
            note = support.lookup(folder, number)
            self.assertIn("Сохранение изменений", note)
            self.assertIn("Отказано в доступе", note)
            for message in (*support.ACTIONS.values(), *support.REASONS.values()):
                self.assertNotEqual(support.label(message), message)
        raw = (folder / "support.sqlite").read_bytes()
        for private in (marker, self.keys["guest"], self.a, "guest", str(folder)):
            self.assertNotIn(private.encode(), raw)
        with self.assertRaises(ValueError):
            support.lookup(folder, "../" + number)

    def test_reference_limit_and_unavailable_history(self):
        from src.support import server as support

        folder = self.office.root
        with patch.object(support, "LIMIT", 2):
            first = support.record(folder, "open", 403)
            second = support.record(folder, "UnknownPrivateName", 400)
            third = support.record(folder, "open", 403)
        self.assertEqual(len({first, second, third}), 3)
        with self.assertRaises(ValueError):
            support.lookup(folder, first)
        self.assertIn("Check request", support.lookup(folder, second))
        self.assertNotIn(b"UnknownPrivateName", (folder / "support.sqlite").read_bytes())
        self.assertIn("Open project", support.lookup(folder, third))
        with patch.object(support.sqlite3, "connect", side_effect=sqlite3.OperationalError):
            with self.assertLogs(support.LOG, level="WARNING"):
                message = self.call("guest", "open", 403, project="unavailable")["error"]
        self.assertIn("Access denied", message)
        self.assertNotIn("Reference number", message)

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
