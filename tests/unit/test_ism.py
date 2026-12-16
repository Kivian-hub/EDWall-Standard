from pathlib import Path
import tempfile
import unittest

from src.adapters.backup import transfer
from src.adapters.projects import ProjectStore, connection
from src.adapters.revisions import publication
from src.exchange.package import package
from tests.fixtures.publication import station
from tests.unit.test_publication import publish


class ModelUpgrade(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        self.store = ProjectStore(self.home / "projects")

    def test_old_snapshots_and_extended_draft(self):
        store = self.store
        p = publish(store, station(store))
        previous = package(store, p.id, "R1", "SQL")
        def version():
            with connection(store.path(p.id)) as db:
                return db.execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(version(), 7)
        with self.assertRaises(RuntimeError):
            with store.edit_standard(p) as m:
                m.definitions["taxonomies"] = {"T": {"name": "Механика"}}
                raise RuntimeError
        self.assertEqual(version(), 7)
        self.assertEqual(store.open(p.id), p)
        with store.edit_standard(p) as m:
            m.definitions["taxonomies"] = {"T": {"name": "Механика"}}
        self.assertEqual(version(), 8)
        p = publish(store, store.open(p.id))
        self.assertEqual(version(), 8)
        restored = ProjectStore(self.home / "restore")
        transfer(store.path(p.id), restored)
        self.assertEqual(package(restored, p.id, "R1", "SQL"), previous)
        self.assertEqual(publication(restored, p.id, "R2").model.definitions, m.definitions)
        with self.assertRaisesRegex(ValueError, "taxonomies"):
            package(restored, p.id, "R2", "SQL")

    def test_no_prior_publication(self):
        p = station(self.store)
        with self.store.edit_standard(p) as m:
            m.definitions["concepts"] = {"A": {"name": "Общий"}}
        publish(self.store, self.store.open(p.id))
        self.assertEqual(publication(self.store, p.id, "R1").model.definitions, m.definitions)

    def test_collect_independent_causes(self):
        from src.model.diagnostics import diagnose
        p = station(self.store)
        m = self.store.read_standard(p.id)
        cat = self.store.read_classes(p.id)
        flow = next(k for k, a in m.attributes.items() if a.code == "FLOW")
        m.layers[flow]["base"]["unresolved"] = True
        next(row for k,row in m.requirements.items() if flow in k)["rdl"] = {"si":"US gpm"}
        m.profiles["SQL"]["limit"] = 2
        before = m.encode()
        issues = diagnose(m,cat)
        self.assertTrue({"values","unit","order"} <= {r["field"] for r in issues})
        self.assertEqual({r["severity"] for r in issues}, {"hint","warning","error","suggestion"})
        self.assertEqual(m.encode(), before)
        self.assertFalse(any(i["severity"] == "error" for i in diagnose(self.store.read_standard(p.id),cat)))

    def test_import_copy_and_temporary_viewer_permissions(self):
        import base64
        import json
        from src.exchange.files import save
        from src.server.access import exclusive, Denied
        from src.server.service import Service, Conflict
        office = self.enterContext(exclusive(self.home))
        p = publish(office.store, station(office.store))
        service = Service(office)
        user,reader = office.issue("owner"),office.issue("guest")
        office.grant(p.id,"owner","editor")
        office.grant(p.id,"guest","reader")
        contents = package(office.store,p.id,"R1","SQL")
        path = save(contents,self.home/"example","CSV")
        files = json.dumps([dict(name=f.name,data=base64.b64encode(f.read_bytes()).decode()) for f in path.glob("*.csv")])
        before = set(self.home.iterdir())
        view = service.request(reader,dict(op="viewFile",files=files))
        self.assertEqual(before,set(self.home.iterdir()))
        self.assertEqual(view["tables"],contents)
        request = dict(op="copyFile",files=files,fingerprint=view["fingerprint"],name="Из CSV",code="001")
        with self.assertRaises(Denied):
            service.request(reader,request)
        with self.assertRaises(Conflict):
            service.request(user,request | {"fingerprint":"wrong"})
        self.assertEqual(office.store.catalog()[0],[p])
        key = service.request(user,request)["id"]
        self.assertNotEqual(key,p.id)
        model = office.store.read_standard(key)
        self.assertEqual(model.rules,office.store.read_standard(p.id).rules)
        self.assertEqual(len(model.documents),1)
        self.assertEqual(model.profiles,{"SQL":office.store.read_standard(p.id).profiles["SQL"]})
        with self.assertRaises(Denied):
            service.request(reader,dict(op="open",project=key))
        with self.assertRaises(Denied):
            service.request(reader,dict(op="favourites",project=key))
        with self.assertRaises(Denied):
            service.request(reader,dict(op="diagnose",project=key,generation=1))
