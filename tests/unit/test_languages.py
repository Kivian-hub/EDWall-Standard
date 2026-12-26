"""Language selection must not reach project data or exchange values."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import tempfile
import threading
import unittest

from src.exchange.package import package
from src.i18n import language, using_language, preference, save_language
from src.ru_ui import MESSAGES, merge
from src.server.access import exclusive
from src.server.http import ASSETS, listen
from src.demo import station
from src.demo import publish
from tests.unit.test_server import request

ROOT = Path(__file__).resolve().parents[2]


class DocumentationEncoding(unittest.TestCase):
    def test_russian_readme_and_portable_guide(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn('href="#russian">Русский</a>', readme)
        self.assertIn("## Русский", readme)
        self.assertIn("Пример модели", readme.split("## Русский", 1)[1])
        guide = (ROOT / "docs/PORTABLE.md").read_text(encoding="utf-8")
        for text in (readme, guide):
            self.assertNotRegex(text, r"\ufffd|\u0412\u00b7|\u0432\u0402|(?:[РС][\u0080-\u00bf\u0400-\u045f\u2000-\u2122]){3,}")


class Languages(unittest.TestCase):
    def setUp(self):
        folder = ROOT / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=folder)))

    def test_translation_sections_have_no_duplicate_keys(self):
        import ast
        for path in (ROOT / "src/translations").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Dict):
                    keys = [key.value for key in node.keys]
                    self.assertEqual(len(keys), len(set(keys)), path)
        with self.assertRaisesRegex(ValueError, "Duplicate translation keys"):
            merge({"Table": "first"}, {"Table": "second"})

    def test_portable_archive_includes_all_translation_sections(self):
        from tools.build_portable import source_files
        import openpyxl
        sources = {name.as_posix() for name, _ in source_files(Path(openpyxl.__file__).parents[1])}
        sections = {p.relative_to(ROOT).as_posix() for p in (ROOT / "src/translations").glob("*.py")}
        self.assertTrue(sections)
        self.assertFalse(sections - sources)

    def test_portable_startup_overrides_do_not_replace_preferences(self):
        import subprocess
        subprocess.run(["node", "tests/integration/portable_preferences.cjs"], cwd=ROOT, check=True)

    def test_direct_3d_transfer_is_bound_to_the_opened_window_and_selection(self):
        import subprocess
        subprocess.run(["node", "tests/integration/portable_3d_transfer.cjs"], cwd=ROOT, check=True)

    def test_model_actions_wait_for_first_open(self):
        import subprocess
        subprocess.run(["node", "tests/integration/model_opening.cjs"], cwd=ROOT, check=True)

    def test_preferences(self):
        self.assertEqual(language(), "en")
        self.assertEqual(preference(self.home), "en")
        save_language(self.home, "ru")
        self.assertEqual(preference(self.home), "ru")
        with self.assertRaises(ValueError):
            save_language(self.home, "unknown")
        save_language(self.home, "en")
        self.assertEqual(preference(self.home), "en")

    def test_static_templates(self):
        for name, _ in ASSETS.values():
            source = (ROOT / "src/server" / name).read_text("utf8")
            for key in re.findall(r"\[\[t:([^\]]+)\]\]", source):
                self.assertIn(key, MESSAGES)
                self.assertFalse(set(MESSAGES[key]) & set("'\"\\<>\n"), key)
        for key, value in MESSAGES.items():
            self.assertEqual(sorted(re.findall(r"{\d[^}]*}", key)),
                             sorted(re.findall(r"{\d[^}]*}", value)), key)

    def test_requests_and_publications(self):
        office = self.enterContext(exclusive(self.home))
        project = publish(office.store, station(office.store))
        token = office.issue("tester")
        office.grant(project.id, "tester", "editor")
        server = self.enterContext(listen(office))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        port = server.server_port

        def load(code):
            return request(port, token, "open", project=project.id, headers={"X-Soma-Language": code})

        with ThreadPoolExecutor(max_workers=3) as pool:
            en, ru, fallback = pool.map(load, ("en", "ru", "unknown"))
        self.assertEqual(en, fallback)
        self.assertEqual((en["state"], ru["state"]), ("Published", "Опубликовано"))
        for key in ("events", "model", "catalog", "units", "attributes", "generation"):
            self.assertEqual(en[key], ru[key])
        ticket = request(port, token, "switchLanguage")["ticket"]
        self.assertEqual(request(port, ticket, "resume")["token"], token)
        request(port, ticket, "resume", 403)
        request(port, "invalid", "switchLanguage", 403)
        for target in ("SQL", "Synapse"):
            original = package(office.store, project.id, "R1", target)
            with using_language("ru"):
                self.assertEqual(package(office.store, project.id, "R1", target), original)
