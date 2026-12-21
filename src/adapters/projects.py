"""Local project metadata. One SQLite database per project, no global index."""
from src.i18n import tr

import os
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from src.adapters import classes
from src.model.standard import Standard


class ProjectError(Exception):
    pass


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    code: str
    description: str
    generation: int
    modified: str


def fields(name, code, description):
    name, code = name.strip(), code.strip()
    if not name:
        raise ProjectError(tr('Enter a project name.'))
    if len(name) > 160 or len(code) > 64 or len(description) > 20000:
        raise ProjectError(tr('Limits 160 characters for name, 64 for code and 20 000 for description.'))
    if any("\0" in text for text in (name, code, description)):
        raise ProjectError(tr('Invalid character in text.'))
    return name, code, description


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@contextmanager
def connection(path, create=False):
    uri = path.as_uri() + ("?mode=rwc" if create else "?mode=rw")
    # DELETE journal keeps the file self-contained: hard links and archive copies
    # would not carry a WAL sidecar. Wait out a concurrent writer instead.
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=10)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
            raise ProjectError(tr('Reference check SQLite unavailable.'))
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA temp_store=MEMORY")
        if not create and db.execute("PRAGMA user_version").fetchone()[0] not in (1, 2, 3, 4, 5, 6, 7, 8, 9):
            raise ProjectError(tr('Unknown project file version.'))
        yield db


def read_project(db, key):
    rows = db.execute("SELECT id,name,code,description,generation,modified FROM project").fetchall()
    if len(rows) != 1 or rows[0][0] != key:
        raise ProjectError(tr('Project ID does not match file.'))
    project = Project(*rows[0])
    fields(project.name, project.code, project.description)
    try:
        datetime.fromisoformat(project.modified)
    except ValueError as exc:
        raise ProjectError(tr('Cannot read save date.')) from exc
    return project


def editable(db):
    from src.adapters.revisions import history
    events = history(db)
    if events and events[-1].state in ("review", "approved"):
        raise ProjectError(tr('Return revision from review before editing.'))


class ProjectStore:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)

    def path(self, key):
        if UUID(key).hex != key:
            raise ProjectError(tr('Invalid project ID.'))
        path = self.folder / f"{key}.soma.sqlite"
        if path.resolve() != path:
            raise ProjectError(tr('Found a link instead of a project file.'))
        return path

    def create(self, name, code="", description=""):
        name, code, description = fields(name, code, description)
        key = uuid4().hex
        final = self.path(key)
        pending = final.with_suffix(".pending")
        # The catalog sees only complete, closed databases.
        pending.touch(exist_ok=False)
        try:
            with connection(pending, create=True) as db, db:
                db.execute("PRAGMA journal_mode=DELETE")
                db.execute("BEGIN IMMEDIATE")
                db.execute("PRAGMA user_version=1")
                db.execute("""
                    CREATE TABLE project (
                        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                        id TEXT NOT NULL UNIQUE,
                        name TEXT NOT NULL CHECK(length(trim(name)) > 0),
                        code TEXT NOT NULL,
                        description TEXT NOT NULL,
                        generation INTEGER NOT NULL CHECK(generation > 0),
                        modified TEXT NOT NULL
                    ) STRICT
                """)
                db.execute("INSERT INTO project VALUES(1,?,?,?,?,1,?)",
                           (key, name, code, description, timestamp()))
                result = read_project(db, key)
            os.rename(pending, final)
            return result
        finally:
            pending.unlink(missing_ok=True)

    def open(self, key):
        with connection(self.path(key)) as db:
            return read_project(db, key)

    def catalog(self):
        projects, issues = [], []
        for path in self.folder.glob("*.soma.sqlite"):
            try:
                projects.append(self.open(path.name.removesuffix(".soma.sqlite")))
            except (OSError, sqlite3.Error, ProjectError, ValueError, TypeError, AttributeError) as exc:
                issues.append(f"{path.name} — {exc}")
        projects.sort(key=lambda p: p.modified, reverse=True)
        return projects, issues

    def read_classes(self, key):
        with connection(self.path(key)) as db, db:
            db.execute("BEGIN")
            read_project(db, key)
            return classes.catalog(db)

    @contextmanager
    def edit_classes(self, current):
        with connection(self.path(current.id)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if read_project(db, current.id).generation != current.generation:
                raise ProjectError(tr('Project changed. Open the current version before editing classes.'))
            editable(db)
            classes.initialize(db)
            yield classes.ClassWriter(db)
            if db.total_changes:
                try:
                    self._standard(db).validate_classes(classes.catalog(db))
                except ValueError as exc:
                    raise ProjectError(str(exc)) from exc
                db.execute("UPDATE project SET modified=?,generation=generation+1", (timestamp(),))
            else:
                # An empty edit must not upgrade a project from stage 06.
                db.rollback()


    @staticmethod
    def _standard(db):
        if db.execute("PRAGMA user_version").fetchone()[0] < 4:
            return Standard()
        try:
            raw, = db.execute("SELECT body FROM standard WHERE id=1").fetchone()
            return Standard.decode(raw)
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            raise ProjectError(tr('Error reading project standard. {0}').format(exc)) from exc

    def read_standard(self, key):
        with connection(self.path(key)) as db, db:
            db.execute("BEGIN")
            read_project(db, key)
            return self._standard(db)

    @contextmanager
    def edit_standard(self, current, *, audit=None, include_classes=False):
        with self.edit_classes(current) as writer:
            db = writer._db
            standard = self._standard(db)
            before = standard.encode()
            yield (standard, writer) if include_classes else standard
            try:
                standard.validate_tags(classes.catalog(db))
            except ValueError as exc:
                raise ProjectError(str(exc)) from exc
            standard.record_rules(current.generation + 1)
            after = standard.encode()
            if before == after:
                if audit is not None and db.total_changes:
                    audit(db, current.generation + 1)
                return
            writer._draft()
            db.execute("CREATE TABLE IF NOT EXISTS standard(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL) STRICT")
            db.execute("INSERT OR REPLACE INTO standard VALUES(1,?)", (after,))
            if audit is not None:
                audit(db, current.generation + 1)
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if standard.definitions and version < 8:
                db.execute("PRAGMA user_version=8")
            elif (standard.profiles or standard.successors) and version < 6:
                db.execute("PRAGMA user_version=6")
            elif (standard.blocks or standard.bindings) and version < 5:
                db.execute("PRAGMA user_version=5")
            elif db.execute("PRAGMA user_version").fetchone()[0] < 4:
                db.execute("PRAGMA user_version=4")

    def save(self, current, name, code, description):
        name, code, description = fields(name, code, description)
        with connection(self.path(current.id)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            editable(db)
            changed = db.execute("""
                UPDATE project SET name=?, code=?, description=?, modified=?, generation=generation+1
                WHERE id=? AND generation=?
            """, (name, code, description, timestamp(), current.id, current.generation))
            if changed.rowcount != 1:
                raise ProjectError(tr('Project changed in another window. Copy edits and refresh list (F5).'))
            return read_project(db, current.id)
