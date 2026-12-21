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
from src.exchange.viewer import read_upload
from src.portable.engine import dispatch, SIDECAR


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
