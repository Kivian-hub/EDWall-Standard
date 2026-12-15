import csv
import tempfile
import unittest
from pathlib import Path

from src.adapters.projects import ProjectStore
from src.exchange.contract import TABLES, columns, decode_cell, validate
from src.exchange.files import save
from src.exchange.package import package
from tests.fixtures.publication import station
from tests.unit.test_publication import publish


def read_csv(folder):
    assert {p.name for p in folder.iterdir()} == {k + ".csv" for k in TABLES}
    result = {}
    for name in TABLES:
        with (folder / (name + ".csv")).open(encoding="utf8", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            assert next(rows) == list(columns(name))
            result[name] = [{key: decode_cell(v, t) for (key, t), v in
                             zip(columns(name).items(), row, strict=True)} for row in rows]
    validate(result)
    return result


class CSV(unittest.TestCase):
    def test_save(self):
        root = Path(__file__).resolve().parents[2] / ".local/tmp"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            store = ProjectStore(folder)
            p = station(store)
            with store.edit_standard(p) as m:
                m.profiles["SQL"]["mappings"].clear()
            p = publish(store, store.open(p.id))
            data = package(store, p.id, "R1", "SQL")
            dest = Path(folder) / "Установка"
            with self.assertRaises(InterruptedError):
                def stop(n, name):
                    if n == 10:
                        raise InterruptedError
                save(data, dest, "CSV", stop)
            self.assertFalse(dest.exists())
            self.assertFalse(list(Path(folder).glob(".pending-*")))
            save(data, dest, "CSV")
            with self.assertRaises(FileExistsError):
                save(data, dest, "CSV")
            self.assertEqual(read_csv(dest), data)
            self.assertIn('"Расход, ""А""',
                          (dest / "Attributes.csv").read_text(encoding="utf8"))
            self.assertEqual(len((dest / "Mappings.csv").read_bytes().splitlines()), 1)
