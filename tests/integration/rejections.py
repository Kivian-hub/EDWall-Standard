"""Corrupt physical inputs independently of the receiver."""
import csv
from shutil import copytree

from openpyxl import load_workbook

CASES = {
    "missing": ("ClassRules", None, None),
    "schema": ("Manifest", "schema_version", "9.9.9"),
    "duplicate": ("Classes", "id", None),
    "broken": ("Requirements", "attribute_id", "UNKNOWN"),
}


def damage(out, dest, ext, cases=CASES, revision="R2"):
    source = out / (dest + "-" + revision + ext)
    for name, (table, field, value) in cases.items():
        target = out / (dest + "-" + name + ext)
        if ext:
            book = load_workbook(source)
            sheet = book[table]
            if field:
                index = [c.value for c in sheet[1]].index(field) + 1
                for i in range(2, sheet.max_row + 1 if name == "schema" else 3):
                    sheet.cell(i, index).value = value or sheet.cell(3, index).value
            else:
                del book[table]
            book.save(target)
            book.close()
        else:
            copytree(source, target)
            file = target / (table + ".csv")
            if field:
                with file.open(encoding="utf8", newline="") as f:
                    rows = list(csv.reader(f))
                index = rows[0].index(field)
                for row in rows[1:] if name == "schema" else rows[1:2]:
                    row[index] = value or rows[2][index]
                with file.open("w", encoding="utf8", newline="") as f:
                    csv.writer(f).writerows(rows)
            else:
                file.unlink()
        yield name, table, target
