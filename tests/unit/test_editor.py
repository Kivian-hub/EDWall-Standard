"""No external library or browser needed for command-level regression."""
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
from src.i18n import using_language

from src.server.access import exclusive, Denied
from src.server.service import Service, Conflict
from src.adapters.projects import ProjectError
from tests.fixtures.publication import station
from tests.unit.test_publication import publish


class EditorTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2] / ".local/tmp"
        root.mkdir(parents=True, exist_ok=True)
        home = self.enterContext(tempfile.TemporaryDirectory(dir=root))
        self.office = self.enterContext(exclusive(Path(home)))
        self.service = Service(self.office)
        self.store = self.office.store
        self.p = publish(self.store, station(self.store))
        self.editor = self.office.issue("editor")
        self.office.grant(self.p.id, "editor", "editor")
        self.reader = self.office.issue("reader")
        self.office.grant(self.p.id, "reader", "reader")

    def request(self, op, **data):
        return self.service.request(self.editor, dict(op=op, project=self.p.id, **data))

    def mutate(self, action, **data):
        cmd = dict(action=action, generation=self.p.generation, reason="Условный проект", **data)
        before = self.request("open")
        result = self.request("plan", **cmd)
        self.assertTrue(result["counts"])
        self.assertEqual(self.request("open"), before)
        saved = self.request("apply", **cmd)
        self.p = self.store.open(self.p.id)
        self.assertEqual(self.p.generation, cmd["generation"] + 1)
        with self.assertRaises(Conflict):
            self.request("apply", **cmd)
        return saved["key"]

    def test_synapse_preflight(self):
        def check():
            return self.request("preflight",generation=self.p.generation)["issues"]
        self.assertEqual(check(),[])
        self.mutate("register",section="element",Id="Plant",FixedValue="P+")
        self.assertIn("Plant"," ".join(check()))
        self.p = publish(self.store,self.p)
        original = self.request("inventory",revision="R1",destination="Synapse")
        self.assertIn("ClassRules",original["description"])
        result = self.request("inventory",revision="R2",destination="Synapse")
        self.assertTrue(result["blocked"])
        self.assertIn("Plant",result["description"])
        for fmt in ("CSV","XLSX"):
            with self.assertRaisesRegex(ValueError,"Plant"):
                self.request("export",revision="R2",destination="Synapse",format=fmt)

    def test_validator_registration_and_policy(self):
        from src.model import policy
        from src.adapters.revisions import transition
        for registry in (policy.DEFAULT, policy.MODULES, policy.VERSIONS):
            self.enterContext(patch.dict(registry))
        def check(model, catalog):
            yield catalog.classes[0].id, "Missing site code"
        self.request("diagnose",generation=self.p.generation)
        policy.register("ext_site","1",check,"error")
        with self.assertRaises(ValueError):
            policy.register("ext_site","1",check)
        self.assertIsNone(self.request("open")["validation"])
        self.mutate("policy",**policy.DEFAULT)
        result = self.request("diagnose",generation=self.p.generation)
        self.assertTrue(any(r["module"]=="ext_site" for r in result["issues"]))
        with self.assertRaisesRegex(ValueError,"Missing site code"):
            transition(self.store,self.p,"review","Engineer","Synthetic")
        self.mutate("policy",**dict(policy.DEFAULT,ext_site="off"))
        result = self.request("diagnose",generation=self.p.generation)
        self.assertFalse(any(r["module"]=="ext_site" for r in result["issues"]))
        self.assertIsNotNone(result["stamp"])
        policy.VERSIONS["ext_site"]="2"
        self.assertIsNone(self.request("open")["validation"])

    def test_policy_and_stamp(self):
        from src.model.policy import DEFAULT
        from src.adapters.revisions import transition
        from src.exchange.package import package
        def run():
            return self.request("diagnose",generation=self.p.generation)
        before = package(self.store,self.p.id,"R1","Synapse")
        stamp = run()["stamp"]
        self.assertEqual(stamp["author"],"editor")
        self.assertEqual(self.request("open")["validation"],stamp)
        self.mutate("policy",**dict(DEFAULT,translation="error",pending="error"))
        self.assertIsNone(self.request("open")["validation"])
        result = run()
        self.assertIsNone(result["stamp"])
        self.assertTrue(any(i["severity"]=="error" for i in result["issues"]))
        with self.assertRaises(ValueError):
            transition(self.store,self.p,"review","Author","Synthetic")
        self.assertEqual(self.store.open(self.p.id),self.p)
        self.mutate("policy",**dict(DEFAULT,translation="off",pending="off"))
        self.assertFalse(any(i["field"] in ("en","state") for i in run()["issues"]))
        self.assertEqual(self.request("open")["state"],"Draft")
        self.mutate("policy",reset="yes")
        self.assertEqual(self.request("open")["policy"],DEFAULT)
        runs = self.request("open")["validationHistory"]
        self.assertEqual(len(runs), 3)
        self.assertEqual(runs[0]["policy"]["translation"], "off")
        self.assertGreater(runs[1]["counts"]["error"], 0)
        self.assertEqual(runs[2]["generation"],stamp["generation"])
        self.assertFalse(runs[2]["private"])
        self.assertIsNone(self.request("open")["validation"])
        self.assertEqual(package(self.store,self.p.id,"R1","Synapse"),before)

    def test_diff_current_and_publications(self):
        def compare(against=""):
            return self.request("editions", generation=self.p.generation, edition="R1", against=against)["rows"]
        self.assertEqual(compare(), [])
        old = self.p
        key = self.mutate("term", group="disciplines", name="Трубопроводы")
        rows = compare()
        self.assertEqual([(item["kind"],item["title"]) for item in rows], [("added","Трубопроводы")])
        self.p = publish(self.store,self.p)
        self.assertEqual(compare("R2"),rows)
        self.mutate("removeTerm", group="disciplines", key=key)
        self.assertEqual(compare(),[])
        self.assertEqual(compare("R2"),rows)
        self.assertEqual(self.request("editions", generation=self.p.generation, edition="R2")["rows"][0]["kind"],
                         "removed")
        with self.assertRaises(Conflict):
            self.request("editions", generation=old.generation, edition="R1")
        with self.assertRaises(ProjectError):
            compare("R3")
        self.office.grant(self.p.id,"reader","none")
        with self.assertRaises(Denied):
            self.service.request(self.reader,dict(op="editions",project=self.p.id,edition="R1",
                                                 generation=self.p.generation))

    def test_resolve_guards(self):
        for op in ("suggest","apply"):
            with self.assertRaises(Denied):
                self.service.request(self.reader,dict(op=op,project=self.p.id,action="resolve"))
        before = self.request("open")
        proposal = dict(code="L",source="Valves",name="valves",values={"A":"Открыт"})
        with patch("src.server.rdl.proposals",return_value={"a":proposal}):
            for selection in ("", "a:L,a:L","a:L,a:WRONG"):
                with self.assertRaises(ValueError):
                    self.request("apply",action="resolve",generation=self.p.generation,
                                 selection=selection,reason="Проверка")
        self.assertEqual(before,self.request("open"))

    @using_language("ru")
    def test_private_model_from_edition(self):
        original = self.p
        for op in ("create","plan","apply"):
            with self.assertRaises(Denied):
                self.service.request(self.reader, dict(op=op, project=original.id))
        copy = self.request("create", name="Новая", code="002", edition="R1")
        self.p = self.store.open(copy["id"])
        self.assertNotEqual(self.p.id, original.id)
        with self.assertRaises(Denied):
            self.service.request(self.reader, dict(op="open", project=self.p.id))
        vertex = self.request("open")
        self.assertEqual(vertex["events"], [])
        self.assertEqual(vertex["state"], "Черновик")
        self.assertEqual(vertex["model"]["basis"]["id"], original.id)
        k, a = next((k,a) for k,a in vertex["attributes"].items() if a["code"]=="UNIT")
        data = dict(key=k, code=a["code"], ru="Установка 5", definition=a["definition"],
                    kind="asciiDigits", length="5", example="01140", layer="project")
        self.mutate("attribute", **data)
        self.assertEqual(self.store.read_standard(original.id).attributes[k].length, "4")
        self.mutate("restore", key=k, layer="project")
        self.assertEqual(self.request("open")["attributes"][k], a)

    @using_language("ru")
    def test_blank_project(self):
        self.p = self.store.open(self.request("create", name="Цех", code="003")["id"])
        tag = self.mutate("class", role="tag", name="Позиция", code="P")
        child = self.mutate("class", role="tag", name="Дочерний", code="X", parent=tag)
        eq = self.mutate("class", role="equipment", name="Машина", code="P")
        relation = self.mutate("connect", tag=tag, equipment=eq)
        self.mutate("disconnect", key=relation)
        stage = self.mutate("term", group="stages", name="FEED")
        discipline = self.mutate("term", group="disciplines", name="Механика")
        source = self.mutate("term", group="sources", name="Лист")
        attr = self.mutate("attribute", code="TYPE", ru="Тип", definition="Код", kind="list",
                           valuesRows='[["001","Первый"],["P+","Второй"]]')
        self.mutate("requirement", obj=tag, attr=attr, stage=stage, discipline=discipline,
                    source=source, state="optional")
        self.mutate("requirement", obj=tag+","+child, attr=attr, stage=stage, state="required")
        self.assertEqual(self.store.read_standard(self.p.id).requirements[
            "/".join((tag,attr,stage))]["state"], "optional")
        block = self.mutate("block", name="Код", attr=attr)
        rule = self.mutate("rule", name="Тег", order=block)
        self.mutate("nominate", obj=tag, rule=rule)
        self.assertEqual(self.request("inspect",obj=child,sample="P+")["verdict"], "Соответствует")
        self.assertNotEqual(self.request("inspect",obj=child,sample="PP")["verdict"], "Соответствует")
        self.mutate("profile", destination="SQL", dialect="Soma-1", limit="300",
                    mappingsRows='[["Classes/'+tag+'","Tag"]]')
        before = self.request("open")
        with self.assertRaises(ValueError):
            self.request("apply", action="delete", group="blocks", key=block,
                         reason="Ошибка", generation=self.p.generation)
        with self.assertRaises(ValueError):
            self.request("apply", action="class", key=tag, code="P", name="Насос", parent=child,
                         reason="Цикл", generation=self.p.generation)
        self.assertEqual(before, self.request("open"))
