"""Read the class browser from the sealed release. Only exact links are followed."""
from src.i18n import tr

import json
from dataclasses import dataclass

from src.model.classes import ClassIndex, LibraryClass
try:
    from src.model.ru import DEFINITIONS, NAMES
except ModuleNotFoundError as exc:
    if exc.name != "src.model.ru":
        raise
    # The candidate without a bundled reference also omits its class translations.
    DEFINITIONS, NAMES = {}, {}

COMMON = "tag or equipment class"
ASSIGN = "tag or equip class src standard"
REQUIREMENT = "src standard doc and data req"
PAIR = "tag equipment class relationshi"
ROLES = {"tag": tr('Tag'), "equipment": tr('Equipment'), "document": tr('Document'), "general": tr("General")}


@dataclass(frozen=True)
class Row:
    cells: tuple[str, ...]
    source: str
    detail: str = ""
    target: str = ""
    archived: bool = False


@dataclass
class Card:
    properties: list[Row]
    relations: list[Row]
    documents: list[Row]


def read_index(db):
    version = db.execute("SELECT json_extract(body,'$.files.\"C-ST-001\".version') FROM manifest "
                         "WHERE name='profile'").fetchone()
    if version != ("2.0.0",):
        raise ValueError(tr('Expected library CFIHOS Extended 2.0.0.'))
    records = db.execute("""
        SELECT c.uid,c.role,c.code,c.name,c.status,c.sheet,c.source_row,r.raw,
               base.uid,base.raw,base.source_row,parent.dst
        FROM classes c JOIN record r ON r.uid=c.uid
        LEFT JOIN link l ON l.src=c.uid AND l.field='AB'
        LEFT JOIN record base ON base.uid=l.dst
        LEFT JOIN link parent ON parent.src=base.uid AND parent.field='D'
    """).fetchall()
    by_role = {(r[1], r[8]): r[0] for r in records if r[8]}
    entries = []
    for uid, role, code, name, status, sheet, number, raw, common, definition, line, parent in records:
        doc = role == "document"
        values = json.loads(raw if doc else definition)
        entries.append(LibraryClass(uid, role, code, name, status, sheet, number,
                                    by_role[role, parent] if parent else None, NAMES.get(code, ""),
                                    values[3] or "", common, line, values[1] if doc else ""))
    if not entries:
        raise ValueError(tr('Library contains no classes.'))
    return ClassIndex(entries)


def incoming(db, uid, field, sheet, target_field="", include_archived=False):
    # Start at the incoming link index. Scanning a whole sheet for each condition is costly.
    rows = db.execute("""
        SELECT r.uid,r.source_row,r.raw,r.status,t.uid,t.raw,t.status,t.source_row
        FROM link l CROSS JOIN record r ON r.uid=l.src
        LEFT JOIN link other ON other.src=r.uid AND other.field=?
        LEFT JOIN record t ON t.uid=other.dst
        WHERE l.dst=? AND l.field=? AND r.sheet=?
        ORDER BY r.source_row
    """, (target_field, uid, field, sheet))
    for rid, number, raw, status, target, data, target_status, line in rows:
        archived = "TERMINATED" in (status, target_status)
        if include_archived or not archived:
            yield rid, f"{sheet} · {number}", json.loads(raw), target, json.loads(data) if data else (), line, archived


def properties(db, item, archive):
    sheet = item.sheet + " property"
    for _, src, values, _, prop, line, old in incoming(db, item.uid, "AB", sheet, "C", archive):
        si, imperial = values[3:5] if item.role == "tag" else values[5:7]
        code, _, definition, datatype, _, _, picklist = prop[:7]
        extra = [definition, tr('Imperial · ') + imperial if imperial else "",
                 tr('List · ') + picklist if picklist else ""]
        yield Row((values[2], datatype or "—", si or "—", code),
                  f"{src}   /   property · {line}", "    ".join(x for x in extra if x), archived=old)


def relations(db, index, item, archive):
    def related(target, kind, source, detail="", old=False):
        return Row((target.title, kind, target.code), source, detail or target.name,
                   target.uid, old or target.archived)

    if item.role == "document":
        for _, src, v, _, _, _, old in incoming(db, item.uid, "DE", "discipline document type", "", archive):
            yield Row((v[5] or v[2], tr('Discipline'), v[2]), src, v[9] or v[7] or "", archived=old)
        return
    if item.parent:
        yield related(index.items[item.parent], tr('Parent'), f"{COMMON} · {item.common_row}")
    for child in index.items.values():
        if child.parent == item.uid and (archive or not child.archived):
            yield related(child, tr('Child class'), f"{COMMON} · {child.common_row}")
    here, there = ("A", "B") if item.role == "tag" else ("B", "A")
    for _, src, v, other, _, _, old in incoming(db, item.uid, here, PAIR, there, archive):
        target = index.items[other]
        yield related(target, ROLES[target.role], src, v[2], old)
    for _, src, v, _, standard, _, old in incoming(db, item.common, "B", ASSIGN, "A", archive):
        yield Row((v[0], tr('Standard'), standard[0]), src, standard[2] or "", archived=old)


def document_row(db, rid, src, values, standard, target, doc, group, old, archive):
    details = [values[5] or values[4] or ""]
    if group:
        details.append(tr('Condition group · ') + group)
    conditions = incoming(db, rid, "BC", "src stnd doc and data req cond", "D", archive)
    for _, where, cond, _, _, _, _ in conditions:
        details.append(f"{cond[3]} {cond[4] or ''} · {cond[5]} ({where})")
    return Row((values[3] or values[2], standard, values[2], doc[2] if doc else "—"),
               src, "\n".join(x for x in details if x), target or "", old)


def documents(db, item, archive):
    if item.role == "document":
        for rid, src, v, _, _, _, old in incoming(db, item.uid, "L", REQUIREMENT, "B", archive):
            yield document_row(db, rid, src, v, v[1], "", (), None, old, archive)
        return
    for _, origin, assignment, standard, _, _, archived in incoming(db, item.common, "B", ASSIGN, "A", archive):
        for rid, src, v, target, doc, _, old in incoming(db, standard, "B", REQUIREMENT, "L", archive):
            yield document_row(db, rid, f"{src}   /   {origin}", v, v[1], target, doc, assignment[2],
                               archived or old, archive)


def read_card(db, index, uid, include_archived=False):
    item = index.items[uid]
    props = [] if item.role == "document" else list(properties(db, item, include_archived))
    return Card(props, list(relations(db, index, item, include_archived)),
                list(documents(db, item, include_archived)))
