"""Strict external input. Decode cells only after checking table and header identity."""
from src.i18n import tr
import csv
from pathlib import Path

from src.exchange.contract import specification, version_of, PackageError, check_names, columns, decode_cell, validate


def decode_table(name, rows, version=None):
    fields = columns(name, version)
    schema = specification(version) if version else None
    if list(next(rows, ())) != list(fields):
        raise PackageError(tr('{0}: incorrect headings or field order').format(name))
    decoded = []
    for pos, row in enumerate(rows, 1):
        if len(row) != len(fields):
            raise PackageError(tr('{0}[{1}]: incorrect field count').format(name, pos))
        record = {}
        for (field, kind), value in zip(fields.items(), row):
            try:
                record[field] = decode_cell(value, kind, schema)
            except ValueError as exc:
                raise PackageError(f"{name}[{pos}].{field}: {exc}") from exc
        decoded.append(record)
    return decoded


def read_folder(path):
    files = {p.name: p for p in path.iterdir() if p.is_file()}
    version = version_of(Path(f).stem for f in files)
    tables = specification(version)["tables"]
    check_names(files, [name + ".csv" for name in tables], "CSV")
    result = {}
    for name in tables:
        try:
            with files[name + ".csv"].open("r", encoding="utf-8", newline="") as stream:
                result[name] = decode_table(name, csv.reader(stream, strict=True), version)
        except (csv.Error, UnicodeError) as exc:
            raise PackageError(f"{name}: {exc}") from exc
    return result


def read_book(path):
    import zipfile
    from xml.etree.ElementTree import ParseError
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    def text_rows(sheet):
        sheet.reset_dimensions()
        for pos, row in enumerate(sheet.rows, 1):
            if any(cell.data_type != "s" for cell in row):
                raise PackageError(tr('{0}[{1}]: plain text without formulas required').format(sheet.title, pos))
            yield [cell.value for cell in row]

    try:
        with path.open("rb") as stream:
            book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
            try:
                version = version_of(book.sheetnames)
                tables = specification(version)["tables"]
                check_names(book.sheetnames, tables, "XLSX")
                if len(book.sheetnames) != len(tables):
                    raise PackageError(tr('XLSX: duplicate sheets'))
                return {name: decode_table(name, text_rows(book[name]), version) for name in tables}
            finally:
                book.close()
    except (InvalidFileException, zipfile.BadZipFile, KeyError, IndexError, ParseError) as exc:
        raise PackageError(f"XLSX: {exc}") from exc


def read_package(path):
    path = Path(path)
    data = read_folder(path) if path.is_dir() else read_book(path)
    validate(data)
    return data
