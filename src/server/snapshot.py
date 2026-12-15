"""Offline, whole-installation recovery. Never overlay live files."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from src.adapters.backup import verify
from src.server.access import exclusive


def check(office):
    db = office.db
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
            "PRAGMA foreign_key_check").fetchone():
        raise ValueError("Ошибка базы прав.")
    projects, issues = office.store.catalog()
    if issues:
        raise ValueError(str(issues))
    keys = {p.id for p in projects}
    for key in keys:
        verify(office.store, key)
    if any(key not in keys for key, in db.execute("SELECT project FROM grants")):
        raise ValueError("Нет проекта для выданных прав.")
    return sorted(keys)


def checksum(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def backup(office, target):
    keys = check(office)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / "pending.zip"
        with zipfile.ZipFile(pending, "x", zipfile.ZIP_DEFLATED) as archive:
            archive.write(office.root / "access.sqlite", "access.sqlite")
            for key in keys:
                file = office.store.path(key)
                archive.write(file, "projects/" + file.name)
        with pending.open("rb") as stream:
            digest = checksum(stream)
        restore(Path(directory) / "verify", pending, digest)
        os.link(pending, target)
        return digest


def restore(root, source, digest):
    if root.exists():
        raise FileExistsError("Укажите новый каталог.")
    with tempfile.TemporaryDirectory(dir=root.parent) as directory:
        stage = Path(directory) / "restore"
        (stage / "projects").mkdir(parents=True)
        with source.open("rb") as stream:
            if checksum(stream) != digest.lower():
                raise ValueError("Не совпадает SHA-256 архива.")
            stream.seek(0)
            with zipfile.ZipFile(stream) as archive:
                for entry in archive.infolist():
                    name = entry.filename
                    if name != "access.sqlite" and not re.fullmatch(
                            r"projects/[0-9a-f]{32}\.soma\.sqlite", name):
                        raise ValueError("Неизвестный файл архива.")
                    with archive.open(entry) as src, (stage / name).open("xb") as dst:
                        shutil.copyfileobj(src, dst)
        if not (stage / "access.sqlite").is_file():
            raise ValueError("Нет базы прав.")
        with exclusive(stage) as office:
            check(office)
        stage.rename(root)
