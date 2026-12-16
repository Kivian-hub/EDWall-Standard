"""Synthetic station, isolated access database and independent server sessions."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.server.access import exclusive, Denied
from src.server.service import Service, Conflict
from src.server.snapshot import backup, restore
from tests.fixtures.publication import station
from tests.unit.test_server import edit


class Management(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path(".local/tmp").resolve())))
        self.office = self.enterContext(exclusive(self.root))
        self.key = station(self.office.store).id
        self.tokens = {}
        for role in ("Administrator", "Reader", "Author", "Creator"):
            name = role.lower()
            self.tokens[name] = self.office.issue(name)
            self.office.set_role(name, role)
            self.office.grant(self.key, name, "editor")
        self.service = Service(self.office)

    def call(self, user, op, **args):
        return self.service.request(self.tokens[user], {"project":self.key,"op":op,**args})

    def test_folders(self):
        def run(op, **args):
            return self.call("creator", op, **args)
        root = run("folder", folder="", title="Станции")["id"]
        child = run("folder", folder=root, title="Насосы")["id"]
        with self.assertRaises(ValueError):
            run("folder", folder=child, title="Лишняя")
        with self.assertRaises(Denied):
            run("removeFolder", folder="public")
        run("link", folder=child)
        run("move", folder="personal", source=child)
        self.assertIn(("personal",self.key), run("catalogue")["links"])
        self.assertNotIn(("personal",self.key), self.call("author","catalogue")["links"])
        run("unlink", folder="personal")
        self.assertIn(("loose",self.key), run("catalogue")["links"])
        run("removeFolder", folder=child)
        run("removeFolder", folder=root)

    def test_roles(self):
        for user in self.tokens:
            self.assertEqual(self.call(user,"list")["create"],user in ("administrator","creator"))
            self.assertEqual(self.call(user,"open")["take"],user!="reader")
        for user in ("author","reader"):
            with self.assertRaises(Denied):
                self.call(user,"create",name="Запрет",code="T")
            with self.assertRaises(Denied):
                self.call(user,"access")
        self.call("administrator","team",title="Технологи")
        team = next(iter(self.call("administrator","access")["teams"]))
        self.call("administrator","join",team=team,name="author")
        self.office.grant(self.key,"author","none")
        def set_right(right,decision):
            self.call("administrator","permission",subject="@"+team,projects=self.key,
                      right=right,decision=decision)
        for r in ("read","write"):
            set_right(r,"allow")
        info = self.call("author","open")
        self.assertTrue(info["take"])
        self.assertFalse(info["profile"])
        self.call("author","take",generation=info["generation"])
        with self.assertRaises(Denied):
            self.call("author","apply",action="delete",group="profiles",key="SQL",
                      generation=info["generation"],reason="Запрет")
        set_right("profile","allow")
        self.assertTrue(self.call("author","open")["profile"])
        extra = station(self.office.store)
        with self.assertRaises(Denied):
            self.call("author","open",project=extra.id)
        set_right("read","deny")
        for op in ("version","open","apply","accept"):
            with self.assertRaises(Denied):
                self.call("author",op,generation=info["generation"])
        self.call("administrator","removeTeam",team=team)
        self.assertEqual(self.call("administrator","access")["rights"],[])

    def test_release_and_retirement(self):
        from datetime import datetime, timedelta
        from src.adapters.revisions import publication
        from tests.unit.test_publication import publish
        store = self.office.store
        p = publish(store, store.open(self.key))
        original = publication(store, self.key, "R1").checksum
        tag = dict(version="1.0.0", generation=p.generation)
        with self.assertRaises(Denied):
            self.call("reader", "tagRelease", **tag)
        self.call("author", "take", generation=p.generation)
        with self.assertRaises(ValueError):
            self.call("author", "tagRelease", **tag)
        self.call("author", "discard", generation=p.generation)
        for bad in ("1", "1.01.0", "0.0.0", "-1.2.3", "2.0.0.1"):
            with self.assertRaises(ValueError):
                self.call("author", "tagRelease", generation=p.generation, version=bad)
        self.call("author", "tagRelease", **tag)
        with self.assertRaises(ValueError):
            self.call("author", "tagRelease", **tag)
        v = self.call("reader", "open")["versions"]
        self.assertEqual(v["version"], "1.0.0.0")
        self.assertEqual(v["tags"][0]["author"], "author")
        self.assertEqual(v["tags"][0]["checksum"], original)
        self.assertEqual(datetime.fromisoformat(v["tags"][0]["time"]).utcoffset(), timedelta())
        self.call("creator", "create", edition="R1", code="D", name="Dependent")
        with self.assertRaises(ValueError):
            self.call("administrator", "retireStandard", generation=p.generation, reason="Obsolete")
        self.assertEqual(publication(store, self.key, "R1").checksum, original)

    def test_latest_operations_and_retired_read_only(self):
        from src.server.catalogue import log
        with self.office.db as db:
            for index in range(205):
                log(db, self.key, "creator", "move", str(index))
        before = self.call("reader", "open")
        rows = before["versions"]["history"]
        self.assertEqual([r["reason"] for r in rows], [str(i) for i in range(204, 4, -1)])
        self.call("administrator", "retireStandard", generation=before["generation"], reason="Obsolete")
        self.assertFalse(self.call("author", "open")["take"])
        with self.assertRaises(Denied):
            self.call("author", "take", generation=before["generation"])
        self.assertEqual(self.call("reader", "open")["model"], before["model"])

    def test_work(self):
        def run(op, **args):
            return self.call("author",op,**args)
        original = run("open")
        data = edit(original,"Условная площадка")
        with self.assertRaises(Denied):
            run("edit",**data)
        run("take",generation=original["generation"])
        run("edit",**data)
        g = run("open")["generation"]
        other = self.call("creator","open")
        self.assertEqual(other["model"],original["model"])
        self.assertEqual(other["lock"]["owner"],"author")
        with self.assertRaises(Denied):
            self.call("creator","edit",**data)
        with self.assertRaises(Denied):
            run("review",generation=g,reason="Запрет")
        run("undo",generation=g)
        self.assertEqual(run("open")["model"],original["model"])
        with self.assertRaises(Conflict):
            run("edit",**data)
        run("edit",**edit(run("open"),"Площадка 2"))
        saved = run("open")
        g = saved["generation"]
        run("saveWork",generation=g)
        archive = self.root / "backup.zip"
        target = self.root / "restored"
        restore(target,archive,backup(self.office,archive))
        with exclusive(target) as restored:
            self.service = Service(restored)
            self.assertEqual(run("open")["model"],saved["model"])
            with patch("src.server.work.os.replace",side_effect=OSError), self.assertRaises(OSError):
                run("accept",generation=g)
            self.assertEqual(run("open")["model"],saved["model"])
            self.assertEqual(self.call("creator","open")["model"],original["model"])
            run("accept",generation=g)
            self.assertEqual(self.call("creator","open")["model"],saved["model"])
            run("take",generation=g)
            run("edit",**edit(run("open"),"Будет отменено"))
            run("discard",generation=g+1)
            self.assertEqual(run("open")["model"],saved["model"])
        self.service = Service(self.office)
        with self.assertRaises(ValueError):
            self.call("administrator","recover",generation=g)
        self.call("administrator","recover",generation=g,reason="Сохранено перед снятием")
        self.assertIsNone(run("open")["lock"])
        self.assertEqual(run("open")["model"],original["model"])
        saved = run("open")["versions"]["archives"][0]
        self.assertEqual(saved["owner"], "author")
        params = dict(archive=saved["id"], generation=original["generation"])
        archived = run("archive", **params)
        self.assertTrue(archived["rows"])
        self.assertEqual(archived["generation"], g)
        self.assertEqual(self.call("administrator","archive", **params), archived)
        reader = self.call("reader", "open")
        self.assertEqual(reader["versions"]["archives"], [])
        self.assertNotIn(saved["label"], str(reader))
        for other in ("creator", "reader"):
            with self.assertRaises(Denied):
                self.call(other, "archive", **params)
        self.assertEqual(run("open")["model"], original["model"])
