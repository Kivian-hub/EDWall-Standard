"""Read-only preflight for the pinned CFIHOS Extended distribution."""

import hashlib
import io
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

PROFILE = Path(__file__).resolve().parents[2] / "schemas/cfihos/2.0.0/profile.json"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def check(label, expected, actual):
    if expected != actual:
        raise ValueError(f"{label}: ожидалось {expected!r}, получено {actual!r}")


def relationships(book, part):
    folder, filename = posixpath.split(part)
    rels = ET.fromstring(book.read(posixpath.join(folder, "_rels", filename + ".rels")))
    return {r.attrib["Id"]: posixpath.normpath(posixpath.join(folder, r.attrib["Target"])).lstrip("/")
            for r in rels if r.get("TargetMode") != "External"}


def cell_text(cell, strings):
    if cell.find("{*}f") is not None:
        raise ValueError(f"Формула в {cell.get('r')}")
    value = cell.findtext("{*}v")
    if cell.get("t") == "s":
        index = int(value)
        if index < 0:
            raise ValueError(f"Неверный индекс строки в {cell.get('r')}")
        return strings[index]
    if cell.get("t") == "inlineStr":
        return "".join(t.text or "" for t in cell.iterfind(".//{*}t"))
    return value


def column(number):
    letters = ""
    while number:
        number, digit = divmod(number - 1, 26)
        letters = chr(65 + digit) + letters
    return letters


def table_info(book, path, sheet, spec, strings, output=None):
    raw = book.read(path)
    tree = ET.fromstring(raw)
    parts = tree.findall("{*}tableParts/{*}tablePart")
    check(f"{sheet}: число таблиц", 1, len(parts))
    target = relationships(book, path)[parts[0].attrib[RID]]
    table = ET.fromstring(book.read(target))
    check(f"{sheet}: имя таблицы", spec["table"], table.get("displayName"))
    check(f"{sheet}: диапазон", spec["range"], table.get("ref"))
    start, end = spec["range"].split(":")
    first = ord(start[0]) - 64  # In Extended 2.0.0 every table starts at A1 or B1.
    headers = [field[0] for field in spec["fields"]]
    cols = [column(first + i) for i in range(len(headers))]
    last = int(re.search(r"\d+$", end).group())
    check(f"{sheet}: конец диапазона", end, cols[-1] + str(last))
    declared = [c.get("name") for c in table.findall("{*}tableColumns/{*}tableColumn")]
    check(f"{sheet}: число полей", len(headers), len(declared))
    rows = tree.findall("{*}sheetData/{*}row")
    cells = {c.get("r"): c for c in rows[0].findall("{*}c")}
    for col, expected, name in zip(cols, headers, declared):
        address = col + "1"
        actual = cell_text(cells[address], strings) if address in cells else None
        check(f"{sheet}!{address}: заголовок", expected, actual)
        check(f"{sheet}!{address}: поле таблицы", expected, name)
    status = cols[headers.index("status")]
    columns = set(cols)
    if output is not None:
        output[sheet] = []
    count = terminated = 0
    for row in rows[1:]:
        number = int(row.attrib["r"])
        if number > last:
            continue
        values = {c.attrib["r"].rstrip("0123456789"): cell_text(c, strings)
                  for c in row.findall("{*}c") if c.attrib["r"].rstrip("0123456789") in columns}
        if not any(v is not None for v in values.values()):
            continue
        state = values.get(status)
        if state not in ("STANDARD", "TERMINATED"):
            raise ValueError(f"{sheet}!{status}{number}: неизвестный статус {state!r}")
        if output is not None:
            output[sheet].append((number, tuple(values.get(c) for c in cols)))
        count += 1
        terminated += state == "TERMINATED"
    check(f"{sheet}: строки", spec["rows"], count)
    check(f"{sheet}: выведенные записи", spec["terminated"], terminated)
    return {"rows": count, "terminated": terminated, "fields": len(headers),
            "sheet_xml_sha256": hashlib.sha256(raw).hexdigest()}


def inspect_workbook(data, profile, output=None):
    with ZipFile(io.BytesIO(data)) as book:
        if sum(p.file_size for p in book.infolist()) > 64 * 1024 * 1024:
            raise ValueError("Размер содержимого превышает предел профиля 64 МиБ")
        check("Число отдельных частей XLSX", len(book.namelist()), len(set(book.namelist())))
        part = "xl/workbook.xml"
        targets = relationships(book, part)
        sheets = ET.fromstring(book.read(part)).findall("{*}sheets/{*}sheet")
        names = [s.attrib["name"] for s in sheets]
        expected = ["Cover and Index", "Guidance", *profile["tables"]]
        if sorted(names) != sorted(expected):
            raise ValueError(f"Состав листов: отсутствуют {sorted(set(expected)-set(names))}, "
                             f"лишние {sorted(set(names)-set(expected))}, повторные {len(names)-len(set(names))}")
        paths = {s.attrib["name"]: targets[s.attrib[RID]] for s in sheets}
        strings = ["".join(t.text or "" for t in item.iterfind(".//{*}t"))
                   for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        cover = ET.fromstring(book.read(paths["Cover and Index"]))
        cells = {c.attrib["r"]: c for c in cover.iterfind(".//{*}c")}
        for addr, expected in (("D3", "Extended Reference Data Library (C-ST-001)"),
                               ("F4", profile["files"]["C-ST-001"]["version"])):
            check(f"Cover and Index!{addr}", expected, cell_text(cells[addr], strings) if addr in cells else None)
        return {sheet: table_info(book, paths[sheet], sheet, spec, strings, output)
                for sheet, spec in profile["tables"].items()}


def verify(folder, profile, output=None):
    """Inspect bytes once. Report structural errors before a generic digest mismatch."""
    inventory = {}
    for code, spec in profile["files"].items():
        path = Path(folder) / spec["file"]
        try:
            data = path.read_bytes()
            if code == "C-ST-001":
                inventory = inspect_workbook(data, profile, output)
            check("SHA-256", spec["sha256"], hashlib.sha256(data).hexdigest())
        except (OSError, BadZipFile, ET.ParseError, IndexError, KeyError, TypeError, ValueError,
                RuntimeError, EOFError) as exc:
            raise ValueError(f"{code} ({path.name}): {exc}") from exc
    return inventory


def read_rows(folder, profile):
    """Only return rows after checking all four files, using the exact verified bytes."""
    rows = {}
    verify(folder, profile, rows)
    return rows


def verify_local(folder):
    return verify(folder, json.loads(PROFILE.read_text(encoding="utf-8")))
