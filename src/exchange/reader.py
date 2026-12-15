"""Strict external input. Decode cells only after checking table and header identity."""
import csv
from pathlib import Path

from src.exchange.contract import TABLES, PackageError, check_names, columns, decode_cell, validate


def decode_table(name, rows):
    fields = columns(name)
    if list(next(rows, ())) != list(fields):
        raise PackageError(f"{name}: неверные заголовки или порядок полей")
    decoded = []
    for pos, row in enumerate(rows, 1):
        if len(row) != len(fields):
            raise PackageError(f"{name}[{pos}]: неверное число полей")
        record = {}
        for (field, kind), value in zip(fields.items(), row):
            try:
                record[field] = decode_cell(value, kind)
            except ValueError as exc:
                raise PackageError(f"{name}[{pos}].{field}: {exc}") from exc
        decoded.append(record)
    return decoded


def read_folder(path):
    files = {p.name: p for p in path.iterdir() if p.is_file()}
    check_names(files, [name + ".csv" for name in TABLES], "CSV")
    result = {}
    for name in TABLES:
        try:
            with files[name + ".csv"].open("r", encoding="utf-8", newline="") as stream:
                result[name] = decode_table(name, csv.reader(stream, strict=True))
        except (csv.Error, UnicodeError) as exc:
            raise PackageError(f"{name}: {exc}") from exc
    return result


def read_package(path):
    path = Path(path)
    data = read_folder(path)
    validate(data)
    return data
