"""Class data inside a project transaction. No separate database or commits."""

from datetime import datetime, timezone
from uuid import uuid4

from src.model.classes import ClassCatalog, ClassError, ClassRecord, Installation, NameChange, Origin


def initialize(db):
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        return
    # Keep all DDL in the caller's transaction. executescript would commit early.
    db.execute("""
        CREATE TABLE class_record (
            id TEXT PRIMARY KEY,
            role TEXT NOT NULL CHECK(role IN ('tag','equipment','document')),
            code TEXT NOT NULL,
            original_name TEXT NOT NULL,
            source TEXT NOT NULL,
            version TEXT NOT NULL,
            record_id TEXT NOT NULL,
            UNIQUE(role, code),
            UNIQUE(source, version, role, record_id),
            UNIQUE(id, role)
        ) STRICT
    """)
    db.execute("""
        CREATE TABLE installation (
            id TEXT PRIMARY KEY,
            tag_id TEXT NOT NULL,
            equipment_id TEXT NOT NULL,
            tag_role TEXT NOT NULL DEFAULT 'tag' CHECK(tag_role='tag'),
            equipment_role TEXT NOT NULL DEFAULT 'equipment' CHECK(equipment_role='equipment'),
            source TEXT NOT NULL,
            version TEXT NOT NULL,
            record_id TEXT NOT NULL,
            UNIQUE(tag_id, equipment_id),
            UNIQUE(source, version, record_id),
            FOREIGN KEY(tag_id, tag_role) REFERENCES class_record(id, role),
            FOREIGN KEY(equipment_id, equipment_role) REFERENCES class_record(id, role)
        ) STRICT
    """)
    db.execute("""
        CREATE TABLE class_name_change (
            seq INTEGER PRIMARY KEY,
            class_id TEXT NOT NULL REFERENCES class_record(id),
            name TEXT NOT NULL,
            author TEXT NOT NULL,
            reason TEXT NOT NULL,
            changed_at TEXT NOT NULL
        ) STRICT
    """)
    db.execute("CREATE INDEX name_by_class ON class_name_change(class_id,seq)")
    db.execute("PRAGMA user_version=2")


def catalog(db):
    if db.execute("PRAGMA user_version").fetchone() == (1,):
        return ClassCatalog()
    records = db.execute("""
        SELECT c.id,c.role,c.code,c.original_name,c.source,c.version,c.record_id,
               n.name,n.author,n.reason,n.changed_at
        FROM class_record c
        LEFT JOIN class_name_change n ON n.seq=(
            SELECT max(seq) FROM class_name_change WHERE class_id=c.id
        )
    """)
    links = db.execute("SELECT id,tag_id,equipment_id,source,version,record_id FROM installation")
    return ClassCatalog(
        tuple(ClassRecord(*row[:4], Origin(*row[4:7]), NameChange(*row[7:]) if row[7] else None)
              for row in records),
        tuple(Installation(*row[:3], Origin(*row[3:])) for row in links),
    )


class ClassWriter:
    def __init__(self, db):
        self._db = db

    def add(self, role, code, name, origin):
        record = ClassRecord(uuid4().hex, role, code, name, origin)
        existing = self._db.execute(
            "SELECT source,version,record_id FROM class_record WHERE role=? AND code=?",
            (role, code),
        ).fetchone()
        if existing:
            source, version, record_id = existing
            raise ClassError(f"Повтор класса {role} с кодом {code}: уже есть {source} {version}, {record_id}.")
        if self._db.execute(
            "SELECT 1 FROM class_record WHERE source=? AND version=? AND role=? AND record_id=?",
            (origin.source, origin.version, role, origin.record_id),
        ).fetchone():
            raise ClassError(f"Повтор записи {origin.source} {origin.version}, {role}, {origin.record_id}.")
        self._db.execute("INSERT INTO class_record VALUES(?,?,?,?,?,?,?)",
                         (record.id, role, code, name, origin.source, origin.version, origin.record_id))
        return record

    def _role(self, key):
        row = self._db.execute("SELECT role FROM class_record WHERE id=?", (key,)).fetchone()
        if not row:
            raise ClassError(f"Класс {key} отсутствует в проекте.")
        return row[0]

    def install(self, tag_id, equipment_id, origin):
        for key, expected in ((tag_id, "tag"), (equipment_id, "equipment")):
            role = self._role(key)
            if role != expected:
                raise ClassError(f"Класс {key}: нужна роль {expected}, получена {role}.")
        if self._db.execute(
            "SELECT 1 FROM installation WHERE tag_id=? AND equipment_id=?", (tag_id, equipment_id)
        ).fetchone():
            raise ClassError(f"Связь {tag_id} → {equipment_id} уже существует.")
        if self._db.execute(
            "SELECT 1 FROM installation WHERE source=? AND version=? AND record_id=?",
            (origin.source, origin.version, origin.record_id),
        ).fetchone():
            raise ClassError(f"Повтор исходной связи {origin.source} {origin.version}, {origin.record_id}.")
        key = uuid4().hex
        self._db.execute("""
            INSERT INTO installation(id,tag_id,equipment_id,source,version,record_id)
            VALUES(?,?,?,?,?,?)
        """, (key, tag_id, equipment_id, origin.source, origin.version, origin.record_id))
        return Installation(key, tag_id, equipment_id, origin)

    def rename(self, class_id, name, author, reason):
        self._role(class_id)
        change = NameChange(name, author, reason, datetime.now(timezone.utc).isoformat())
        self._db.execute("""
            INSERT INTO class_name_change(class_id,name,author,reason,changed_at) VALUES(?,?,?,?,?)
        """, (class_id, name, author, reason, change.changed_at))
