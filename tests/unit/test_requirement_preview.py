"""Synthetic requirement previews never alter the project or user decisions."""
from unittest import TestCase

from src.model.classes import ClassCatalog, ClassRecord, Origin
from src.model.requirement_preview import preview
from src.model.standard import Attribute, Standard


class RequirementPreview(TestCase):
    def setUp(self):
        self.model = Standard(stages={"s": "FEED", "d": "Detailed design"},
                              sources={"ds": "Data sheet"}, disciplines={"mech": "Mechanical"})
        self.attr = self.model.save_attribute(Attribute(
            "L", "Length", "Length", kind="decimal", unit="м", quantity="Длина", low="1", high="5"))
        self.model.assign(self.attr, "s", "mech", "ds")
        self.classes = tuple(ClassRecord(str(i), "tag", f"C{i}", f"Class {i}", Origin("TEST", "1", str(i)))
                             for i in range(20))
        self.catalog = ClassCatalog(self.classes, parents=(("3", "0"),))
        for i in range(20):
            state = ("required", "optional", "notApplicable", "undetermined")[i % 4]
            self.model.decide(f"{i}/{self.attr}/s", state, "Synthetic decision")

    def sample(self, text, stage="s"):
        before = self.model.encode()
        result = preview(self.model, self.catalog, self.attr, stage, text)
        self.assertEqual(before, self.model.encode())
        return result

    def test_twenty_conditions_and_distinct_outcomes(self):
        data = "\n".join(f"P-{i}\tC{i}" for i in range(20))
        report = self.sample(data)
        self.assertEqual(report["applicable"], ["P-0", "P-1", "P-4", "P-5", "P-8", "P-9",
                                                "P-12", "P-13", "P-16", "P-17"])
        self.assertEqual([r["status"] for r in report["rows"]],
                         ["missing", "optionalEmpty", "excluded", "unknown"] * 5)
        self.assertEqual(report["source"], "Data sheet")
        self.assertEqual(report["rows"][0]["criticality"], "blocking")
        self.assertEqual(report["rows"][1]["criticality"], "advisory")
        self.assertEqual(report["evidence"], "decimal")
        self.assertEqual(set(report["units"]), {"м", "мм"})
        self.assertEqual(self.sample(data, "d")["applicable"], [])
        self.assertEqual(self.sample("")["rows"], [])
        self.assertEqual(self.sample("P-1\t???")["rows"][0]["status"], "error")

    def test_units_bounds_and_occurrences(self):
        text = ("a\tC0\t1000\tмм\nb\tC0\t999\tмм\nc\tC0\t2\tkg\nd\tC0\t2\tм\n"
                "d\tC0\t3\tм\ne\tC0\tNaN\tм\nf\tC0\t4\tg\ng\tC0\t4,2\tм")
        rows = self.sample(text)["rows"]
        self.assertEqual([r["status"] for r in rows],
                         ["checked", "invalid", "invalid", "invalid", "invalid", "invalid", "checked"])
        self.assertNotRegex(rows[4]["detail"], r"[A-Z]+_[A-Z]+")
        self.model.definitions["property/0/" + self.attr] = dict(
            type="Decimal", minimum="2", maximum="3", validation="", constraint="", size="")
        rows = self.sample(text)["rows"]
        self.assertEqual((rows[0]["status"], rows[3]["status"]), ("invalid", "checked"))

    def test_closest_rule_wins_and_invalid_inputs_are_rejected(self):
        self.model.basis["propagate"] = True
        self.assertEqual(self.sample("a\tC3")["rows"][0]["status"], "unknown")
        del self.model.requirements[f"3/{self.attr}/s"]
        inherited = self.sample("a\tC3")["rows"][0]
        self.assertEqual((inherited["owner"], inherited["status"]), ("0", "missing"))
        for text in ("a\tC0\na\tC1", "a", "a\t", "a\tC0\n" * 201, "x" * 32769):
            with self.assertRaises(ValueError):
                self.sample(text)
        duplicate = ClassRecord("other", "equipment", "C0", "Other", Origin("TEST", "1", "other"))
        self.catalog = ClassCatalog(self.classes + (duplicate,))
        self.assertEqual(self.sample("a\tC0")["rows"][0]["status"], "error")

    def test_fixed_class_code_requires_explicit_binding(self):
        self.model.attributes[self.attr] = Attribute("TYPE", "Type", "Tag code", kind="fixedByClass")
        self.assertEqual(self.sample("a\tC0\tP")["rows"][0]["status"], "error")
        self.model.bind("0", self.attr, ["P"])
        rows = self.sample("a\tC0\tP\nb\tC0\tV")["rows"]
        self.assertEqual([r["status"] for r in rows], ["checked", "invalid"])

    def test_policy_belongs_to_the_cell_and_does_not_certify_sample_values(self):
        self.model.basis["propagate"] = True
        parent, child, neighbour = (f"{n}/{self.attr}/s" for n in ("0", "3", "1"))
        del self.model.requirements[child]
        self.model.decide(parent, "required", "Supplier", evidence="certificate", criticality="")
        self.model.decide(neighbour, "optional", "Field reading", evidence="register", criticality="blocking")
        self.model = Standard.decode(self.model.encode())
        result = self.sample("A\tC0\t1000\tмм\nB\tC1\nC\tC3\t1\tм")
        self.assertEqual(result["valueKind"], "decimal")
        self.assertEqual([(r["status"], r["evidence"], r["criticality"]) for r in result["rows"]],
                         [("checked", "certificate", "blocking"), ("optionalEmpty", "register", "blocking"),
                          ("checked", "certificate", "blocking")])
        self.assertEqual(result["rows"][2]["owner"], "0")
        with self.assertRaises(ValueError):
            self.model.preview([child], "notApplicable", "Bulk", catalog=self.catalog)
        self.model.decide(child, "optional", "Bulk", local=False, catalog=self.catalog)
        self.assertEqual(self.model.requirements[child]["evidencePolicy"],
                         self.model.requirements[parent]["evidencePolicy"])
        self.model.decide(child, "optional", "Exception", evidence="dataSheet", criticality="advisory")
        self.model.decide(child, "optional", "Edited text")
        self.assertEqual(self.sample("C\tC3")["rows"][0]["evidence"], "dataSheet")
        self.model.decide(child, "optional", "Clear", evidence="", criticality="")
        self.assertEqual(self.sample("C\tC3")["rows"][0]["evidence"], "")
        self.assertNotIn("evidencePolicy", self.model.requirements[child])
        self.assertEqual(self.sample("A\tC0")["rows"][0]["evidence"], "certificate")
        self.assertNotIn("evidence", self.sample("A\tC0", "d")["rows"][0])

    def test_unsafe_policy_changes_leave_the_previous_decision_untouched(self):
        key = f"0/{self.attr}/s"
        self.model.decide(key, "required", "Supplier", evidence="certificate", criticality="blocking")
        original = self.model.encode()
        for state, evidence, criticality in (
                ("required", "certificate", "advisory"), ("optional", "decimal", "blocking"),
                ("optional", "register", "unsafe"), ("optional", "", "advisory"),
                ("undetermined", "register", "blocking"), ("notApplicable", None, None)):
            with self.assertRaises(ValueError):
                self.model.decide(key, state, "Invalid", evidence=evidence, criticality=criticality)
            self.assertEqual(original, self.model.encode())
        with self.assertRaises(ValueError):
            self.model.preview([key], "notApplicable", "Bulk", True)
        with self.assertRaises(ValueError):
            Standard.decode(original.replace('"certificate"', '"unsafe"'))
