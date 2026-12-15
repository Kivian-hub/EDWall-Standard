"""Build only synthetic test inputs for the pinned Synapse Desktop reader."""

import csv
from contextlib import closing
import json
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import xlsxwriter

from src.exchange.contract import columns, decode_cell, encode_cell, validate
from tests.fixtures.demo_package import EXPECTED, sample

ROOT = Path(__file__).resolve().parents[2]


def make_inputs(folder, revision):
    package = sample(revision, "Synapse")
    # Stress the text conversions observed in the standalone stage 01 reader.
    package["Translations"][0]["definition"] = ' Pump, "A"\nLine 2 '
    validate(package)
    source = folder / revision
    source.mkdir()
    expected = {}
    for name, rows in package.items():
        fields = columns(name)
        cells = [list(fields)] + [[encode_cell(r[k], kind) for k, kind in fields.items()] for r in rows]
        expected[name] = cells
        path = source / f"{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(cells)
        with path.open(encoding="utf-8", newline="") as f:
            assert list(csv.reader(f, strict=True)) == cells

    for omitted in (False, True):
        filename = source / ("Incomplete.xlsx" if omitted else f"{revision}.xlsx")
        sheets = {k: v for k, v in expected.items() if not omitted or k != "ClassRules"}
        with xlsxwriter.Workbook(filename, {"tmpdir": str(folder)}) as book:
            for name, cells in sheets.items():
                sheet = book.add_worksheet(name)
                for i, row in enumerate(cells):
                    for j, value in enumerate(row):
                        if sheet.write_string(i, j, value):
                            raise ValueError(f"XLSX rejected {name}[{i},{j}]")
        book = openpyxl.load_workbook(filename, read_only=True, data_only=False)
        try:
            assert book.sheetnames == list(sheets)
            for sheet in book:
                assert [list(row) for row in sheet.values] == sheets[sheet.title]
        finally:
            book.close()
    return expected


def check_mapping(db, package, revision):
    """Independent read-only join. No equivalent operation is assumed in Synapse."""
    validate(package)
    code, category, source, extra = db.execute(
        "SELECT code,category,excel_source,excel_attributes_json FROM tags WHERE code = ?",
        ("1140-UP-001",)).fetchone()
    assert source == "Замер А.xlsx · Факт"
    assert {r["revision"] for r in package["Manifest"]} == {revision}
    assert {r["profile"] for r in package["Manifest"]} == {"Synapse"}

    def mapped(table, name):
        matches = [m["target_id"] for m in package["Mappings"]
                   if m["target_table"] == table and m["external_name"] == name]
        assert len(matches) == 1
        return matches[0]

    class_id = mapped("Classes", category)
    attr = next(item for item in json.loads(extra) if item["label"] == "Synapse-FLOW")
    attribute_id = mapped("Attributes", attr["label"])
    assert (class_id, attribute_id, attr["value"]) == ("T-PUMP", "FLOW", "125")
    assert {c["role"] for c in package["Classes"] if c["code"] == "PUMP"} == {"equipment", "tag"}
    states = [(r["stage_id"], r["state"]) for r in package["Requirements"]
              if (r["class_id"], r["role"], r["attribute_id"], r["discipline_id"]) ==
              (class_id, "tag", attribute_id, "TECH")]
    assert sorted(states) == [("FEED", "optional"), ("RD", "required")]
    rules = [r["expression"] for r in package["ClassRules"]
             if r["class_id"] == class_id and r["role"] == "tag"]
    assert rules == [EXPECTED["patterns"][revision][class_id]]
    print("External join only:", revision, code, category, attribute_id, states, rules[0])


def inspect(run, packages):
    projects = json.loads((run / "paths.json").read_text(encoding="utf-8"))
    assert set(projects) == {"csv", "xlsx", "incomplete"}
    for fmt, relative in projects.items():
        path = (run / relative.lstrip("/") / "tags.sqlite").resolve()
        assert path.is_relative_to(run / "projects")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("SELECT * FROM tag_geometry").fetchall() == [
                ("0000000000000000000017", "1140-UP-001")]
            records = db.execute("""
                SELECT id,source_file,sheet_name,header_row,columns_json FROM excel_tables
                WHERE source_file != 'Замер А.xlsx' ORDER BY id
            """).fetchall()
            by_key = {}
            for table_id, source, sheet, header, labels in records:
                rows = db.execute("""
                    SELECT cells_json,tag_code FROM excel_table_rows
                    WHERE table_id=? ORDER BY row_number
                """, (table_id,)).fetchall()
                assert all(tag is None for _, tag in rows)
                cells = [json.loads(raw) for raw, _ in rows]
                name = source.removesuffix(".csv") if fmt == "csv" else sheet
                # Empty CSV has no package_id. The second identical source was reused.
                rev = source.removesuffix(".xlsx")
                if fmt == "csv":
                    rev = cells[0][0].removeprefix("DEMO-02-").split("-")[0] if cells else "shared"
                if fmt == "incomplete":
                    rev = "R1"
                assert (rev, name) not in by_key
                by_key[rev, name] = header, [c["label"] for c in json.loads(labels)], cells

            assert len(records) == {"csv": 43, "xlsx": 44, "incomplete": 21}[fmt]
            for rev, tables in packages.items():
                if fmt == "incomplete" and rev == "R2":
                    continue
                decoded = {}
                for name, inputs in tables.items():
                    if fmt == "incomplete" and name == "ClassRules":
                        assert (rev, name) not in by_key
                        continue
                    key = ("shared" if fmt == "csv" and name == "Hierarchy" else rev, name)
                    header, labels, cells = by_key[key]
                    # Pin observed losses as diagnostics, not as valid exchange semantics.
                    lost = fmt != "csv" and name in ("Classes", "Requirements", "ClassRules")
                    assert header == (2 if lost else 1), (fmt, rev, name, header)
                    assert labels == inputs[header - 1], (fmt, rev, name, labels)
                    wanted = [row.copy() for row in inputs[header:]]
                    if name == "Translations":
                        text = wanted[0][6]
                        wanted[0][6] = text.strip() if fmt == "csv" else text.replace("\n", "\r\n")
                    assert cells == wanted, (fmt, rev, name)
                    if fmt == "csv":
                        fields = columns(name)
                        decoded[name] = [{k: decode_cell(v, fields[k]) for k, v in zip(labels, row, strict=True)}
                                         for row in cells]
                if fmt == "csv":
                    check_mapping(db, decoded, rev)
                print(fmt, rev, "saved headers and all cells checked against observed differences")


def main():
    if not __debug__:
        raise SystemExit("Use Python without -O")
    work = (ROOT / ".local" / "qa" / "05").resolve()
    if not ROOT.is_relative_to(Path("D:/Soma").resolve()) or not work.is_relative_to(ROOT):
        raise RuntimeError("Unexpected workspace")
    work.mkdir(parents=True, exist_ok=True)
    portal = Path("D:/Synapse/Portal")
    git = ["git", "--no-optional-locks", "-C", str(portal), "-c", "core.fsmonitor=false"]
    head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    if head != "7175808a92db1f90d83d7d41daa755cdc1079cc2":
        raise RuntimeError("Review the changed Synapse revision before repeating this baseline")
    tracked = ["server.mjs", "api-routes.mjs", "excel-import.mjs", "excel-tables.mjs",
               "excel-registry.mjs", "catalog-core.mjs", "package.json", "schema-version.mjs"]
    subprocess.run([*git, "diff", "--quiet", "HEAD", "--", *tracked], check=True)
    run = Path(tempfile.mkdtemp(dir=work, prefix="run-"))
    print("Test directory:", run, flush=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PORTAL_", "NODE_"))}
    for key in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
        env[key] = str(run)
    env["NODE_DISABLE_COMPILE_CACHE"] = "1"
    env["SOMA_BROWSER"] = os.environ.get("SOMA_BROWSER", str(
        Path(os.environ["LOCALAPPDATA"]) / "ms-playwright" / "chromium_headless_shell-1255"
        / "chrome-headless-shell-win64" / "chrome-headless-shell.exe"))
    packages = {rev: make_inputs(run, rev) for rev in ("R1", "R2")}
    cmd = ["node", "--permission", "--allow-fs-read=*", f"--allow-fs-write={run}",
           "--allow-worker", "--allow-child-process",
           str(Path(__file__).with_suffix(".mjs"))]
    subprocess.run(cmd, cwd=run, env=env, check=True)
    inspect(run, packages)
    subprocess.run([*git, "diff", "--quiet", "HEAD", "--", *tracked], check=True)


if __name__ == "__main__":
    main()
