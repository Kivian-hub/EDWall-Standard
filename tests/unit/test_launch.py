from pathlib import Path
import tempfile
from threading import Event
import unittest
from src.i18n import using_language

from src.adapters.projects import ProjectStore
from src.server.access import exclusive
from src.server.launch import running
from src.demo import station
from src.demo import publish
from tests.unit.test_server import edit, request


class Launcher(unittest.TestCase):
    def test_private_desktop(self):
        from src.server.launch import desktop_session
        from urllib.parse import urlsplit
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        store = ProjectStore(root / "projects")
        p = station(store)

        def enter(url):
            port = urlsplit(url).port
            ticket = url.split("#open=")[1]
            auth = request(port,ticket,"redeem")
            self.assertEqual(auth["project"],p.id)
            request(port,ticket,"redeem",403)
            return port, auth["token"]

        opened = Event()
        with desktop_session(store, lambda:"en", p.id, opened=opened) as link:
            port, first = enter(link)
            self.assertFalse(opened.is_set())
            request(port,"invalid","open",403,project=p.id)
            self.assertFalse(opened.is_set())
            initial = request(port,first,"open",project=p.id)
            self.assertTrue(opened.is_set())
            self.assertTrue(initial["profile"])
            request(port,first,"take",project=p.id,generation=p.generation)
            request(port,first,"edit",**edit(initial,"Site 19"))
        with desktop_session(store, lambda:"ru", p.id, reader=True) as link:
            port, second = enter(link)
            request(port,first,"list",403)
            shared = request(port,second,"open",project=p.id)
            self.assertEqual(shared["model"],initial["model"])
            self.assertFalse(shared["profile"])
            request(port,second,"accept",403,project=p.id,generation=p.generation+1)
        with desktop_session(store, lambda:"en", p.id) as link:
            port, third = enter(link)
            request(port,first,"list",403)
            request(port,second,"list",403)
            request(port,third,"accept",project=p.id,generation=p.generation+1)
        self.assertEqual(store.open(p.id).generation,p.generation+1)
        with exclusive(root) as office:
            with self.assertRaises(ValueError), desktop_session(office.store,lambda:"en",p.id):
                self.fail("Server data cannot be used as a standalone office")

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
