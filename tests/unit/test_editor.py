"""No external library or browser needed for command-level regression."""
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
from src.i18n import using_language

from src.server.access import exclusive, Denied
from src.server.service import Service, Conflict
from src.adapters.projects import ProjectError
from src.demo import station
from src.demo import publish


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

    def test_requirement_preview_checks_authority_and_generation(self):
        model = self.store.read_standard(self.p.id)
        key = next(k for k, v in model.requirements.items() if v["state"] == "required")
        _, attr, stage = key.split("/")
        data = dict(generation=self.p.generation, stage=stage, attr=attr, sample="P-01\tPUMP")
        report = self.request("requirementPreview", **data)
        self.assertEqual(report["rows"][0]["status"], "error")  # Two classes use PUMP.
        self.assertEqual(self.store.open(self.p.id).generation, self.p.generation)
        reviewer = self.office.issue("reviewer")
        self.office.grant(self.p.id, "reviewer", "reviewer")
        with self.assertRaises(Denied):
            self.service.request(reviewer, dict(op="requirementPreview", project=self.p.id, **data))
        data["generation"] -= 1
        with self.assertRaises(Conflict):
            self.request("requirementPreview", **data)

    def test_mask_impact_uses_project_and_class_codes_without_storage_keys(self):
        from src.i18n import using_language
        from tests.unit.test_server import edit
        state = self.request("open")
        keys = [self.p.id, *state["attributes"], *(c["id"] for c in state["catalog"]["classes"])]
        for language, role in (("en", "Functional position"), ("ru", "Функциональная позиция")):
            with using_language(language):
                report = self.service.request(self.editor, dict(op="preview", **edit(state, "New unit")))["impact"]
            for text in (self.p.name, self.p.code, "PUMP", "T-PUMP", role):
                self.assertIn(text, report)
            self.assertIn("Basic format" if language == "en" else "Базовый формат", report)
            self.assertNotIn("Synapse", report)
            for key in keys:
                self.assertNotIn(key, report)
        self.assertEqual(self.store.open(self.p.id), self.p)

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

    def test_published_evidence_has_a_destination_specific_inventory(self):
        from src.exchange.contract import EDWALL, EDWALL_PROFILE
        from src.exchange.package import package
        from src.exchange.viewer import inspect_package
        from src.server.comparison import compare_packages
        model = self.store.read_standard(self.p.id)
        key = next(k for k, entry in model.requirements.items() if entry["state"] == "required")
        obj, attr, stage = key.split("/")
        old = package(self.store, self.p.id, "R1", "Synapse")
        edit = dict(obj=obj, attr=attr, stage=stage, state="required", evidence="certificate",
                    criticality="blocking")
        with self.assertRaises(Denied):
            self.service.request(self.reader, dict(op="apply", action="requirement", project=self.p.id,
                                                   generation=self.p.generation, reason="Invalid", **edit))
        self.mutate("requirement", **edit)
        self.p = publish(self.store, self.p)
        self.assertEqual(package(self.store, self.p.id, "R1", "Synapse"), old)
        for lang, word in (("en", "Certificate"), ("ru", "Сертификат")):
            with using_language(lang):
                for version in ("1.0.0", "2.0.0"):
                    args = dict(destination="Synapse", schemaVersion=version, revision="R2")
                    result = self.request("inventory", **args)
                    self.assertTrue(result["blocked"])
                    self.assertIn(word, result["description"])
                    self.assertNotIn("tables", result)
                    for fmt in ("CSV", "XLSX"):
                        with self.assertRaisesRegex(ValueError, word):
                            self.request("export", **args, format=fmt)
                    with self.assertRaisesRegex(ValueError, word):
                        package(self.store, self.p.id, "R2", "Synapse", version)
                result = self.request("inventory", destination=EDWALL_PROFILE, schemaVersion=EDWALL, revision="R2")
                self.assertEqual(len(result["tables"]), 23)
                notes = "\n".join(result["notes"])
                for expected in (word, "PUMP", "FLOW", model.stages[stage]):
                    self.assertIn(expected, notes)
                for hidden in ("evidencePolicy", "dataSheet", "blocking ·", obj, attr):
                    self.assertNotIn(hidden, notes)
                a, b = (package(self.store, self.p.id, rev, EDWALL_PROFILE, EDWALL) for rev in ("R1", "R2"))
                item, = inspect_package(b)["policies"]
                self.assertIn(word, item["value"])
                self.assertIn("PUMP · FLOW", item["title"])
                self.assertEqual(inspect_package(a)["policies"], [])
                self.assertEqual(compare_packages(b, b)["rows"], [])
                for left, right, flag in ((a, b, "added"), (b, a, "removed")):
                    delta, = (r for r in compare_packages(left, right)["rows"] if r["group"] == "evidencePolicy")
                    self.assertEqual(delta["flags"], [flag])
                    self.assertEqual(delta["title"], item["title"])
                    self.assertIn(word, delta["fields"][0]["after" if flag == "added" else "before"])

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

    def test_names_follow_stable_keys_through_intermediate_releases(self):
        from src.server.editor import compare_contents, contents
        store = self.store
        project = self.p
        model = store.read_standard(project.id)
        catalog = store.read_classes(project.id)
        original = contents(model, catalog)
        reordered = {g: dict(reversed(list(items.items()))) for g, items in original.items()}
        self.assertEqual(compare_contents(original, reordered)["rows"], [])
        key = next(iter(model.stages))
        first = model.stages[key]
        for label in ("Temporary stage title", first):
            with store.edit_standard(project) as m:
                m.stages[key] = label
            project = publish(store, store.open(project.id))
        def compare(a, b):
            return self.request("editions", generation=project.generation, edition=a, against=b)
        report = compare("R1", "R3")
        self.assertEqual(report["rows"], [])
        self.assertEqual([(row["key"], row["origin"], row["target"], row["before"], row["after"])
                          for row in report["renames"]], [
                              (key, "R1", "R2", first, "Temporary stage title"),
                              (key, "R2", "R3", "Temporary stage title", first)])
        self.assertEqual([row["origin"] for row in compare("R3", "R1")["renames"]], ["R3", "R2"])
        self.assertEqual(compare("R2", "R2")["renames"], [])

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
