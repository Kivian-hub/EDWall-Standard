"""Two separate PostgreSQL receivers. No existing database connections."""
from pathlib import Path
import re
import tempfile

import psycopg

from src.adapters.postgres import load, read_package, setup, same_rows, STANDARD_QUERY
from src.exchange.contract import PackageError
from src.exchange.reader import read_package as read_files
from tests.integration.cluster_04 import isolated_postgres
from tests.integration.exchange import ROOT, generate


def receiver(out, project, expected, ext):
    observed = {}
    with isolated_postgres() as (owner, params):
        setup(owner)
        owner.execute("GRANT USAGE ON SCHEMA soma TO soma_loader")
        owner.execute("GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA soma TO soma_loader")
        owner.execute("GRANT UPDATE (package_id) ON soma.active TO soma_loader")
        with psycopg.connect(**params) as loader, psycopg.connect(**params) as db:
            print(db.info.server_version, db.info.port, ext or ".csv")
            for rev in ("R1", "R2"):
                path = out / ("SQL-" + rev + ext)
                data = read_files(path)
                if rev == "R2":
                    from tests.integration.rejections import damage
                    for name, table, bad in damage(out, "SQL", ext):
                        try:
                            load(loader, read_files(bad))
                        except PackageError as exc:
                            assert table in str(exc), exc
                            print(name, exc)
                        else:
                            raise AssertionError(name)
                        assert db.execute("SELECT package_id FROM soma.active").fetchall() == [(key,)]
                        assert same_rows(read_package(db, key), observed["R1"])
                if rev == "R2" and ext:
                    from openpyxl import load_workbook
                    book = load_workbook(path)
                    book["ClassRules"]["A2"] = expected["SQL", "R1"]["Manifest"][0]["package_id"]
                    mixed = out / "mixed.xlsx"
                    book.save(mixed)
                    book.close()
                    try:
                        load(loader, read_files(mixed))
                    except PackageError as exc:
                        assert "ClassRules" in str(exc) and "mixed" in str(exc), exc
                        print(exc)
                    else:
                        raise AssertionError("Mixed editions")
                    assert db.execute("SELECT package_id FROM soma.active").fetchall() == [(key,)]
                assert load(loader, data)
                assert not load(loader, read_files(path))
                key = data["Manifest"][0]["package_id"]
                assert db.execute("SELECT package_id FROM soma.active").fetchall() == [(key,)]
                result = read_package(db, key)
                assert same_rows(result, expected["SQL", rev])
                observed[rev] = result
                for stage, state in (("FEED", "optional"), ("РД", "required")):
                    args = (project.id, rev, "tag", "PUMP", stage)
                    rows = db.execute(STANDARD_QUERY, args).fetchall()
                    assert len(rows) == 1, rows
                    attr, actual, unit, source, doc, regex, layer, low, high = rows[0]
                    assert (attr, actual, unit, source, doc, layer) == (
                        "Расход", state, "м³/ч", "Опросный лист", "Паспорт насоса", "project")
                    assert low == 0 and high == 100
                    assert bool(re.fullmatch(regex, "1140-UP-001")) == (rev == "R1")
                    assert bool(re.fullmatch(regex, "01140-UP-001")) == (rev == "R2")
                    assert not re.fullmatch(regex, "1140-EM-001")
                    print(rev, stage, *rows[0])
                equipment = db.execute(STANDARD_QUERY, (project.id, rev, "equipment", "PUMP", "РД")).fetchall()
                assert equipment == [("=Код", "undetermined", None, None, None, None, "project", None, None)]
            assert not load(loader, read_files(out / ("SQL-R1-repeat" + ext)))
            assert db.execute("SELECT package_id FROM soma.active").fetchone()[0] == key
            assert db.execute("SELECT count(*) FROM soma.editions").fetchone()[0] == 2
    return observed


def run():
    with tempfile.TemporaryDirectory(dir=ROOT / ".local/tmp") as folder:
        out = Path(folder)
        _, project, expected = generate(out)
        csv = receiver(out, project, expected, "")
        xlsx = receiver(out, project, expected, ".xlsx")
        for rev in ("R1", "R2"):
            assert same_rows(csv[rev], xlsx[rev])
        print("CSV and XLSX receivers agree")


if __name__ == "__main__":
    run()
