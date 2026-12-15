"""Publish a new path only after the last table has been closed."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from src.exchange.contract import TABLES, columns, encode_cell, validate


def records(name, rows):
    fields = columns(name)
    yield list(fields)
    for row in rows:
        yield [encode_cell(row[k], kind) for k, kind in fields.items()]


def write_csv(data, path, progress):
    path.mkdir()
    for n, name in enumerate(TABLES):
        progress(n, name)
        with (path / (name + ".csv")).open("x", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows(records(name, data[name]))


def save(data, path, fmt, progress=lambda n, name: None):
    validate(data)
    path = Path(path)
    writer = {"CSV": write_csv}[fmt]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Уже существует {path}")
    with TemporaryDirectory(dir=path.parent, prefix=".pending-") as folder:
        pending = Path(folder) / "payload"
        writer(data, pending, progress)
        progress(len(TABLES), "Завершение")
        pending.rename(path)
    return path
