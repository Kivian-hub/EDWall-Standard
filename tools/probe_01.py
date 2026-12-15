"""Optional stage 01 diagnostics. No database server, Soma or Synapse project."""

import csv
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import psycopg
import xlsxwriter
from psycopg.adapt import PyFormat, Transformer
from PySide6.QtCore import qVersion
from PySide6.QtWidgets import QTableView, QTreeView

ROOT = Path(__file__).resolve().parents[1]
ROWS = [
    ["Code", "Name", "Pattern", "Note"],
    ["001", " Насос ", r"^P\+$", '=A1, "РД"\nм³/ч'],
]


def check_storage():
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("CREATE TABLE parent(code TEXT PRIMARY KEY) STRICT")
        db.execute("CREATE TABLE child(code TEXT REFERENCES parent(code)) STRICT")
        with db:
            db.execute("INSERT INTO parent VALUES ('001')")
        try:
            with db:
                db.execute("INSERT INTO child VALUES ('001')")
                db.execute("INSERT INTO child VALUES ('002')")
        except sqlite3.IntegrityError as error:
            assert error.sqlite_errorname == "SQLITE_CONSTRAINT_FOREIGNKEY"
        else:
            raise AssertionError("Missing foreign key check")
        assert db.execute("SELECT code FROM child").fetchall() == []
        with db:
            db.execute("INSERT INTO child VALUES ('001')")
        assert db.execute("SELECT code FROM child").fetchall() == [("001",)]
        print("SQLite", sqlite3.sqlite_version, "rollback and retry OK")
    finally:
        db.close()


def check_files(folder):
    csv_path = folder / "probe.csv"
    xlsx_path = folder / "probe.xlsx"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(ROWS)
    with xlsxwriter.Workbook(xlsx_path, {"tmpdir": str(folder)}) as book:
        for sheet, rows in [("Probe", ROWS), ("Empty", ROWS[:1])]:
            tab = book.add_worksheet(sheet)
            for i, row in enumerate(rows):
                for j, text in enumerate(row):
                    result = tab.write_string(i, j, text)
                    assert result == 0
    with csv_path.open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream, strict=True)) == ROWS
    book = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=False)
    try:
        assert book.sheetnames == ["Probe", "Empty"]
        assert [list(row) for row in book["Probe"].values] == ROWS
        assert [list(row) for row in book["Empty"].values] == ROWS[:1]
        assert all(cell.data_type == "s" for row in book["Probe"] for cell in row)
    finally:
        book.close()
    print("CSV and XLSX OK", xlsxwriter.__version__, openpyxl.__version__)
    assert hasattr(psycopg.Cursor, "copy") and hasattr(psycopg.Copy, "write_row")
    values = ROWS[1] + ["", None]
    data = Transformer().dump_sequence(values, [PyFormat.TEXT] * len(values))
    assert [bytes(v).decode("utf-8") if v is not None else None for v in data] == values
    print("Psycopg", psycopg.__version__, "libpq", psycopg.pq.version(),
          "text adaptation only", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print("Qt", qVersion(), QTableView.__name__, QTreeView.__name__)
    check_storage()
    target = ROOT / ".local" / "tmp"
    if not target.resolve().is_relative_to(ROOT):
        raise SystemExit("Unexpected temporary folder")
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as directory:
        check_files(Path(directory))
        subprocess.run(
            ["node", str(ROOT / "tools" / "probe_01.cjs")],
            cwd=directory, check=True, env={**os.environ, "NODE_DISABLE_COMPILE_CACHE": "1"},
        )
