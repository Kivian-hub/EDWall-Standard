"""Only offline administrator commands can change identities and grants."""
from src.i18n import tr
import hashlib
import os
import re
import secrets
import sqlite3
from contextlib import closing, contextmanager

from src.adapters.projects import ProjectStore


class Denied(Exception):
    pass


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


@contextmanager
def exclusive(root):
    # Both the CLI and the listener keep this separate lock for their lifetime.
    with closing(sqlite3.connect(root / "lock.sqlite", timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        with closing(sqlite3.connect(root / "access.sqlite", check_same_thread=False)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users(
                    name TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL) STRICT;
                CREATE TABLE IF NOT EXISTS grants(
                    project TEXT NOT NULL, name TEXT NOT NULL REFERENCES users,
                    role TEXT NOT NULL CHECK(role IN ('reader','editor','reviewer')),
                    PRIMARY KEY(project,name)) STRICT;
                CREATE UNIQUE INDEX IF NOT EXISTS assigned ON grants(project)
                    WHERE role='reviewer';
                CREATE TABLE IF NOT EXISTS attachments(
                    id TEXT PRIMARY KEY, project TEXT NOT NULL, name TEXT NOT NULL,
                    size INTEGER NOT NULL, sha256 TEXT NOT NULL, content TEXT NOT NULL,
                    author TEXT NOT NULL, created TEXT NOT NULL) STRICT;
                CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY, project TEXT NOT NULL, kind TEXT NOT NULL,
                    state TEXT NOT NULL, author TEXT NOT NULL, created TEXT NOT NULL,
                    finished TEXT, result TEXT, error TEXT) STRICT;
                CREATE INDEX IF NOT EXISTS attachments_project ON attachments(project);
                CREATE INDEX IF NOT EXISTS jobs_project ON jobs(project,created);
            """)
            from src.server.catalogue import install
            install(db)
            from src.server import authority
            authority.install(db)
            yield Office(root, db)


class Office:
    def __init__(self, root, db):
        self.root, self.db = root, db
        self.store = ProjectStore(root / "projects")

    def install_project(self, source, target):
        os.link(source, target)

    def issue(self, name, rotate=False):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,39}", name):
            raise ValueError(tr('Use 2–40 characters a–z, 0–9, _ and -, starting with a letter.'))
        token = secrets.token_urlsafe(32)
        with self.db as db:
            if rotate:
                if not db.execute("UPDATE users SET digest=? WHERE name=?",
                                  (fingerprint(token), name)).rowcount:
                    raise ValueError(tr('Unknown user.'))
                from src.server import range_control
                range_control.rotated(db, name)
            else:
                db.execute("INSERT INTO users VALUES(?,?)", (name, fingerprint(token)))
        return token

    def grant(self, key, name, role):
        self.store.open(key)
        if role != "none" and self.db.execute("SELECT 1 FROM principals WHERE name=?", (name,)).fetchone():
            raise Denied
        with self.db as db:
            db.execute("DELETE FROM grants WHERE project=? AND name=?", (key, name))
            if role != "none":
                db.execute("INSERT INTO grants VALUES(?,?,?)", (key, name, role))

    def set_role(self, name, role):
        from src.server.catalogue import ROLES
        if role not in ROLES:
            raise ValueError(tr('Select a role from ') + ", ".join(ROLES))
        with self.db as db:
            db.execute("INSERT OR REPLACE INTO capacities VALUES(?,?)", (name, role))

    def reviewer(self, key):
        row = self.db.execute("SELECT name FROM grants WHERE project=? AND role='reviewer'",
                              (key,)).fetchone()
        if not row:
            return None
        # Resolve direct and group restrictions again before sending work for review.
        from src.server import catalogue
        name = row[0]
        effective, _ = catalogue.resolve(self.db, name, {key: "reviewer"}, catalogue.capacity(self.db, name))
        return name if effective.get(key) == "reviewer" else None

    def identify(self, token):
        row = self.db.execute("SELECT name FROM users WHERE digest=?", (fingerprint(token),)).fetchone()
        if not row:
            raise Denied
        return row[0], dict(self.db.execute("SELECT project,role FROM grants WHERE name=?", row))
