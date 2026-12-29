"""Issue a real published Standard snapshot for the offline integration test."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.adapters.projects import ProjectStore
from src.demo import publish
from src.exchange.inspection import compare_rules, inspection_package, preview_policy
from src.model.profiles import settings
from src.model.standard import Attribute


def plant(folder):
    store = ProjectStore(folder)
    project = store.create("Synthetic inspection", "LAB")
    tags = ["P-001", "M-102", "V-003"]
    with store.edit_classes(project) as editor:
        classes = [editor.create("equipment", name, name).id for name in ("Pump", "Motor", "Valve")]
    assets = [dict(objectId="EQ-" + str(n), classId=key, site="North", position=tag, instance="SN-00" + str(n),
                   sourceCode=tag, aliases=["old-" + tag], revision="A1")
              for n, (key, tag) in enumerate(zip(classes, tags), 1)]
    with store.edit_standard(store.open(project.id)) as m:
        m.profiles["Synapse"] = settings({}, "ECMAScript", 2048)
        stage = m.add_term("stages", "Delivery")
        src = m.add_term("sources", "Supplier")
        owner = m.add_term("disciplines", "Mechanical")
        fields = [Attribute("FLOW", "Flow", "Flow rate", kind="decimal", quantity="Расход",
                            unit="м³/ч", low="1", high="100"),
                  Attribute("POWER", "Power", "Rated power", kind="decimal", quantity="Project · Power",
                            unit="kW", low="1", high="90"),
                  Attribute("STATE", "State", "Normal position", kind="list", values={"NC": "Closed", "NO": "Open"})]
        policies = {}
        for obj, attr in zip(classes, fields):
            field = m.save_attribute(attr)
            m.assign(field, stage, owner, src)
            key = "/".join((obj, field, stage))
            m.decide(key, "required", "Contract", author="Engineer")
            policies[key] = dict(criticality="blocking", evidence="dataSheet")
    publish(store, store.open(project.id))
    args = dict(scope="Station", stage=stage, organization="EPC", assets=assets, policies=policies,
                geometry=dict.fromkeys(classes, "required"), created_at="2026-12-27T09:00:00Z", package_id="STD-01")
    return store, project.id, args


class InspectionTest(TestCase):
    def test_external_policy_cannot_replace_a_published_evidence_requirement(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            key = next(iter(args["policies"]))
            with store.edit_standard(store.open(uid)) as model:
                model.decide(key, "required", "Supplier", evidence="certificate", criticality="blocking")
            publish(store, store.open(uid))
            with self.assertRaisesRegex(ValueError, "published evidence"):
                inspection_package(store, uid, "R2", **args)
            original = inspection_package(store, uid, "R1", **args)[-1]
            args["policies"][key]["evidence"] = "certificate"
            updated = inspection_package(store, uid, "R2", **args)[-1]
            diff = compare_rules(original, updated)
            self.assertEqual(len(diff), 1)
            self.assertEqual(diff[0]["after"]["evidence"], "certificate")
            self.assertEqual(diff[0]["affected"], ["EQ-1"])

    def test_twenty_rules_have_exact_preview_before_import(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            with store.edit_standard(store.open(uid)) as model:
                owner, source = next(iter(model.disciplines)), next(iter(model.sources))
                for i in range(17):
                    field = model.save_attribute(Attribute(f"EXTRA{i}", f"Label {i}", f"Note {i}", kind="text"))
                    model.assign(field,args["stage"],owner,source)
                    key = "/".join((args["assets"][i % 3]["classId"], field, args["stage"]))
                    state = ("required","optional","notApplicable")[i % 3]
                    model.decide(key, state, "Selection", author="Engineer")
                    args["policies"][key] = dict(criticality="blocking",evidence="certificate")
            publish(store,store.open(uid))
            policy = inspection_package(store,uid,"R2",**args)[-1]
            view = preview_policy(policy)
            self.assertTrue(view["covered"])
            self.assertEqual(len(view["rules"]),20)
            self.assertEqual(sum(row["status"] == "excluded" for row in view["rules"]),5)
            for row in view["rules"]:
                self.assertEqual(row["objects"], [next(a["objectId"] for a in args["assets"]
                    if a["classId"] == row["ruleId"].split("/")[0])])
            changed = json.loads(policy)
            changed["assets"].pop()
            changed["rules"][0]["losses"].append("extended-constraint")
            altered = preview_policy(json.dumps(changed))
            self.assertFalse(altered["covered"])
            self.assertTrue({"empty","unsupported"} <= {row["status"] for row in altered["rules"]})

    def test_real_publication_rules_are_repeatable(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            first = inspection_package(store, uid, "R1", **args)
            self.assertEqual(first, inspection_package(store, uid, "R1", **args))
            policy = json.loads(first[-1])
            self.assertEqual(len(policy["rules"]), 3)
            self.assertFalse(any(r["losses"] for r in policy["rules"]))
            policy["rules"].reverse()
            self.assertEqual(compare_rules(first[-1], json.dumps(policy)), [])
            with store.edit_standard(store.open(uid)) as model:
                key = next(key for key, attr in model.attributes.items() if attr.code == "POWER")
                model.save_attribute(replace(model.attributes[key], high="89"), key)
            publish(store, store.open(uid))
            second = inspection_package(store, uid, "R2", **args)
            self.assertEqual(first, inspection_package(store, uid, "R1", **args))
            diff = compare_rules(first[-1], second[-1])
            self.assertEqual(len(diff), 1)
            self.assertEqual(diff[0]["affected"], ["EQ-2"])
            self.assertEqual(diff[0]["after"]["high"], "89")

    def test_cannot_downgrade_or_omit(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            policy = args["policies"]
            first = next(iter(policy))
            policy[first]["criticality"] = "advisory"
            with self.assertRaisesRegex(ValueError, "criticality"):
                inspection_package(store, uid, "R1", **args)
            del policy[first]
            with self.assertRaisesRegex(ValueError, "explicit policy"):
                inspection_package(store, uid, "R1", **args)

    def test_same_position_on_two_sites_and_replacement_require_separate_review(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            motor = args["assets"][1]
            args["assets"].append(dict(motor, objectId="EQ-02", site="South"))
            original = inspection_package(store, uid, "R1", **args)[2]
            args["assets"].reverse()
            self.assertEqual(original, inspection_package(store, uid, "R1", **args)[2])
            for field, value in (("instance", "SN-200"), ("site", " North "), ("revision", "A2"),
                                 ("position", "M-0102"), ("sourceCode", "m-102"), ("aliases", ["M-ES"])):
                with self.subTest(field=field):
                    previous = motor[field]
                    motor[field] = value
                    replacement = inspection_package(store, uid, "R1", **args)[2]
                    motor[field] = previous
                    diff = compare_rules(original, replacement)
                    self.assertEqual(len(diff), 1)
                    self.assertEqual(diff[0]["affected"], ["EQ-2"])
                    change, = diff[0]["assetChanges"]
                    self.assertEqual(change["before"][field], previous)
                    self.assertEqual(change["after"][field], value)
            self.assertEqual(original, inspection_package(store, uid, "R1", **args)[2])

    def test_exact_identity_and_recipient_capacity(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            asset = args["assets"][0]
            for length in (95, 96):
                asset["objectId"] = "0" * length
                policy = inspection_package(store, uid, "R1", **args)[2]
                self.assertEqual(json.loads(policy)["assets"][0], asset)
            for value in ("0" * 97, "А-1", "ID ", "ID/", ""):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    asset["objectId"] = value
                    inspection_package(store, uid, "R1", **args)
            asset["objectId"] = "EQ-1"
            for value in (" ", "A\0B"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    asset["instance"] = value
                    inspection_package(store, uid, "R1", **args)
            asset["instance"] = "012"
            asset["aliases"] = ["C" * (2 * 1024 * 1024)]
            with self.assertRaises(ValueError):
                inspection_package(store, uid, "R1", **args)

    def test_different_dictionaries_preserve_matching_codes_and_meanings(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            with store.edit_standard(store.open(uid)) as model:
                field = model.save_attribute(Attribute("TYPE", "Type", "Model", kind="list",
                                                      values={"NC": "New casing", "A": "Other"}))
                model.assign(field, args["stage"], next(iter(model.disciplines)), next(iter(model.sources)))
                key = "/".join((args["assets"][2]["classId"], field, args["stage"]))
                model.decide(key, "required", "Test", author="Engineer")
                args["policies"][key] = dict(evidence="certificate", criticality="blocking")
            publish(store, store.open(uid))
            rows = json.loads(inspection_package(store, uid, "R2", **args)[2])["rules"]
            codes = {r["propertyId"]: r["codes"] for r in rows if r["codes"]}
            self.assertEqual(codes.pop(field), ["A", "NC"])
            self.assertEqual(list(codes.values()), [["NC", "NO"]])

    def test_inspection_budget_counts_class_matches_before_evaluating_applicability(self):
        with TemporaryDirectory() as folder:
            store, uid, args = plant(Path(folder))
            pump, motor, valve = args["assets"]
            with store.edit_standard(store.open(uid)) as model:
                source = next(iter(model.sources))
                owner = next(iter(model.disciplines))
                for n in range(6):
                    attr = model.save_attribute(Attribute(f"N{n}", f"Note {n}", "Details"))
                    model.assign(attr, args["stage"], owner, source)
                    key = "/".join(((motor if n == 5 else pump)["classId"], attr, args["stage"]))
                    model.decide(key, "optional" if n % 2 else "notApplicable", "Scope")
                    args["policies"][key] = dict(criticality="advisory", evidence="register")
            publish(store, store.open(uid))
            args["assets"] = [dict(pump, objectId=f"P-{n}") for n in range(1666)] + [motor, valve]
            for total in (9999, 10000):
                raw = inspection_package(store, uid, "R2", **args)[2]
                self.assertEqual(sum(len(r["objects"]) for r in preview_policy(raw)["rules"]), total)
                args["assets"].append(dict(valve, objectId=f"V-{total}"))
            with self.assertRaisesRegex(ValueError, "10000"):
                inspection_package(store, uid, "R2", **args)
