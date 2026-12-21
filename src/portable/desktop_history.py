"""Import only the catalogue history of projects already open in Portable."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from src.adapters.projects import ProjectError
from src.adapters.revisions import publication
from src.i18n import tr
from src.server.versions import RELEASE_NUMBER


def project_tags(store, key, rows, target):
    inserted = 0
    for version, revision, generation, author, created, checksum in rows:
        if (not all(isinstance(value, str) for value in (version, revision, author, created, checksum))
                or not RELEASE_NUMBER.fullmatch(version) or not isinstance(generation, int)):
            raise ValueError(tr("The Desktop history database is invalid."))
        try:
            snapshot = publication(store, key, revision)
        except ProjectError as exc:
            raise ValueError(tr("A Desktop release refers to a different project revision.")) from exc
        if (snapshot.event.generation, snapshot.checksum) != (generation, checksum):
            raise ValueError(tr("A Desktop release refers to a different project revision."))
        release = (version, revision, generation, author, created, checksum)
        existing = target.execute(
            """SELECT version,revision,generation,author,created,checksum FROM releases
               WHERE project=? AND (version=? OR revision=?)""", (key, version, revision)
        ).fetchall()
        if existing:
            if existing != [release]:
                raise ValueError(tr("A Desktop release number conflicts with a number in this Portable folder."))
            continue
        target.execute("INSERT INTO releases VALUES(?,?,?,?,?,?,?)", (key, *release))
        inserted += 1
    if inserted:
        versions = [tuple(map(int, version.split("."))) for version, in target.execute(
            "SELECT version FROM releases WHERE project=? ORDER BY generation", (key,))]
        if versions != sorted(versions):
            raise ValueError(tr("A Desktop release number conflicts with a number in this Portable folder."))
    return inserted


def import_history(office, project_ids, contents):
    """Keep original authors, timestamps and notes, using local sequence IDs."""
    if not contents.startswith(b"SQLite format 3\x00"):
        raise ValueError(tr("The Desktop history database is invalid."))
    with TemporaryDirectory(dir=office.root) as scratch:
        path = Path(scratch) / "desktop.sqlite"
        path.write_bytes(contents)
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as source:
                source.execute("PRAGMA trusted_schema=OFF")
                tables = {name for schema, name, kind, *_ in source.execute("PRAGMA table_list")
                          if schema == "main" and kind == "table"}
                if (not {"users", "operations", "releases"} <= tables
                        or not {name for name, in source.execute("SELECT name FROM users")} <= {"desktop", "viewer"}
                        or source.execute("PRAGMA integrity_check").fetchall() != [("ok",)]):
                    raise ValueError(tr("The Desktop history database is invalid."))
                return merge_history(office, project_ids, source)
        except sqlite3.DatabaseError as exc:
            raise ValueError(tr("The Desktop history database is invalid.")) from exc


def merge_history(office, project_ids, source):
    projects = releases = operations = 0
    with office.db as target:
        target.execute("BEGIN IMMEDIATE")
        target.execute("""CREATE TABLE IF NOT EXISTS portable_desktop_operations(
            project TEXT, source_seq INTEGER, digest BLOB,
            PRIMARY KEY(project,source_seq,digest)) STRICT""")
        for key in project_ids:
            tags = source.execute(
                """SELECT version,revision,generation,author,created,checksum FROM releases
                   WHERE project=? ORDER BY generation""", (key,)
            ).fetchall()
            journal = source.execute(
                """SELECT seq,name,operation,changed,note FROM operations
                   WHERE project=? ORDER BY seq""", (key,)
            ).fetchall()
            if not tags and not journal:
                continue
            projects += 1
            releases += project_tags(office.store, key, tags, target)
            for seq, *entry in journal:
                if not all(isinstance(value, str) and "\0" not in value for value in entry):
                    raise ValueError(tr("The Desktop history database is invalid."))
                signature = sha256(json.dumps(entry, ensure_ascii=False).encode("utf-8")).digest()
                if target.execute("INSERT OR IGNORE INTO portable_desktop_operations VALUES(?,?,?)",
                                  (key, seq, signature)).rowcount:
                    target.execute("INSERT INTO operations VALUES(NULL,?,?,?,?,?)", (key, *entry))
                    operations += 1
        if not projects:
            raise ValueError(tr("The Desktop history database has no records for the projects in this folder."))
    return dict(projects=projects, releases=releases, operations=operations)
