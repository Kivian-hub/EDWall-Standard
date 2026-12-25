"""Read-only preflight for the pinned CFIHOS Extended distribution."""
from src.i18n import tr

import hashlib
import io
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import zlib

PROFILE = Path(__file__).resolve().parents[2] / "schemas/cfihos/2.0.0/profile.json"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
MAX_WORKBOOK_BYTES = 64 * 1024 * 1024


class _BoundedZip:
    def __init__(self, book, limit=MAX_WORKBOOK_BYTES):
        self._book = book
        self._limit = limit
        self._used = 0

    def read(self, name):
        chunks = []
        with self._book.open(name) as stream:
            while chunk := stream.read(65536):
                self._used += len(chunk)
                if self._used > self._limit:
                    raise ValueError(tr('Content exceeds profile limit 64 MiB'))
                chunks.append(chunk)
        return b"".join(chunks)


def check(label, expected, actual):
    if expected != actual:
        raise ValueError(tr('{0}: expected {1!r}, received {2!r}').format(label, expected, actual))


def relationships(book, part):
    folder, filename = posixpath.split(part)
    rels = ET.fromstring(book.read(posixpath.join(folder, "_rels", filename + ".rels")))
    return {r.attrib["Id"]: posixpath.normpath(posixpath.join(folder, r.attrib["Target"])).lstrip("/")
            for r in rels if r.get("TargetMode") != "External"}


def cell_text(cell, strings):
    if cell.find("{*}f") is not None:
        raise ValueError(tr('Formula in {0}').format(cell.get('r')))
    value = cell.findtext("{*}v")
    if cell.get("t") == "s":
        index = int(value)
        if index < 0:
            raise ValueError(tr('Invalid row index in {0}').format(cell.get('r')))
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
    check(tr('{0}: table count').format(sheet), 1, len(parts))
    target = relationships(book, path)[parts[0].attrib[RID]]
    table = ET.fromstring(book.read(target))
    check(tr('{0}: table name').format(sheet), spec["table"], table.get("displayName"))
    check(tr('{0}: range').format(sheet), spec["range"], table.get("ref"))
    start, end = spec["range"].split(":")
    first = ord(start[0]) - 64  # In Extended 2.0.0 every table starts at A1 or B1.
    headers = [field[0] for field in spec["fields"]]
    cols = [column(first + i) for i in range(len(headers))]
    last = int(re.search(r"\d+$", end).group())
    check(tr('{0}: end of range').format(sheet), end, cols[-1] + str(last))
    declared = [c.get("name") for c in table.findall("{*}tableColumns/{*}tableColumn")]
    check(tr('{0}: field count').format(sheet), len(headers), len(declared))
    rows = tree.findall("{*}sheetData/{*}row")
    cells = {c.get("r"): c for c in rows[0].findall("{*}c")}
    for col, expected, name in zip(cols, headers, declared):
        address = col + "1"
        actual = cell_text(cells[address], strings) if address in cells else None
        check(tr('{0}!{1}: heading').format(sheet, address), expected, actual)
        check(tr('{0}!{1}: table field').format(sheet, address), expected, name)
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
            raise ValueError(tr('{0}!{1}{2}: unknown status {3!r}').format(sheet, status, number, state))
        if output is not None:
            output[sheet].append((number, tuple(values.get(c) for c in cols)))
        count += 1
        terminated += state == "TERMINATED"
    check(tr('{0}: rows').format(sheet), spec["rows"], count)
    check(tr('{0}: retired records').format(sheet), spec["terminated"], terminated)
    return {"rows": count, "terminated": terminated, "fields": len(headers),
            "sheet_xml_sha256": hashlib.sha256(raw).hexdigest()}


def inspect_workbook(data, profile, output=None):
    with ZipFile(io.BytesIO(data)) as raw_book:
        if sum(p.file_size for p in raw_book.infolist()) > MAX_WORKBOOK_BYTES:
            raise ValueError(tr('Content exceeds profile limit 64 MiB'))
        check(tr('Number of parts XLSX'), len(raw_book.namelist()), len(set(raw_book.namelist())))
        book = _BoundedZip(raw_book)
        part = "xl/workbook.xml"
        targets = relationships(book, part)
        sheets = ET.fromstring(book.read(part)).findall("{*}sheets/{*}sheet")
        names = [s.attrib["name"] for s in sheets]
        expected = ["Cover and Index", "Guidance", *profile["tables"]]
        if sorted(names) != sorted(expected):
            raise ValueError(tr('Missing sheets {0}, extra {1}, duplicate {2}').format(sorted(set(expected) - set(names)), sorted(set(names) - set(expected)), len(names) - len(set(names))))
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
                RuntimeError, EOFError, zlib.error, OverflowError) as exc:
            raise ValueError(f"{code} ({path.name}): {exc}") from exc
    return inventory


def read_rows(folder, profile):
    """Only return rows after checking all four files, using the exact verified bytes."""
    rows = {}
    verify(folder, profile, rows)
    return rows


def verify_local(folder):
    return verify(folder, json.loads(PROFILE.read_text(encoding="utf-8")))
