"""Synthetic source library. No CFIHOS files required."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.adapters import cfihos
from tests.unit.test_cfihos import fixture

ROOT = Path(__file__).resolve().parents[2]


class LibraryTests(unittest.TestCase):
    def setUp(self):
        parent = ROOT / ".local/qa/09"
        parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name) / "base.sqlite"
        fields = [["code", "code", "identifier"], ["name", "name", None],
                  ["flag", "yes_no", None], ["status", "status", None]]
        self.profile = {
            "files": {"C-ST-001": {"version": "test", "sha256": "a" * 64}},
            "tables": {name: {"fields": fields, "range": "A1:D2", "entity": name,
                              "rows": 1, "terminated": int(name == "equipment")}
                       for name in ("tag", "equipment", "pair")},
        }
        self.rules = {"tag": {"key": "A"}, "equipment": {"key": "A"},
                      "pair": {"key": "AB", "links": [
                          {"from": "A", "target": "tag", "to": "A"},
                          {"from": "B", "target": "equipment", "to": "A"}]}}
        self.rows = {"tag": [(2, ("001", "Позиция", "Yes", "STANDARD"))],
                     "equipment": [(2, ("001", "Агрегат", "no", "TERMINATED"))],
                     "pair": [(2, ("001", "001", None, "STANDARD"))]}

    def publish(self):
        from src.adapters.library import publish
        return publish(self.target, self.profile, self.rules, self.rows)

    def test_physical_row_and_leading_zero_survive_preflight(self):
        profile = {"files": {"C-ST-001": {"version": "2.0.0"}},
                   "tables": {"demo": {"table": "Roles", "range": "B1:C4", "rows": 1,
                                       "terminated": 1, "fields": [["code"], ["status"]]}}}
        data = {}
        cfihos.inspect_workbook(fixture(), profile, data)
        self.assertEqual(data, {"demo": [(2, ("001", "TERMINATED"))]})

    def test_same_code_preserves_roles_values_and_two_real_links(self):
        self.assertTrue(self.publish())
        with closing(sqlite3.connect(self.target)) as db:
            rows = db.execute("SELECT sheet,uid,status,raw,typed FROM record ORDER BY sheet").fetchall()
            self.assertEqual(len({r[1] for r in rows}), 3)
            self.assertEqual(rows[0][2], "TERMINATED")
            self.assertEqual(json.loads(rows[0][3]), ["001", "Агрегат", "no", "TERMINATED"])
            self.assertIs(json.loads(rows[0][4])[2], False)
            self.assertIsNone(json.loads(rows[1][4])[2])
            self.assertIs(json.loads(rows[2][4])[2], True)
            self.assertEqual(db.execute("""SELECT s.sheet,t.sheet FROM link l
                JOIN record s ON s.uid=l.src JOIN record t ON t.uid=l.dst ORDER BY t.sheet""").fetchall(),
                [("pair", "equipment"), ("pair", "tag")])

    def test_no_automatic_link_by_case_or_to_absent_code(self):
        self.rows["tag"] = [(2, ("PUMP", "X", None, "STANDARD"))]
        self.rows["pair"] = [(2, ("pump", "absent", None, "STANDARD"))]
        self.publish()
        with closing(sqlite3.connect(self.target)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM link").fetchone()[0], 0)
            self.assertCountEqual(db.execute("SELECT kind FROM issue").fetchall(), [("candidate",), ("missing",)])

    def test_reimport_preserves_file_and_refuses_another_snapshot(self):
        self.publish()
        original = self.target.read_bytes()
        stamp = self.target.stat().st_mtime_ns
        self.assertFalse(self.publish())
        self.assertEqual(stamp, self.target.stat().st_mtime_ns)
        self.rows["tag"] = [(2, ("001", "Изменено", "yes", "STANDARD"))]
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.target.read_bytes(), original)

    def test_duplicate_natural_key_rolls_back_and_can_retry(self):
        self.rows["tag"].append((3, ("001", "Другая позиция", None, "STANDARD")))
        self.profile["tables"]["tag"]["rows"] = 2
        with self.assertRaisesRegex(ValueError, "tag.*001"):
            self.publish()
        self.assertFalse(list(self.target.parent.iterdir()))
        self.rows["tag"].pop()
        self.profile["tables"]["tag"]["rows"] = 1
        self.assertTrue(self.publish())

    def test_pair_must_exist_together_in_context(self):
        self.rules["pair"]["checks"] = [{"from": "AB", "targets": [{"sheet": "tag", "columns": "AB"}]}]
        self.publish()
        with closing(sqlite3.connect(self.target)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM link").fetchone(), (2,))
            self.assertEqual(db.execute("SELECT sheet,source_row,kind FROM diagnostics").fetchall(),
                             [("pair", 2, "unconfirmed_pair")])

    def test_unknown_flag_does_not_publish_partial_file(self):
        self.rows["tag"] = [(2, ("001", "Имя", "maybe", "STANDARD"))]
        with self.assertRaisesRegex(ValueError, "tag!2"):
            self.publish()
        self.assertFalse(self.target.exists())

    def test_ambiguous_name_is_not_arbitrarily_selected(self):
        self.rows["equipment"].append((3, ("002", "Агрегат", None, "STANDARD")))
        self.profile["tables"]["equipment"]["rows"] = 2
        self.rules["pair"]["links"][1]["to"] = "B"
        self.rows["pair"] = [(2, ("001", "Агрегат", None, "STANDARD"))]
        self.publish()
        with closing(sqlite3.connect(self.target)) as db:
            self.assertEqual(db.execute("SELECT kind,candidate FROM issue").fetchall(), [("ambiguous", None)])
            self.assertEqual(db.execute("SELECT count(*) FROM link").fetchone(), (1,))

    def test_sql_changes_are_denied_even_on_direct_connection(self):
        self.publish()
        from src.adapters.library import open_library
        with open_library(self.target) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DROP TABLE record")
        with closing(sqlite3.connect(self.target)) as db:
            for command in ("UPDATE record SET status='TERMINATED'", "DELETE FROM link",
                            "INSERT INTO record SELECT * FROM record LIMIT 1"):
                with self.subTest(command=command), self.assertRaisesRegex(sqlite3.IntegrityError, "read-only"):
                    db.execute(command)


class KeyPlanTests(unittest.TestCase):
    def test_every_source_sheet_and_reference_has_a_valid_projection(self):
        from src.adapters.library import KEYS
        from src.model.rdl import positions
        specs = json.loads(cfihos.PROFILE.read_text(encoding="utf8"))["tables"]
        rules = json.loads(KEYS.read_text(encoding="utf8"))
        self.assertEqual(set(rules), set(specs))
        for sheet, rule in rules.items():
            with self.subTest(sheet=sheet):
                positions(specs[sheet], rule["key"])
                if "alternate" in rule:
                    positions(specs[sheet], rule["alternate"])
                fields = set()
                for ref in rule.get("links", []):
                    self.assertNotIn(ref["from"], fields)
                    fields.add(ref["from"])
                    source = positions(specs[sheet], ref["from"])
                    target = specs[ref["target"]]
                    self.assertEqual(len(source), len(positions(target, ref["to"])))
                    for letter in ref.get("where", {}):
                        positions(target, letter)
                for check in rule.get("checks", []):
                    self.assertEqual(len(positions(specs[sheet], check["from"])), 2)
                    for target in check["targets"]:
                        self.assertEqual(len(positions(specs[target["sheet"]], target["columns"])), 2)
