"""Class data inside a project transaction. No separate database or commits."""
from src.i18n import tr

from datetime import datetime, timezone
from uuid import uuid4

from src.model.classes import ROLE_NAMES, ClassCatalog, ClassError, ClassRecord, Installation, NameChange, Origin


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
    draft = db.execute("PRAGMA user_version").fetchone()[0] >= 3
    parents = tuple(db.execute("SELECT child,parent FROM class_parent")) if draft else ()
    records = db.execute("""
        SELECT c.id,c.role,c.code,c.original_name,c.source,c.version,c.record_id,
               n.name,n.author,n.reason,n.changed_at
        FROM class_record c
        LEFT JOIN class_name_change n ON n.seq=(
            SELECT max(seq) FROM class_name_change WHERE class_id=c.id
        )
    """ + (" WHERE c.retired=0" if draft else ""))
    links = db.execute("SELECT id,tag_id,equipment_id,source,version,record_id FROM installation")
    return ClassCatalog(
        tuple(ClassRecord(*row[:4], Origin(*row[4:7]), NameChange(*row[7:]) if row[7] else None)
              for row in records),
        tuple(Installation(*row[:3], Origin(*row[3:])) for row in links), parents,
    )


class ClassWriter:
    def __init__(self, db):
        self._db = db

    def enable_general(self):
        """Widen the role constraint only on demand, inside the draft transaction."""
        db = self._db
        self._draft()
        version, = db.execute("PRAGMA user_version").fetchone()
        if version >= 9:
            return
        # Keep foreign keys enabled. Empty referencing tables before replacing the parent.
        tables = ("class_name_change", "installation", "class_parent", "class_event")
        for table in tables:
            db.execute(f"CREATE TEMP TABLE saved_{table} AS SELECT * FROM {table}")
            db.execute(f"DELETE FROM {table}")
        db.execute("""
            CREATE TABLE class_v9 (
                id TEXT PRIMARY KEY,
                role TEXT NOT NULL CHECK(role IN ('tag','equipment','document','general')),
                code TEXT NOT NULL, original_name TEXT NOT NULL, source TEXT NOT NULL,
                version TEXT NOT NULL, record_id TEXT NOT NULL,
                retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1)),
                UNIQUE(role, code), UNIQUE(source, version, role, record_id), UNIQUE(id, role)
            ) STRICT
        """)
        db.execute("INSERT INTO class_v9 SELECT * FROM class_record")
        db.execute("DROP TABLE class_record")
        db.execute("ALTER TABLE class_v9 RENAME TO class_record")
        for table in tables:
            db.execute(f"INSERT INTO {table} SELECT * FROM saved_{table}")
            db.execute(f"DROP TABLE temp.saved_{table}")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ClassError(tr("Invalid class hierarchy."))
        if version < 4:
            from src.model.standard import Standard
            db.execute("CREATE TABLE standard(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL) STRICT")
            db.execute("INSERT INTO standard VALUES(1,?)", (Standard().encode(),))
        db.execute("PRAGMA user_version=9")

    def add(self, role, code, name, origin):
        if role == "general":
            self.enable_general()
        record = ClassRecord(uuid4().hex, role, code, name, origin)
        if self._db.execute(
            "SELECT 1 FROM class_record WHERE role=? AND code=?",
            (role, code),
        ).fetchone():
            raise ClassError(tr('A class in “{0}” already uses code {1}. Choose another code.')
                             .format(tr(ROLE_NAMES[role]), code))
        existing = self._db.execute(
            "SELECT code FROM class_record WHERE source=? AND version=? AND role=? AND record_id=?",
            (origin.source, origin.version, role, origin.record_id),
        ).fetchone()
        if existing:
            raise ClassError(tr('This source record is already linked to class “{0}” · {1}.')
                             .format(tr(ROLE_NAMES[role]), existing[0]))
        self._db.execute("INSERT INTO class_record(id,role,code,original_name,source,version,record_id) VALUES(?,?,?,?,?,?,?)",
                         (record.id, role, code, name, origin.source, origin.version, origin.record_id))
        return record

    def _identity(self, key):
        if self._db.execute("PRAGMA user_version").fetchone()[0] >= 3:
            if self._db.execute("SELECT 1 FROM class_record WHERE id=? AND retired=1", (key,)).fetchone():
                raise ClassError(tr('Class already retired from project.'))
        row = self._db.execute("SELECT role,code FROM class_record WHERE id=?", (key,)).fetchone()
        if not row:
            raise ClassError(tr('Select a class from the current project.'))
        return row

    def _role(self, key):
        return self._identity(key)[0]

    def install(self, tag_id, equipment_id, origin):
        codes = []
        for key, expected in ((tag_id, "tag"), (equipment_id, "equipment")):
            role, code = self._identity(key)
            if role != expected:
                raise ClassError(tr('Class {0} belongs to “{1}”. Select a class in “{2}”.')
                                 .format(code, tr(ROLE_NAMES[role]), tr(ROLE_NAMES[expected])))
            codes.append(code)
        if self._db.execute(
            "SELECT 1 FROM installation WHERE tag_id=? AND equipment_id=?", (tag_id, equipment_id)
        ).fetchone():
            raise ClassError(tr('Relationship {0} → {1} already exists.').format(*codes))
        existing = self._db.execute(
            """SELECT t.code,e.code FROM installation i
               JOIN class_record t ON t.id=i.tag_id JOIN class_record e ON e.id=i.equipment_id
               WHERE i.source=? AND i.version=? AND i.record_id=?""",
            (origin.source, origin.version, origin.record_id),
        ).fetchone()
        if existing:
            raise ClassError(tr('This source already defines the relationship {0} → {1}.').format(*existing))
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

    def _draft(self):
        db = self._db
        if db.execute("PRAGMA user_version").fetchone() == (2,):
            db.execute("ALTER TABLE class_record ADD COLUMN retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1))")
            db.execute("""
                CREATE TABLE class_parent(
                    child TEXT PRIMARY KEY REFERENCES class_record(id),
                    parent TEXT NOT NULL REFERENCES class_record(id),
                    CHECK(child<>parent)
                ) STRICT
            """)
            db.execute("""
                CREATE TABLE class_event(
                    seq INTEGER PRIMARY KEY, action TEXT NOT NULL, object_id TEXT NOT NULL,
                    left_id TEXT REFERENCES class_record(id), right_id TEXT REFERENCES class_record(id),
                    changed_at TEXT NOT NULL
                ) STRICT
            """)
            db.execute("PRAGMA user_version=3")

    def _event(self, action, key, left=None, right=None):
        self._db.execute("""
            INSERT INTO class_event(action,object_id,left_id,right_id,changed_at) VALUES(?,?,?,?,?)
        """, (action, key, left, right, datetime.now(timezone.utc).isoformat()))

    def _own(self, key):
        role = self._role(key)
        if not self._db.execute(
            "SELECT 1 FROM class_record WHERE id=? AND source='PROJECT' AND version='DRAFT'", (key,)
        ).fetchone():
            raise ClassError(tr('Source class is immutable. Create a project class.'))
        return role

    def create(self, role, code, name, parent=None):
        self._draft()
        item = self.add(role, code.strip(), name.strip(), Origin("PROJECT", "DRAFT", uuid4().hex))
        self._event("create", item.id)
        if parent is not None:
            self.set_parent(item.id, parent)
        return item

    def set_parent(self, key, parent):
        self._draft()
        role = self._own(key)
        if parent is not None and self._role(parent) != role:
            raise ClassError(tr('Parent and child must have the same role.'))
        parents = dict(self._db.execute("SELECT child,parent FROM class_parent"))
        before = parents.get(key)
        if before == parent:
            return
        path = [key]
        node = parent
        while node is not None:
            if node in path:
                codes = [self._db.execute("SELECT code FROM class_record WHERE id=?", (i,)).fetchone()[0]
                         for i in path + [node]]
                raise ClassError(tr('Hierarchy cycle: ') + " → ".join(codes))
            path.append(node)
            node = parents.get(node)
        self._db.execute("DELETE FROM class_parent WHERE child=?", (key,))
        if parent is not None:
            self._db.execute("INSERT INTO class_parent VALUES(?,?)", (key, parent))
        self._event("parent", key, before, parent)

    def connect(self, tag, equipment):
        self._draft()
        link = self.install(tag, equipment, Origin("PROJECT", "DRAFT", uuid4().hex))
        self._event("connect", link.id, tag, equipment)
        return link

    def disconnect(self, key):
        self._draft()
        pair = self._db.execute("""
            SELECT tag_id,equipment_id FROM installation WHERE id=? AND source='PROJECT' AND version='DRAFT'
        """, (key,)).fetchone()
        if pair is None:
            raise ClassError(tr('No draft relationship. Source relationships are immutable.'))
        self._event("disconnect", key, *pair)
        self._db.execute("DELETE FROM installation WHERE id=?", (key,))

    def retire(self, key):
        self._draft()
        self._own(key)
        data = catalog(self._db)
        labels = {c.id: f"{c.code} · {c.name}" for c in data.classes}
        used = [tr('child class ') + labels[c] for c, p in data.parents if p == key]
        for link in data.installations:
            if key in (link.tag_id, link.equipment_id):
                other = link.tag_id if key == link.equipment_id else link.equipment_id
                used.append(tr('relationship with ') + labels[other])
        if used:
            raise ClassError(tr('Class in use: ') + ", ".join(used))
        self.set_parent(key, None)
        self._db.execute("UPDATE class_record SET retired=1 WHERE id=?", (key,))
        self._event("retire", key)
