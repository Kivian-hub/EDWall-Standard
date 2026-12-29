"""Exercise the Python protocol used by the offline browser worker."""

from base64 import b64decode, b64encode
from functools import partial
from io import BytesIO
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from src.adapters.projects import ProjectStore
from src.demo import publish, station
from src.exchange.viewer import read_upload
from src.portable.engine import dispatch, SIDECAR
from src.server import catalogue, versions
from src.server.access import exclusive


class PortableTest(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[2] / ".local" / "tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        self.scratch = Path(self.enterContext(TemporaryDirectory(dir=scratch)))
        self.enterContext(patch("src.portable.engine.TemporaryDirectory",
                                partial(TemporaryDirectory, dir=self.scratch)))
        self.addCleanup(self.send, "close")
        self.files = {}

    def send(self, command, status=200, **fields):
        reply = json.loads(dispatch(json.dumps(dict(command=command, **fields))))
        self.assertEqual(reply["status"], status, reply)
        changes = reply.get("files", [])
        names = [file["name"] for file in changes]
        self.assertEqual(len(names), len(set(names)))
        if SIDECAR in names:
            self.assertEqual(names[-1], SIDECAR)
        self.files.update((file["name"], file) for file in changes)
        return reply

    def api(self, op, **fields):
        return self.send("api", data=dict(op=op, **fields))["body"]

    def reopen(self):
        self.send("close")
        reply = self.send("open", files=list(self.files.values()))
        self.assertNotIn("files", reply)
        return reply["body"]["project"]

    def test_basic_format_label_preserves_the_wire_profile(self):
        self.reopen()
        key = self.api("demo")["id"]
        for language, title in (("en", "Basic format"), ("ru", "Базовый формат")):
            for schema in ("1.0.0", "2.0.0"):
                request = dict(op="inventory", project=key, revision="R2",
                               destination="Synapse", schemaVersion=schema)
                result = self.send("api", data=request, language=language)["body"]
                self.assertEqual(result["transfer"]["profile"], "Synapse")
                self.assertEqual(result["notes"][0], f"R2 · {title} · {schema}")
                self.assertNotIn("Synapse", result["description"])
                self.assertNotIn("Synapse", str(result["notes"]))

    def test_project_tools_survive_reopen_without_editing_a_publication(self):
        self.reopen()
        key = self.api("demo")["id"]
        other = self.send("new", name="Separate project")["body"]["id"]
        published = self.files[f"{key}.soma.sqlite"]["bytes"]
        totals = self.api("totals", project=key)
        self.assertEqual(totals["counts"]["classes"], 21)
        self.assertEqual(totals["total"], sum(totals["counts"].values()))
        note = "Насос 001\nFLOW · 120 м³/ч"
        entry = self.api("attach", project=key, name="Decision.txt", content=note)
        self.assertEqual(entry["size"], len(note.encode()))
        request = dict(project=key, kind="totals", operationId="sample-001")
        with patch("threading.Thread.start", side_effect=AssertionError("No threads in a browser worker")):
            job = self.api("jobStart", **request)
        self.assertEqual(job["state"], "done")
        self.assertEqual(job["result"], totals)
        self.reopen()
        self.assertEqual(self.api("jobStart", **request), job)
        self.assertEqual(self.api("jobs", project=key)["items"], [job])
        self.assertEqual(self.api("attachments", project=key)["items"], [entry])
        self.assertEqual(self.api("attachment", project=key, id=entry["id"])["content"], note)
        self.assertEqual(self.api("jobs", project=other)["items"], [])
        self.assertEqual(self.api("attachments", project=other)["items"], [])
        for op in ("attachment", "detach"):
            self.send("api", 422, data=dict(op=op, project=other, id=entry["id"]))
        self.api("detach", project=key, id=entry["id"])
        self.reopen()
        self.assertEqual(self.api("attachments", project=key)["items"], [])
        self.assertEqual(self.files[f"{key}.soma.sqlite"]["bytes"], published)

    def test_project_tools_reject_invalid_input_and_keep_permissions(self):
        key = self.send("new", name="Local project")["body"]["id"]
        self.send("api", 422, data=dict(op="jobStart", project=key, kind="other"))
        self.send("api", 422, data=dict(op="attach", project=key, name=" ", content="x"))
        self.send("api", 422, data=dict(op="attach", project=key, name="large", content="я"*20001))
        self.send("api", 403, data=dict(op="totals", project="1"*32))
        self.assertFalse(self.api("jobs", project=key)["items"])
        self.assertFalse(self.api("attachments", project=key)["items"])
        self.api("attach", project=key, name="exact", content="я"*20000)
        with patch.object(versions, "retired", return_value=True):
            self.send("api", 403, data=dict(op="attach", project=key, name="late", content="x"))
            self.send("api", 403, data=dict(op="jobStart", project=key, kind="totals"))
        self.assertEqual(len(self.api("attachments", project=key)["items"]), 1)

    def test_durable_checkout_publication_and_synapse_exports(self):
        self.assertIsNone(self.reopen())
        key = self.send("new", name="Synthetic local project", code="001")["body"]["id"]
        project_file = f"{key}.soma.sqlite"
        committed = self.files[project_file]["bytes"]

        def view():
            return self.api("open", project=key)

        self.api("take", project=key, generation=view()["generation"])
        draft = view()
        edit = dict(project=key, generation=draft["generation"], started=draft["lock"]["started"],
                    action="class", role="tag", code="008", name="Pump", reason="Synthetic edit")
        self.assertTrue(self.api("plan", **edit)["counts"])
        class_id = self.api("apply", **edit)["key"]
        self.assertEqual(self.files[project_file]["bytes"], committed)
        self.assertEqual(self.reopen(), key)
        draft = view()
        self.assertEqual(draft["lock"]["owner"], "portable")
        self.assertEqual([(row["id"], row["code"]) for row in draft["catalog"]["classes"]],
                         [(class_id, "008")])

        self.api("accept", project=key, generation=draft["generation"], reason="Check in")
        for step in ("review", "approved", "published"):
            current = view()
            self.assertIn(step, current["actions"])
            self.api(step, project=key, generation=current["generation"], reason=step)
        self.assertEqual(self.reopen(), key)
        self.assertEqual(view()["state"], "Published")

        exports = {}
        for form in ("CSV", "XLSX"):
            reply = self.send("api", data=dict(op="export", project=key, destination="Synapse",
                                               revision="R1", format=form))
            self.assertTrue(reply["binary"])
            if form == "CSV":
                with ZipFile(BytesIO(b64decode(reply["body"]))) as bundle:
                    files = [dict(name=name, data=b64encode(bundle.read(name)).decode("ascii"))
                             for name in bundle.namelist()]
            else:
                files = [dict(name="export.xlsx", data=reply["body"])]
            exports[form] = read_upload(json.dumps(files), self.scratch)
        self.assertEqual(exports["CSV"], exports["XLSX"])
        self.assertEqual(len(exports["CSV"]), 22)
        self.assertEqual(exports["CSV"]["Manifest"][0]["project_id"], key)
        self.assertEqual([(row["id"], row["code"]) for row in exports["CSV"]["Classes"]],
                         [(class_id, "008")])

    def test_open_existing_project_requires_exact_filename_identity(self):
        store = ProjectStore(self.scratch / "existing")
        original = store.create("Existing format 1 project", "004")
        path = store.path(original.id)
        contents = b64encode(path.read_bytes()).decode("ascii")

        self.files[path.name] = dict(name=path.name, bytes=contents)
        self.assertEqual(self.reopen(), original.id)
        self.assertEqual(self.api("open", project=original.id)["name"], original.name)

        other = store.create("Different synthetic project")
        reply = self.send("open", 422, files=[dict(name=store.path(other.id).name, bytes=contents)])
        self.assertNotIn("files", reply)
        self.assertEqual([row["id"] for row in self.api("list")["projects"]], [original.id])

    def test_moving_one_file_preserves_remaining_models_and_returning_checkout(self):
        first = self.send("new", name="Moved")["body"]["id"]
        second = self.send("new", name="Other")["body"]["id"]
        self.api("take", project=first, generation=self.api("open", project=first)["generation"])
        name = f"{first}.soma.sqlite"
        moved = self.files.pop(name)
        self.assertEqual(self.reopen(), second)
        self.api("open", project=second)
        self.files[name] = moved
        self.reopen()
        self.assertEqual(self.api("open", project=first)["lock"]["owner"], "portable")

    def test_divergent_same_generation_copy_rejects_check_in_after_restart(self):
        key = self.send("new", name="Original")["body"]["id"]
        self.api("take", project=key, generation=self.api("open", project=key)["generation"])
        draft = self.api("open", project=key)
        self.api("apply", project=key, generation=draft["generation"], started=draft["lock"]["started"],
                 action="metadata", name="Draft", code="", description="", reason="Edit")
        name = f"{key}.soma.sqlite"
        original = self.files[name]
        path = self.scratch / name
        path.write_bytes(b64decode(original["bytes"]))
        db = sqlite3.connect(path)
        try:
            with db:
                db.execute("UPDATE project SET name='Divergent copy'")
        finally:
            db.close()
        self.files[name] = dict(name=name, bytes=b64encode(path.read_bytes()).decode("ascii"))
        self.reopen()
        draft = self.api("open", project=key)
        accept = dict(op="accept", project=key, generation=draft["generation"], reason="Check in")
        self.send("api", 409, data=accept)
        self.assertEqual(b64decode(self.files[name]["bytes"]), path.read_bytes())
        self.files[name] = original
        self.reopen()
        self.send("api", data=accept)
        self.assertEqual(self.api("open", project=key)["name"], "Draft")

    def desktop_history_fixture(self, *, corrupt=False):
        home = self.scratch / "desktop"
        home.mkdir()
        with exclusive(home) as desktop:
            first = publish(desktop.store, station(desktop.store))
            key = first.id
            desktop.issue("desktop")
            versions.change(desktop, key, "desktop",
                            dict(op="tagRelease", generation=first.generation, version="1.0.0"), False)
            with desktop.db as db:
                for index in range(205):
                    catalogue.log(db, key, "desktop", "saveWork", f"Older note {index}")
                catalogue.log(db, "another-project", "desktop", "discard", "Other project's history")
            second = publish(desktop.store, desktop.store.save(first, "Second release", "001", ""))
            versions.change(desktop, key, "desktop",
                            dict(op="tagRelease", generation=second.generation, version="2.0.0"), False)
            expected_tags = versions.tags(desktop.db, key)
            if corrupt:
                with desktop.db as db:
                    db.execute("UPDATE releases SET checksum='invalid' WHERE version='2.0.0'")
        model = home / "projects" / f"{key}.soma.sqlite"
        data = b64encode((home / "access.sqlite").read_bytes()).decode("ascii")
        self.files[model.name] = dict(name=model.name, bytes=b64encode(model.read_bytes()).decode("ascii"))
        self.reopen()
        return key, model, data, expected_tags

    def test_desktop_import_preserves_release_tags_and_paginated_operation_history(self):
        key, model, database, expected_tags = self.desktop_history_fixture()
        self.api("take", project=key, generation=self.api("open", project=key)["generation"])
        before = self.api("open", project=key)
        self.assertEqual(before["versions"]["tags"], [])
        imported = self.send("importDesktopHistory", database=database)
        self.assertEqual(imported["body"], dict(projects=1, releases=2, operations=207))
        self.assertEqual([change["name"] for change in imported["files"]], [SIDECAR])
        repeated = self.send("importDesktopHistory", database=database)
        self.assertEqual(repeated["body"], dict(projects=1, releases=0, operations=0))
        self.assertEqual(repeated["files"], [])
        self.assertEqual(self.reopen(), key)
        after = self.api("open", project=key)
        self.assertEqual(after["versions"]["tags"], expected_tags)
        self.assertEqual(after["events"], before["events"])
        self.assertEqual(after["catalog"], before["catalog"])
        self.assertEqual(after["lock"], before["lock"])
        self.assertEqual(b64decode(self.files[model.name]["bytes"]), model.read_bytes())
        page = after["versions"]
        history = list(page["history"])
        while page["cursor"]:
            page = self.api("historyPage", generation=after["generation"], project=key, **page["cursor"])
            history.extend(page["history"])
        self.assertEqual((history[0]["author"], history[0]["state"]), ("portable", "take"))
        self.assertEqual([row["reason"] for row in history if row["state"] == "saveWork"],
                         [f"Older note {index}" for index in reversed(range(205))])
        self.assertNotIn("Other project's history", {row["reason"] for row in history})

    def test_desktop_import_rejects_inconsistent_release_without_partial_history(self):
        key, _, database, _ = self.desktop_history_fixture(corrupt=True)
        before = self.api("open", project=key)
        self.assertNotIn("files", self.send("importDesktopHistory", 422, database=database))
        after = self.api("open", project=key)
        self.assertEqual(after["versions"], before["versions"])
