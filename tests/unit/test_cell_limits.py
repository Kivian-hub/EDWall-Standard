"""Recipient limits apply to complete serialized dictionary IDs from a publication."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.adapters.revisions import events_for, publication
from src.demo import publish
from src.exchange.contract import EDWALL, EDWALL_PROFILE
from src.exchange.files import save
from src.exchange.inspection import native_csv
from src.exchange.package import Package
from src.exchange.reader import read_package
from src.i18n import using_language
from src.model.profiles import value_id
from tests.unit.test_inspection import plant


class TestCellLimits(TestCase):
    def test_long_dictionary_ids_survive_exactly_or_no_file_is_published(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store, uid, _ = plant(root / "project")
            for fmt, limit in (("CSV", 131072), ("XLSX", 32767)):
                for delta in (-1, 0, 1):
                    with self.subTest(format=fmt, delta=delta):
                        target = root / (fmt + str(delta))
                        with store.edit_standard(store.open(uid)) as model:
                            attr = next(key for key, a in model.attributes.items() if a.code == "STATE")
                            prefix = value_id(attr, "00🟢")
                            size = len(prefix.encode("utf-16-le")) // 2 if fmt == "XLSX" else len(prefix)
                            code = "00🟢" + "я" * (limit + delta - size)
                            model.save_attribute(replace(model.attributes[attr], values={code: "Closed"}), attr)
                        issued = publish(store, store.open(uid))
                        snapshot = publication(store, uid, events_for(store, issued)[-1].revision)
                        rows = Package(snapshot, EDWALL_PROFILE, EDWALL).assemble()
                        self.assertEqual(rows["ListValues"][0]["id"], value_id(attr, code))
                        if delta > 0:
                            for language in ("en", "ru"):
                                with using_language(language), self.assertRaisesRegex(ValueError, fmt) as error:
                                    save(rows, target, fmt)
                                self.assertNotIn("ListValues", str(error.exception))
                            if fmt == "CSV":
                                with self.assertRaisesRegex(ValueError, fmt):
                                    native_csv(rows)
                            self.assertFalse(target.exists())
                            self.assertFalse(list(root.glob(".pending-*")))
                        else:
                            save(rows, target, fmt)
                            self.assertEqual(read_package(target), rows)
