from pathlib import Path
import tempfile
import unittest
from src.i18n import using_language

from src.adapters.projects import ProjectStore
from src.server.access import exclusive
from src.server.launch import running
from tests.fixtures.publication import station
from tests.unit.test_publication import publish
from tests.unit.test_server import edit, request


class Launcher(unittest.TestCase):
    @using_language("ru")
    def test_demo_and_existing_installation(self):
        folder = Path(__file__).resolve().parents[2] / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=folder)))
        store = ProjectStore(home / "seed")
        key = publish(store, station(store)).id
        root = home / "demo"
        seed = store.path(key)
        with running(root, seed, lambda: "ru") as (address, link):
            port = int(address.split(":")[-1])
            with self.assertRaisesRegex(ValueError, "уже запущен"), running(root, seed):
                self.fail("duplicate listener")
            def login(role):
                ticket = link(role).split("=")[1]
                token = request(port, ticket, "redeem")["token"]
                request(port, ticket, "redeem", 403)
                return token
            editor, reader, reviewer = [login(r) for r in ("editor", "reader", "reviewer")]
            info = request(port, reader, "open", project=key)
            self.assertEqual(info["state"], "Опубликовано")
            data = edit(info, "Пример изменения")
            request(port, reader, "edit", 403, **data)
            request(port, editor, "edit", **data)
            request(port, editor, "review", generation=info["generation"] + 1,
                    project=key, reason="Проверка")
            self.assertEqual(request(port, reviewer, "open", project=key)["revision"], "R2")
        with running(root, seed, lambda: "ru") as (address, link):
            port = int(address.split(":")[-1])
            request(port, editor, "list", 403)
            token = request(port, link("editor").split("=")[1], "redeem")["token"]
            reopened = request(port, token, "open", project=key)
            self.assertEqual(reopened["attributes"][data["attribute"]]["ru"], "Пример изменения")
        other = home / "other"
        other.mkdir()
        with exclusive(other) as office:
            admin_key = office.issue("local")
        with running(other) as (address, link):
            port = int(address.split(":")[-1])
            self.assertEqual(address, link("editor"))
            request(port, "untrusted", "redeem", 403)
            request(port, admin_key, "list")
