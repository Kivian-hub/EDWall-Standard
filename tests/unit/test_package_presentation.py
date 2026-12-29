"""The file reader explains a rejection without modifying exchange keys or values."""
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.adapters.projects import ProjectStore
from src.demo import sample_plant
from src.exchange.contract import EDWALL, EDWALL_PROFILE, EXTENDED, VERSION, PackageError, specification
from src.exchange.files import save
from src.exchange.package import package
from src.exchange.presentation import FIELDS, describe_changes
from src.exchange.reader import read_package
from src.exchange.viewer import inspect_package, read_upload
from src.i18n import using_language
from src.server.comparison import compare_packages


class PackagePresentationTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.store = ProjectStore(self.directory / "projects")
        self.project = sample_plant(self.store)

    def publication(self, revision):
        return package(self.store, self.project.id, revision, EDWALL_PROFILE, EDWALL)

    def test_dictionary_sources_use_class_codes_instead_of_internal_keys(self):
        from src.exchange.inventory import dictionary_titles
        from src.exchange.presentation import Reading

        rows = self.publication("R2")
        left, right = rows["Relations"][0]["from_id"], rows["Relations"][0]["to_id"]
        classes = {r["id"]: r for r in rows["Classes"]}
        for i, record in enumerate((classes[left], classes[right], rows["Relations"][0]), 1):
            name, layer = "CFIHOS · " + str(i) * 32, str(i) * 64
            rows["Sources"].append(dict(id=layer, name=name, version="2.0.0"))
            rows["Layers"].append(dict(id=layer, name=name, source_id=layer))
            record["layer_id"] = layer
        copy = "copy-" + "c" * 32
        rows["Sources"].append(dict(id=copy, name="CFIHOS · " + "c" * 32))
        rows["Overrides"].append(dict(base_layer_id=copy, target_table="Attributes", field="format",
                                      old_value=json.dumps({"code": "CFIHOS-40000523"})))
        saved = json.dumps(rows)
        for language, role in (("en", "Functional position"), ("ru", "Функциональная позиция")):
            with using_language(language):
                names = dictionary_titles(rows)
                self.assertEqual(names[copy], "CFIHOS · CFIHOS-40000523")
                self.assertEqual(names["3" * 64], f"CFIHOS · {classes[left]['code']} → {classes[right]['code']}")
                view = Reading(rows)
                for table in ("Sources", "Layers"):
                    title = view.title(table, "1" * 64)
                    self.assertIn(role, title)
                    self.assertIn(classes[left]["code"], title)
                    self.assertNotIn("1" * 32, title)
                self.assertEqual(json.dumps(rows), saved)

    def test_file_chooser_instructions_follow_each_exchange_schema(self):
        from tools.build_portable import localized_interface

        for lang, choose, count, suffix in (
                ("en", "Choose files", "Files selected", ("CSV files", "CSV files", "CSV files")),
                ("ru", "Выбрать файлы", "Выбрано файлов", ("файла CSV", "файла CSV", "файлов CSV"))):
            with self.subTest(lang=lang):
                html = localized_interface(lang)
                self.assertNotIn("One workbook Excel", html)
                self.assertIn(f"packageInput('fileInput','{choose}')", html)
                self.assertIn(f'{count} · 0</output>', html)
                self.assertIn('aria-live="polite"', html)
                for version, plural in zip((VERSION, EDWALL, EXTENDED), suffix, strict=True):
                    length = len(specification(version)["tables"])
                    self.assertIn(f"<li>{version} · {length} {plural}</li>", html)

    def test_reader_keeps_identifiers_and_explains_rejected_data(self):
        data = self.publication("R2")
        folder = save(data, self.directory / "csv", "CSV")
        source = folder / "Classes.csv"
        text = source.read_text(encoding="utf-8")
        self.assertIn("PUMP", text)
        source.write_text(text.replace("PUMP", "PUMP-NEW", 1), encoding="utf-8")
        files = json.dumps([dict(name=p.name, data=base64.b64encode(p.read_bytes()).decode("ascii"))
                            for p in folder.iterdir()])
        with self.assertRaisesRegex(PackageError, "package_id"):
            read_package(folder)
        for lang, hint in (("en", "original files"), ("ru", "исходные файлы")):
            with using_language(lang), self.assertRaisesRegex(ValueError, hint) as error:
                read_upload(files, self.directory)
            self.assertNotIn("package_id", str(error.exception))

    def test_labels_backlinks_and_differences_do_not_replace_machine_data(self):
        for version in (VERSION, EXTENDED, EDWALL):
            for spec in specification(version)["tables"].values():
                self.assertFalse(set(spec["columns"]) - FIELDS.keys())
        a, b = self.publication("R1"), self.publication("R2")
        saved = json.dumps([a, b])
        for lang, title in (("en", "Class"), ("ru", "Класс")):
            with using_language(lang):
                result = inspect_package(b)
                self.assertEqual(result["columns"]["class_id"], title)
                self.assertEqual(result["tables"], b)
                for row, display in zip(b["Classes"], result["display"]["Classes"], strict=True):
                    self.assertIn(row["code"], display["id"])
                    self.assertNotIn(row["id"], display["id"])
                links = result["display"]["Requirements"]
                self.assertTrue(any("PUMP" in label["class_id"] for label in links))
                diff = describe_changes(compare_packages(a, b), a, b)
                self.assertTrue(diff["rows"])
                for item in diff["rows"]:
                    self.assertIn("label", item)
                    for field in item["fields"]:
                        self.assertIn("label", field)
                        self.assertIn("afterLabel", field)
                self.assertEqual(json.dumps([a, b]), saved)
