"""Check the loss report against publications and the actual serialized profiles."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.exchange.inventory import coverage, transfer_status
from src.exchange.reader import read_package
from src.exchange.viewer import inspect_package
from src.i18n import using_language
from tests.integration.rule_transfer import run


class RuleTransferTest(TestCase):
    @classmethod
    def setUpClass(cls):
        context = TemporaryDirectory()
        cls.addClassCleanup(context.cleanup)
        cls.root = Path(context.name) / "rules"
        run(cls.root)

    def issued(self, key):
        return json.loads((self.root / (key + ".json")).read_bytes())

    def test_critical_policy_is_not_an_automated_pass(self):
        for version in ("1.0.0", "2.0.0"):
            for lang, result in self.issued("Synapse-R3-" + version).items():
                self.assertTrue(result["blocked"])
                self.assertIn("PUMP · FLOW · FEED", result["description"])
                self.assertNotIn("tables", result)
        key = "EDWall-3D-R3-1.1.0"
        for lang, result in self.issued(key).items():
            transfer = result["transfer"]
            self.assertEqual(len(transfer["blockingEvidence"]), 1)
            self.assertFalse(transfer["automaticCoverage"])
            self.assertEqual(transfer["unavailableMasks"], {})
            with using_language(lang):
                for file in (key, key + ".xlsx"):
                    reopened = inspect_package(read_package(self.root / file))
                    self.assertEqual(reopened["transfer"], transfer)
                    for text in (reopened["transferNotes"], result["notes"], result["ruleReport"]):
                        self.assertIn("нельзя подтвердить" if lang == "ru" else "cannot be confirmed", " ".join(text))

    def test_mask_limitation_titles_and_keys_survive_export(self):
        key = "EDWall-3D-R4-1.1.0"
        rows = read_package(self.root / key)
        self.assertEqual(transfer_status(rows), transfer_status(read_package(self.root / (key + ".xlsx"))))
        for lang, result in self.issued(key).items():
            transfer = result["transfer"]
            self.assertFalse(transfer["automaticCoverage"])
            self.assertEqual(transfer["unavailableMasks"],
                             {r["id"]: r["limitation"] for r in rows["ClassRules"] if r["limitation"]})
            self.assertEqual(set(transfer["unavailableMasks"].values()), {"dialect", "length"})
            self.assertEqual(transfer["packageId"], rows["Manifest"][0]["package_id"])
            for name in ("Pump series", "Pump alternative"):
                self.assertIn("PUMP · " + name, "\n".join(result["ruleReport"]))
            self.assertNotRegex("\n".join(result["ruleReport"]), r"Undefined|undetermined|dialect|template/")

    def test_allocation_templates_do_not_count_as_missing_validation(self):
        key = "Synapse-R1-2.0.0"
        for lang, result in self.issued(key).items():
            status = result["transfer"]
            self.assertEqual(len(status["unavailableMasks"]), 1)
            self.assertEqual(status["maskCount"], 8)
            self.assertEqual(status["usableMasks"], 7)
            self.assertFalse(status["automaticCoverage"])
            report = "\n".join(result["ruleReport"])
            self.assertIn("MOTOR · MotorAlternative", report)
            self.assertIn("7 из 8" if lang == "ru" else "7 of 8", "\n".join(result["notes"]))
            self.assertNotIn(" · None", report)
            self.assertNotIn(" · Allocation", report)
            self.assertIn("EDWall-3D", "\n".join(result["notes"]))

    def test_unresolved_requirement_counts_in_both_languages(self):
        from types import SimpleNamespace

        rows = read_package(self.root / "Synapse-R2-1.0.0")
        snapshot = SimpleNamespace(model=SimpleNamespace(definitions={}), catalog=SimpleNamespace(classes=[]))
        for count in (1, 2, 5, 11, 21, 22, 25, 101, 111, 121):
            for index, row in enumerate(rows["Requirements"]):
                row["state"] = "undetermined" if index < count else "required"
            while len(rows["Requirements"]) < count:
                rows["Requirements"].append(dict(rows["Requirements"][0], id=str(len(rows["Requirements"]))))
            for lang in ("ru", "en"):
                with self.subTest(count=count, lang=lang), using_language(lang):
                    text = coverage(rows, snapshot)
                    if lang == "ru":
                        word = "требования" if count in (1, 21, 101, 121) else "требований"
                        self.assertIn(f"Применимость не определена для {count} {word}.", text)
                    else:
                        word = "requirement" if count == 1 else "requirements"
                        self.assertIn(f"Applicability is undecided for {count} {word}.", text)
                    self.assertTrue(any((" из " if lang == "ru" else " of ") in line for line in text))

    def test_unrelated_conditions_are_distinct(self):
        rows = read_package(self.root / "Synapse-R2-1.0.0")
        self.assertTrue(transfer_status(rows)["undecided"])
        rows["Requirements"] = [r for r in rows["Requirements"] if r["state"] != "undetermined"]
        self.assertFalse(transfer_status(rows)["automaticCoverage"])
        rows["DocumentRequirements"] = []
        self.assertTrue(transfer_status(rows)["automaticCoverage"])
