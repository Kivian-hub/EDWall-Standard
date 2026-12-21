"""Atomic import of a verified CFIHOS release into a separate read-only SQLite file."""
from src.i18n import tr

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from tempfile import mkstemp

from src.adapters.cfihos import PROFILE, check, read_rows
from src.model.rdl import encode, records, resolve, unconfirmed_pairs

KEYS = PROFILE.with_name("keys.json")
ROOT = PROFILE.parents[3]
LIBRARY = ROOT / ".local/library/cfihos-2.0.0.sqlite"
SOURCES = ROOT / ".local/sources/cfihos-2.0"

SCHEMA = """
PRAGMA user_version=1;
CREATE TABLE manifest (name TEXT PRIMARY KEY, body TEXT NOT NULL) STRICT;
CREATE TABLE catalog (sheet TEXT PRIMARY KEY, entity TEXT NOT NULL, fields TEXT NOT NULL,
    rules TEXT NOT NULL, rows INTEGER NOT NULL, terminated INTEGER NOT NULL) STRICT;
CREATE TABLE record (
    uid TEXT PRIMARY KEY, sheet TEXT NOT NULL REFERENCES catalog, source_row INTEGER NOT NULL,
    source_key TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('STANDARD','TERMINATED')),
    raw TEXT NOT NULL, typed TEXT NOT NULL,
    UNIQUE(sheet, source_row), UNIQUE(sheet, source_key)
) STRICT;
CREATE TABLE link (
    src TEXT NOT NULL REFERENCES record, field TEXT NOT NULL, part INTEGER NOT NULL,
    dst TEXT NOT NULL REFERENCES record, PRIMARY KEY(src,field,part)
) STRICT;
CREATE INDEX incoming ON link(dst,field);
CREATE TABLE issue (
    src TEXT NOT NULL REFERENCES record, field TEXT NOT NULL, part INTEGER NOT NULL,
    kind TEXT NOT NULL, value TEXT, candidate TEXT REFERENCES record,
    PRIMARY KEY(src,field,part,kind)
) STRICT;
CREATE VIEW diagnostics AS
    SELECT r.sheet,r.source_row,r.status,i.field,i.part,i.kind,i.value,
           c.sheet AS candidate_sheet,c.source_row AS candidate_row
    FROM issue i JOIN record r ON r.uid=i.src LEFT JOIN record c ON c.uid=i.candidate;
CREATE VIEW classes AS
    SELECT uid,CASE sheet WHEN 'tag class' THEN 'tag' WHEN 'equipment class' THEN 'equipment'
           ELSE 'document' END AS role, json_extract(raw,'$[0]') AS code,
           CASE sheet WHEN 'document type' THEN json_extract(raw,'$[2]')
                ELSE json_extract(raw,'$[1]') END AS name,status,sheet,source_row
    FROM record WHERE sheet IN ('tag class','equipment class','document type');
"""


@contextmanager
def open_library(path=LIBRARY):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        yield db


def load_records(db, specs, rules, rows):
    data = {}
    for sheet, spec in specs.items():
        rule = rules[sheet]
        db.execute("INSERT INTO catalog VALUES(?,?,?,?,?,?)",
                   (sheet, spec["entity"], encode(spec["fields"]), encode(rule),
                    spec["rows"], spec["terminated"]))
        batch = list(records(sheet, spec, rule, rows[sheet]))
        check(tr('{0}: rows').format(sheet), spec["rows"], len(batch))
        check(tr('{0}: retired').format(sheet), spec["terminated"], sum(r[4] == "TERMINATED" for r in batch))
        db.executemany("INSERT INTO record VALUES(?,?,?,?,?,?,?)", batch)
        data[sheet] = [(rec[0], raw) for rec, (_, raw) in zip(batch, rows[sheet])]
        required = [(i, f[0], f[2]) for i, f in enumerate(spec["fields"])
                    if f[2] in ("mandatory", "identifier")]
        db.executemany("INSERT INTO issue VALUES(?,?,0,?,NULL,NULL)",
                       ((uid, field, "blank_" + kind) for uid, raw in data[sheet]
                        for i, field, kind in required if raw[i] is None))
    return data


def load_links(db, specs, rules, data):
    for sheet, plan in rules.items():
        for pair in plan.get("checks", []):
            db.executemany("INSERT INTO issue VALUES(?,?,0,'unconfirmed_pair',?,NULL)",
                           unconfirmed_pairs(specs, sheet, pair, data))
        for rule in plan.get("links", []):
            links, issues = [], []
            for src, part, key, kind, dst in resolve(specs, sheet, rule, data):
                if kind == "exact":
                    links.append((src, rule["from"], part, dst))
                else:
                    issues.append((src, rule["from"], part, kind, encode(key), dst))
            db.executemany("INSERT INTO link VALUES(?,?,?,?)", links)
            db.executemany("INSERT INTO issue VALUES(?,?,?,?,?,?)", issues)


def seal(db):
    for table in ("manifest", "catalog", "record", "link", "issue"):
        for action in ("INSERT", "UPDATE", "DELETE"):
            db.execute(f"""CREATE TRIGGER lock_{table}_{action} BEFORE {action} ON {table}
                           BEGIN SELECT RAISE(ABORT, 'read-only CFIHOS library'); END""")
    check(tr('Foreign keys'), [], db.execute("PRAGMA foreign_key_check").fetchall())
    check(tr('Integrity'), [("ok",)], db.execute("PRAGMA integrity_check").fetchall())


def fingerprint(path):
    digest = sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.digest()


def publish(path, profile, rules, rows):
    """Build privately; publish only a complete snapshot and never replace an existing one."""
    check(tr('Key plan'), set(profile["tables"]), set(rules))
    check(tr('Source tables'), set(rules), set(rows))
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    fd, name = mkstemp(dir=path.parent, suffix=".pending")
    os.close(fd)
    temp = Path(name)
    try:
        with closing(sqlite3.connect(temp)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA synchronous=FULL")
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            db.executemany("INSERT INTO manifest VALUES(?,?)",
                           [("profile", encode(profile)), ("keys", encode(rules))])
            data = load_records(db, profile["tables"], rules, rows)
            load_links(db, profile["tables"], rules, data)
            seal(db)
        try:
            os.link(temp, path)
        except FileExistsError:
            if path.is_symlink() or fingerprint(path) != fingerprint(temp):
                raise ValueError(tr('File {0} differs from verified build. Replacement blocked.').format(path.name))
            return False
        return True
    finally:
        temp.unlink(missing_ok=True)


def import_library(folder=SOURCES, path=LIBRARY):
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    rules = json.loads(KEYS.read_text(encoding="utf-8"))
    return publish(path, profile, rules, read_rows(folder, profile))
