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

    def test_general_migration(self):
        from src.server.editor import command
        store = self.store
        p = publish(store, station(store))
        prior = package(store, p.id, "R1", "SQL")
        with store.edit_standard(p) as model:
            model.definitions["abstract"] = True
        p = store.open(p.id)
        before = store.read_classes(p.id)
        with self.assertRaisesRegex(ValueError, "cycle"):
            with store.edit_classes(p) as writer:
                item = writer.create("general", "001", "Generic")
                writer.set_parent(item.id, item.id)
        with connection(store.path(p.id)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (8,))
        self.assertEqual(store.read_classes(p.id), before)
        with store.edit_standard(p, include_classes=True) as (model, writer):
            for role in ("tag", "equipment", "document", "general"):
                key = command(model, writer, dict(action="class", reason="Test", role=role, name=role,
                              code="001", sortOrder="0", abstract="yes", obsolete="yes"), "engineer")
            child = writer.create("general", "002", "Child", key)
            with self.assertRaises(ValueError):
                writer.retire(key)
        result = store.read_classes(p.id)
        self.assertEqual(len([c for c in result.classes if c.code == "001"]), 4)
        self.assertEqual(result.installations, before.installations)
        self.assertTrue(set(before.classes) <= set(result.classes))
        self.assertIn((child.id, key), result.parents)
        with connection(store.path(p.id)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (9,))
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
        self.assertEqual(package(store, p.id, "R1", "SQL"), prior)
        self.assertTrue(store.read_standard(p.id).definitions["class/" + key]["abstract"])

    def test_branch_changes_and_constraints(self):
        from src.model.permissible import check, edit
        from src.model.classes import ClassCatalog
        from src.server.editor import branch_changes
        p = station(self.store)
        model = self.store.read_standard(p.id)
        cat = self.store.read_classes(p.id)
        labels = {c.id:c.code for c in cat.classes}
        pump = next(c.id for c in cat.classes if c.role == "tag" and c.code == "PUMP")
        motor = next(k for k,v in labels.items() if v == "MOTOR")
        child = next(k for k,v in labels.items() if v == "CHILD")
        doc = next(k for k,v in labels.items() if v == "DOC")
        equipment = next(c.id for c in cat.classes if c.role == "equipment")
        ref = next(k for k,a in model.attributes.items() if a.code == "REF")
        data = dict(attr=ref, minimum="0", maximum="unbounded", dataType="String")
        edit(model,cat,dict(data,roles="document,equipment,tag"))
        for obj, label in ((doc,"Document number"), (equipment,"Serial number")):
            edit(model,cat,dict(data,owner=obj,label=label))
            self.assertEqual(model.definitions[f"property/{obj}/{ref}"]["label"], label)
        edit(model,cat,dict(data,owner=pump,validation="Association",relation="Linked",targets=motor))
        changed = ClassCatalog(cat.classes,cat.installations,((child,motor),))
        self.assertTrue(any("REF" in line for line in branch_changes(model,cat,changed,child,labels)))
        with self.assertRaises(ValueError):
            edit(model,cat,dict(data,owner=pump,validation="Association",relation="Linked",targets=motor+","+doc))
        with self.assertRaises(ValueError):
            edit(model,cat,dict(data,roles="document,equipment,tag",dataType="Integer"))
        for kind, size, mode, rule, good, bad in (
            ("Boolean", "", "", "", "true", "yes"),
            ("Integer", "2", "ValueRangeInclusive", "-1,90", "-1", "91"),
            ("Decimal", "2,2", "ValueRangeInclusive", "0,99", "12.23", "12.233"),
            ("String", "3", "RegularExpression", "[0-9]+", "001", "0001"),
            ("String", "", "Enumeration", "UP\nP+", "P+", "PP"),
        ):
            row = dict(type=kind,size=size,validation=mode,constraint=rule,minimum="1",maximum="unbounded")
            check(row,{},[good,good])
            for values in ([], [bad]):
                with self.assertRaises(ValueError):
                    check(row,{},values)

    def test_no_prior_publication(self):
        p = station(self.store)
        with self.store.edit_standard(p) as m:
            m.definitions["concepts"] = {"A": {"name": "Общий"}}
        publish(self.store, self.store.open(p.id))
        self.assertEqual(publication(self.store, p.id, "R1").model.definitions, m.definitions)

    def test_collect_independent_causes(self):
        from src.model.diagnostics import diagnose
        p = publish(self.store, station(self.store))
        released = package(self.store, p.id, "R1", "Synapse")
        m = self.store.read_standard(p.id)
        cat = self.store.read_classes(p.id)
        flow = next(k for k, a in m.attributes.items() if a.code == "FLOW")
        m.layers[flow]["base"]["unresolved"] = True
        next(row for k,row in m.requirements.items() if flow in k)["rdl"] = {"si":"US gpm"}
        m.profiles["Synapse"]["limit"] = 2
        before = m.encode()
        issues = diagnose(m,cat)
        self.assertTrue({"values","unit","order"} <= {r["field"] for r in issues})
        self.assertEqual({r["severity"] for r in issues}, {"hint","warning","error","suggestion"})
        self.assertEqual(m.encode(), before)
        m.layers[flow]["base"]["unresolved"] = False
        remaining = diagnose(m,cat)
        self.assertFalse(any(r["key"] == flow and r["field"] == "values" for r in remaining))
        self.assertTrue({"unit", "order"} <= {r["field"] for r in remaining})
        self.assertFalse(any(i["severity"] == "error" for i in diagnose(self.store.read_standard(p.id),cat)))

        self.assertEqual(released, package(self.store, p.id, "R1", "Synapse"))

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
