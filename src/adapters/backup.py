"""Consistent SQLite copies, verified before publication into an empty slot."""
from src.i18n import tr
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from src.adapters.projects import ProjectError, ProjectStore, connection
from src.adapters.revisions import events_for, publication


class ExistingProject(ProjectError):
    pass


def verify(store, key):
    with connection(store.path(key)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
                "PRAGMA foreign_key_check").fetchone():
            raise ProjectError(tr('Project database integrity failure.'))
    project = store.open(key)
    store.read_standard(key).validate_classes(store.read_classes(key))
    for event in events_for(store, project):
        if event.state == "published":
            snapshot = publication(store, key, event.revision)
            if snapshot.event != event:
                raise ProjectError(tr('Release event does not match snapshot.'))
            snapshot.model.validate_classes(snapshot.catalog)
    return project


def transfer(source, target):
    source = Path(source).resolve(strict=True)
    key = source.name.removesuffix(".soma.sqlite")
    final = target.path(key)
    if final.exists():
        raise ExistingProject(tr('Project already exists. Restore to a new directory.'))
    with TemporaryDirectory(dir=target.folder, prefix=".transfer-") as folder:
        staged = ProjectStore(folder)
        path = staged.path(key)
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            with closing(sqlite3.connect(path)) as copy:
                db.backup(copy)
                copy.execute("PRAGMA journal_mode=DELETE")
        project = verify(staged, key)
        # Hard link is atomic and refuses to replace an existing file even under contention.
        os.link(path, final)
    return project
