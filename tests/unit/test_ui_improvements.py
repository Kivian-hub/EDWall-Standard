"""Verify the 1-click synthetic demo model, API route, and modernized UI invariants."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from src.adapters.projects import ProjectStore
from src.adapters.revisions import events_for
from src.demo import sample_plant
from src.exchange.package import package
from src.portable.engine import dispatch
from src.server.access import exclusive
from src.server.service import Service

ROOT = Path(__file__).resolve().parents[2]


class UiAndDemoImprovements(unittest.TestCase):
    def setUp(self):
        folder = ROOT / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        self.scratch = Path(self.enterContext(tempfile.TemporaryDirectory(dir=folder)))

    def test_sample_plant_has_two_revisions_and_exports(self):
        store = ProjectStore(self.scratch / "projects")
        project = sample_plant(store)
        events = events_for(store, project)
        published = [ev.revision for ev in events if ev.state == "published"]
        self.assertEqual(published, ["R1", "R2"])
        catalog = store.read_classes(project.id)
        self.assertGreaterEqual(len(catalog.classes), 16)
        self.assertGreaterEqual(len(catalog.installations), 4)
        model = store.read_standard(project.id)
        self.assertGreaterEqual(len(model.attributes), 10)
        self.assertIn("SQL", model.profiles)
        self.assertIn("Synapse", model.profiles)
        for rev in ("R1", "R2"):
            pkg = package(store, project.id, rev, "Synapse")
            self.assertEqual(len(pkg), 22)
            self.assertEqual(pkg["Manifest"][0]["revision"], rev)

    def test_service_demo_op_respects_permissions(self):
        office_dir = self.scratch / "office"
        office_dir.mkdir()
        with exclusive(office_dir) as office:
            creator = office.issue("creator")
            office.set_role("creator", "Creator")
            reader = office.issue("reader")
            office.set_role("reader", "Reader")
            service = Service(office)
            with self.assertRaises(Exception):
                service.request(reader, {"op": "demo"})
            created = service.request(creator, {"op": "demo"})
            self.assertIn("id", created)
            opened = service.request(creator, {"op": "open", "project": created["id"]})
            self.assertEqual(opened["name"], "North Sea Separator Unit")
            self.assertEqual(opened["revision"], "R2")

    def test_portable_demo_op_creates_and_opens(self):
        from functools import partial
        with patch("src.portable.engine.TemporaryDirectory",
                   partial(tempfile.TemporaryDirectory, dir=self.scratch)):
            self.addCleanup(dispatch, json.dumps({"command": "close"}))
            opened = json.loads(dispatch(json.dumps({"command": "open", "files": []})))
            self.assertEqual(opened["status"], 200)
            reply = json.loads(dispatch(json.dumps({"command": "api", "data": {"op": "demo"}})))
            self.assertEqual(reply["status"], 200)
            project_id = reply["body"]["id"]
            self.assertTrue(any(f["name"] == f"{project_id}.soma.sqlite" for f in reply["files"]))
            detail = json.loads(dispatch(json.dumps({
                "command": "api", "data": {"op": "open", "project": project_id},
            })))
            self.assertEqual(detail["status"], 200)
            self.assertEqual(detail["body"]["name"], "North Sea Separator Unit")

    def test_list_marks_sample_for_reopening_without_confusing_named_projects(self):
        folder = self.scratch / "samples"
        folder.mkdir()
        with exclusive(folder) as office:
            token = office.issue("author")
            office.set_role("author", "Creator")
            service = Service(office)
            sample = service.request(token, {"op": "demo"})
            other = service.request(token, {"op": "create", "name": "North Sea Separator Unit",
                                            "code": "OTHER", "description": ""})
            projects = service.request(token, {"op": "list"})["projects"]
            markers = {p["id"]: p["sample"] for p in projects}
            self.assertIs(markers[sample["id"]], True)
            self.assertIs(markers[other["id"]], False)

    def test_web_shell_modern_ui_invariants(self):
        html = (ROOT / "src/server/index.html").read_text("utf-8")
        css = (ROOT / "src/server/style.css").read_text("utf-8")
        js = (ROOT / "src/server/app.js").read_text("utf-8")
        self.assertIsNone(re.search(r'\bstyle\s*=', html, re.IGNORECASE))
        for marker in ('id="palette"', 'id="theme"', 'id="sampleProject"', 'id="openPalette"'):
            self.assertIn(marker, html)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn("tectumTheme", js)
