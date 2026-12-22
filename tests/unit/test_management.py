"""Synthetic station, isolated access database and independent server sessions."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.server.access import exclusive, Denied
from src.server.service import Service, Conflict
from src.server.snapshot import backup, restore
from src.demo import station
from tests.unit.test_server import edit


class Management(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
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

    def test_catalogue_organise_policy_and_legacy_capacity(self):
        root = self.call("creator", "folder", folder="", title="Shared parent")["id"]
        child = self.call("creator", "folder", folder=root, title="Shared child")["id"]
        for folder in ("public", root):
            self.call("administrator", "placePermission", folder=folder, shortcut="",
                      subject="creator", placeRight="organise", decision="deny")
        writable = self.call("creator", "catalogue")["writable"]
        self.assertNotIn("", writable)
        self.assertNotIn(child, writable)
        self.assertIn("personal", writable)
        self.assertTrue(self.call("creator", "list")["create"])

        self.tokens["legacy"] = self.office.issue("legacy")
        self.office.grant(self.key, "legacy", "editor")
        self.assertTrue(self.call("legacy", "list")["create"])
        self.call("administrator", "permission", projects=self.key, subject="legacy",
                  right="write", decision="deny")
        self.assertFalse(self.call("legacy", "list")["create"])

    def test_reader_diagnosis_keeps_shared_validation(self):
        generation = self.office.store.open(self.key).generation
        recorded = self.call("creator", "diagnose", generation=generation)
        read_only = self.call("reader", "diagnose", generation=generation)
        self.assertEqual(read_only, recorded)
        self.assertEqual(self.office.db.execute(
            "SELECT author FROM validation_runs").fetchall(), [("creator",)])

    def test_locations_and_fixed_selection(self):
        def create(op, **args):
            return self.call("creator", op, **args)
        def admin(op, **args):
            return self.call("administrator", op, **args)
        root = create("folder", folder="", title="Accounts")["id"]
        child = create("folder", folder=root, title="Draft")["id"]
        other = create("folder", folder=root, title="Public")["id"]
        create("renameFolder", folder=child, title="Restricted")
        with self.assertRaises(ValueError):
            create("renameFolder", folder=child, title="Public")
        with self.assertRaises(Denied):
            create("renameFolder", folder="personal", title="Private")
        create("link", folder=child)
        admin("team", title="Visitors")
        team = next(iter(admin("access")["teams"]))
        admin("join", team=team, name="reader")
        def policy(folder, decision, shortcut="", right="browse", who="@"+team):
            admin("placePermission", folder=folder, shortcut=shortcut,
                  subject=who, placeRight=right, decision=decision)
        policy(root, "deny")
        tree = self.call("reader","catalogue")
        self.assertNotIn(root, tree["folders"])
        self.assertNotIn(child, tree["folders"])
        self.assertNotIn("Restricted", str(tree))
        self.assertIn(("loose",self.key), tree["links"])
        policy(root, "reset")
        self.office.grant(self.key, "reader", "none")
        policy(child, "allow", self.key)
        tree = self.call("reader","catalogue")
        self.assertEqual(tree["locked"], {child:1})
        self.assertNotIn(self.key, str(tree))
        with self.assertRaises(Denied):
            self.call("reader", "open")
        with self.assertRaises(Denied):
            create("move", source=child, folder=other)
        policy(child, "allow", self.key, who="creator")
        policy(child, "deny", self.key, "organise", "creator")
        with self.assertRaises(Denied):
            create("unlink", folder=child)
        policy(child, "reset", self.key, "organise", "creator")
        with self.assertRaises(ValueError):
            create("move", source=child, folder="personal")
        create("move", source=child, folder=other)
        self.assertEqual(self.call("reader","catalogue")["locked"], {other:1})
        keys = [k for f,k in admin("access")["links"] if f in (child,other)]
        admin("permission", projects=",".join(keys), subject="@"+team, right="read", decision="allow")
        extra = station(self.office.store)
        self.office.grant(extra.id, "creator", "editor")
        create("link", project=extra.id, folder=other)
        self.assertIn((other,self.key),self.call("reader","catalogue")["links"])
        with self.assertRaises(Denied):
            self.call("reader", "open", project=extra.id)
        admin("removeTeam", team=team)
        create("unlink", folder=other)
        self.assertFalse(admin("access")["placeRights"])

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
        from src.demo import publish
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
        page = before["versions"]
        with self.office.db as db:
            log(db, self.key, "creator", "move", "new")
        older = self.call("reader", "historyPage", generation=before["generation"], **page["cursor"])
        self.assertEqual([r["reason"] for r in older["history"][:5]], ["4","3","2","1","0"])
        self.assertIsNone(older["cursor"])
        self.call("administrator", "retireStandard", generation=before["generation"], reason="Obsolete")
        self.assertFalse(self.call("author", "open")["take"])
        with self.assertRaises(Denied):
            self.call("author", "take", generation=before["generation"])
        self.assertEqual(self.call("reader", "open")["model"], before["model"])

    def test_work_steps_and_interrupted_commit(self):
        def run(op, **args):
            return self.call("author", op, **args)
        initial = run("open")
        g = initial["generation"]
        run("take", generation=g)
        models = [initial["model"]]
        for title in ("First", "Second", "Third"):
            run("edit", **edit(run("open"), title))
            models.append(run("open")["model"])
        g += 3
        for op, index in (("undo",2), ("undo",1), ("undo",0), ("redo",1), ("redo",2), ("undo",1)):
            run(op, generation=g)
            g += 1
            current = run("open")
            self.assertEqual(current["generation"], g)
            self.assertEqual(current["model"], models[index])
        run("edit", **edit(current, "Replacement"))
        g += 1
        final = run("open")
        self.assertFalse(final["lock"]["redo"])
        with self.assertRaises(ValueError):
            run("redo", generation=g)
        with patch("src.server.work.log", side_effect=OSError), self.assertRaises(OSError):
            run("accept", generation=g)
        self.assertEqual(self.call("reader", "open")["model"], final["model"])
        for op in ("saveWork","undo","redo"):
            with self.assertRaises(ValueError):
                run(op, generation=g)
        with patch("src.server.work.os.replace", side_effect=AssertionError):
            run("accept", generation=g)
        recovered = run("open")
        self.assertIsNone(recovered["lock"])
        self.assertEqual(len(recovered["versions"]["archives"]), 1)
        self.assertEqual([r[1] for r in recovered["operations"]].count("accept"), 1)
        self.assertFalse(self.office.db.execute("SELECT 1 FROM work_steps").fetchone())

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
