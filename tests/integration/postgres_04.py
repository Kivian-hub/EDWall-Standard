"""Run explicitly with python -B -m tests.integration.postgres_04."""

import copy
import re
import unittest

import psycopg
from psycopg import sql

from src.adapters.postgres import PUMP_QUERY, load, read_package, same_rows, setup
from src.exchange.contract import TABLES, PackageError
from tests.fixtures.demo_package import DEMO, EXPECTED, sample
from tests.integration.cluster_04 import isolated_postgres


def prepare(owner):
    setup(owner)
    owner.execute("GRANT USAGE ON SCHEMA soma TO soma_loader")
    owner.execute("GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA soma TO soma_loader")
    owner.execute("GRANT UPDATE (package_id) ON soma.active TO soma_loader")
    owner.execute("GRANT TEMP ON DATABASE soma_04 TO soma_loader")
    # Fail at the last step, only after R2 data is visible inside the writing transaction.
    owner.execute("""
        CREATE FUNCTION soma.reject_switch() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF (SELECT count(*) FROM soma."ClassRules" WHERE package_id = NEW.package_id) = 2
               AND (SELECT count(*) FROM soma."Mappings" WHERE package_id = NEW.package_id) = 5
            THEN
                RAISE EXCEPTION 'stage 04: rejected switch after inserting rules and mappings';
            END IF;
            RETURN NEW;
        END $$
    """)
    owner.execute("""
        CREATE TRIGGER fail_switch AFTER UPDATE ON soma.active
        FOR EACH ROW EXECUTE FUNCTION soma.reject_switch()
    """)


class PostgreSQLAcceptance(unittest.TestCase):
    def check_stored(self, reader, packages):
        expected_id = packages[-1]["Manifest"][0]["package_id"]
        self.assertEqual(reader.execute("SELECT * FROM soma.active").fetchall(),
                         [("DEMO-02", expected_id)])
        self.assertEqual(reader.execute("SELECT count(*) FROM soma.editions").fetchone()[0], len(packages))
        for name in TABLES:
            count = reader.execute(sql.SQL("SELECT count(*) FROM soma.{}").format(
                sql.Identifier(name))).fetchone()[0]
            self.assertEqual(count, sum(len(p[name]) for p in packages), name)
        for p in packages:
            stored = read_package(reader, p["Manifest"][0]["package_id"])
            self.assertTrue(same_rows(stored, p))

    def check_stages(self, reader, revision):
        for stage, label, state, origin in [("FEED", "FEED", "optional", "BASE"),
                                            ("RD", "РД", "required", "PROJECT")]:
            args = ("DEMO-02", revision, "1", "T-PUMP", "tag", stage, "FLOW", "TECH")
            rows = reader.execute(PUMP_QUERY, args).fetchall()
            self.assertEqual(rows, [(label, state, "м³/ч", origin, DEMO["sources"][origin],
                                     "Расчёт процесса", EXPECTED["patterns"][revision]["T-PUMP"],
                                     "python-re", "full", True)])
            print(revision, *rows[0][:4], rows[0][6])

    def check_regex(self, reader):
        rows = reader.execute("""
            SELECT e.revision, cr.class_id, cr.expression, cr.dialect, cr.match_mode, cr.case_sensitive
            FROM soma."ClassRules" cr JOIN soma.editions e USING (package_id)
            WHERE e.project_id = 'DEMO-02' AND cr.role = 'tag'
        """).fetchall()
        self.assertEqual(len(rows), 4)
        for rev, key, pattern, dialect, mode, sensitive in rows:
            self.assertEqual((dialect, mode, sensitive), ("python-re", "full", True))
            self.assertEqual(pattern, EXPECTED["patterns"][rev][key])
            for tag, expected in EXPECTED["tagCases"].items():
                # Use only the trusted DEMO-02 patterns checked against the stage 02 oracle.
                self.assertEqual(re.fullmatch(pattern, tag) is not None, expected == [rev, key], tag)
        print("Python re.fullmatch: 68 comparisons on 4 stored patterns")

    def test_transfer(self):
        with isolated_postgres() as (owner, params):
            prepare(owner)
            with psycopg.connect(**params) as writer, psycopg.connect(**params) as reader:
                details = writer.execute("""
                    SELECT current_database(), current_user, current_setting('server_version'),
                           current_setting('server_encoding'), inet_server_addr()::text, inet_server_port(),
                           current_setting('is_superuser'), has_schema_privilege('soma','CREATE')
                """).fetchone()
                print("PostgreSQL:", *details)
                self.assertEqual(details[:2], ("soma_04", "soma_loader"))
                self.assertTrue(details[2].startswith("17."))
                self.assertEqual(details[3:5], ("UTF8", "127.0.0.1/32"))
                self.assertEqual(details[6:], ("off", False))
                self.assertNotEqual(reader.info.backend_pid, writer.info.backend_pid)
                r1, r2 = sample("R1"), sample("R2")
                self.assertTrue(load(writer, r1))
                self.assertFalse(load(writer, r1))
                self.check_stored(reader, [r1])
                self.check_stages(reader, "R1")
                self.assertEqual(reader.execute("""
                    SELECT c.role, c.id, cr.rule_id
                    FROM soma."Classes" c
                    LEFT JOIN soma."ClassRules" cr ON cr.package_id = c.package_id AND cr.class_id = c.id
                    WHERE c.code = 'PUMP' ORDER BY c.role
                """).fetchall(), [("equipment", "E-PUMP", None), ("tag", "T-PUMP", "RULE-01")])
                self.assertEqual(reader.execute(
                    'SELECT code FROM soma."ListValues" ORDER BY code'
                ).fetchall(), [("001",), ("002",)])

                bad = copy.deepcopy(r2)
                del bad["ClassRules"]
                with self.assertRaisesRegex(PackageError, "missing .*ClassRules"):
                    load(writer, bad)
                with self.assertRaisesRegex(PackageError, "SQL profile required"):
                    load(writer, sample("R2", "Synapse"))
                conflict = copy.deepcopy(r1)
                conflict["Classes"][0]["name"] = "Изменение опубликованной R1"
                with self.assertRaisesRegex(PackageError, "different content"):
                    load(writer, conflict)
                self.check_stored(reader, [r1])

                with self.assertRaisesRegex(psycopg.errors.RaiseException, "rejected switch") as failure:
                    load(writer, r2)
                self.check_stored(reader, [r1])
                self.assertFalse(any(read_package(reader, r2["Manifest"][0]["package_id"]).values()))
                print("SQLSTATE", failure.exception.sqlstate, "after R2 inserts: R2 rows 0, active R1")
                owner.execute("DROP TRIGGER fail_switch ON soma.active")
                self.assertTrue(load(writer, r2))
                self.assertFalse(load(writer, r1))
                self.check_stored(reader, [r1, r2])
                self.check_stages(reader, "R2")
                self.check_stages(reader, "R1")
                self.check_regex(reader)
                print("Active R2. Both revisions verified across", len(TABLES), "tables,",
                      sum(len(rows) for p in (r1, r2) for rows in p.values()), "rows.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
