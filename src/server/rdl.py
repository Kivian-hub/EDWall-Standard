"""Select active CFIHOS classes by exact record identity. The release stays read-only."""
from collections import defaultdict
from contextlib import closing
from dataclasses import asdict, replace
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sqlite3

from src.adapters.catalog import read_card, read_index
from src.model.classes import Origin
from src.model.standard import Attribute

LIBRARY = Path("D:/Soma/.local/library/cfihos-2.0.0.sqlite")
HASH = "32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318"
VERSION = "2.0.0"
STAGE = "CFIHOS · без стадии"


def database():
    if not LIBRARY.is_file():
        raise ValueError("Установите локальную библиотеку CFIHOS Extended 2.0.0.")
    return closing(sqlite3.connect(LIBRARY.as_uri() + "?mode=ro&immutable=1", uri=True))


@lru_cache(maxsize=1)
def load(stamp):
    with LIBRARY.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASH:
            raise ValueError("Библиотека CFIHOS отличается от проверенной редакции.")
    with database() as db:
        index = read_index(db)
        choices = defaultdict(dict)
        for key, raw in db.execute("""
                SELECT l.dst,r.raw FROM record r JOIN link l ON r.uid=l.src AND l.field='B'
                WHERE r.sheet='property picklist value' AND r.status='STANDARD'"""):
            v = json.loads(raw)
            choices[key][v[2]] = v[3] if v[3] and v[3].strip() else v[2]
        names = defaultdict(list)
        for uid, raw in db.execute("""
                SELECT uid,raw FROM record WHERE sheet='property picklist' AND status='STANDARD'"""):
            code, name, *_ = json.loads(raw)
            names[name.casefold()].append(dict(code=code, name=name, values=choices.get(uid, {})))
        props, suggestions = {}, {}
        for uid, raw, ref in db.execute("""
                SELECT r.uid,r.raw,l.dst FROM record r LEFT JOIN link l ON r.uid=l.src AND l.field='G'
                WHERE r.sheet='property' AND r.status='STANDARD'"""):
            v = json.loads(raw)
            values = choices[ref] if ref else {}
            if v[3] == "Boolean":
                values = {"true": "Да", "false": "Нет"}
            props[uid] = (v, values)
            if v[6] and not ref and not values:
                matches = names[v[6].casefold()]
                if len(matches) == 1 and matches[0]["values"]:
                    suggestions[uid] = dict(source=v[6], **matches[0])
        links = defaultdict(list)
        for obj, attr, sheet, raw, row in db.execute("""
                SELECT a.dst,b.dst,r.sheet,r.raw,r.source_row FROM record r
                JOIN link a ON r.uid=a.src AND a.field='AB'
                JOIN link b ON r.uid=b.src AND b.field='C'
                WHERE r.sheet IN ('tag class property','equipment class property')
                AND r.status='STANDARD'"""):
            v = json.loads(raw)
            offset = 3 if sheet == "tag class property" else 5
            links[obj].append((attr, v[offset], v[offset+1], f"{sheet} · {row}"))
        pairs = db.execute("""
                SELECT r.uid,a.dst,b.dst FROM record r
                JOIN link a ON r.uid=a.src AND a.field='A'
                JOIN link b ON r.uid=b.src AND b.field='B'
                WHERE r.sheet='tag equipment class relationshi' AND r.status='STANDARD'""").fetchall()
    return index, props, links, pairs, suggestions


def library():
    if not LIBRARY.is_file():
        raise ValueError("Нет локальной библиотеки CFIHOS Extended 2.0.0.")
    return load(LIBRARY.stat().st_mtime_ns)


def proposals(model):
    _, props, _, _, suggestions = library()
    result = {}
    for key, proposal in suggestions.items():
        chain = model.layers.get(key, {})
        base = chain.get("base", {})
        if (set(chain) == {"base"} and base.get("unresolved")
                and base.get("picklist") == proposal["source"]
                and model.attributes[key].code == props[key][0][0]
                and model.attributes[key].kind == "text"):
            result[key] = proposal
    return result


def resolve(model, selection, reason, user):
    available = proposals(model)
    chosen = selection.split(",")
    lookup = {k + ":" + row["code"]: k for k, row in available.items()}
    if len(set(chosen)) != len(chosen) or set(chosen) - lookup.keys():
        raise ValueError("Выберите доступные пары атрибутов и списков без повторов.")
    for pair in chosen:
        key = lookup[pair]
        row = available[key]
        note = f"{reason} · CFIHOS {VERSION} · {row['source']} → {row['name']} ({row['code']})"
        value = replace(model.attributes[key], kind="list", values=row["values"].copy())
        model.override(key, "project", value, note, user)


def browse(data):
    index, props, links, _, _ = library()
    if data["op"] == "library":
        return dict(items=[dict(uid=c.uid, name=c.name, ru=c.ru, code=c.code, parent=c.parent,
                                role=c.role, count=len(links[c.uid])) for c in index.find("")],
                    properties=len(props))
    uid = data["uid"]
    with database() as db:
        return dict(item=asdict(index.items[uid]), **asdict(read_card(db, index, uid)))


def inherit(writer, model, selected):
    index, props, links, pairs, _ = library()
    all_classes = selected == "*"
    wanted = {c.uid for c in index.find("")} if all_classes else set(selected.split(","))
    for uid in list(wanted):
        if uid not in index.items or index.items[uid].archived:
            raise ValueError("Выберите действующий класс CFIHOS.")
        wanted.update(c.uid for c in index.ancestors(uid))
    if model.basis.get("id") not in (None, "LOCAL", "CFIHOS"):
        raise ValueError("У проекта уже есть другая основа.")
    model.basis.update(id="CFIHOS", version=VERSION, name="CFIHOS Extended", checksum=HASH)
    db = writer._db
    writer._draft()
    known = {record: key for key, record in db.execute(
        "SELECT id,record_id FROM class_record WHERE source='CFIHOS'")}
    added = []
    for uid in sorted(wanted - known.keys()):
        c = index.items[uid]
        item = writer.add(c.role, c.code, c.title, Origin("CFIHOS", VERSION, uid))
        known[uid] = item.id
        added.append(uid)
    for uid in added:
        parent = index.items[uid].parent
        if parent:
            db.execute("INSERT INTO class_parent VALUES(?,?)", (known[uid], known[parent]))
    existing = set(db.execute("SELECT tag_id,equipment_id FROM installation"))
    for rid, left, right in pairs:
        if left in known and right in known and (known[left], known[right]) not in existing:
            writer.install(known[left], known[right], Origin("CFIHOS", VERSION, rid))
    fields = set(props) if all_classes else {k for uid in added for k, *_ in links[uid]}
    if not added and fields <= model.layers.keys():
        raise ValueError("Выбранные классы уже есть в модели.")
    units = defaultdict(set)
    for uid in links:
        for attr, si, *_ in links[uid]:
            if si:
                units[attr].add(si)
    codes = {a.code for a in model.attributes.values()}
    for key in sorted(fields - model.layers.keys()):
        v, values = props[key]
        if v[0] in codes or key in model.attributes:
            raise ValueError("Конфликт с проектным атрибутом " + v[0])
        kind = "list" if values else "decimal" if v[3] == "Number" else "text"
        quantity = "CFIHOS · " + (v[5] or "Number") if kind == "decimal" else ""
        unit = next(iter(units[key])) if quantity and len(units[key]) == 1 else ""
        a = Attribute(v[0], v[1], v[2], en=v[1], english=v[2], kind=kind,
                      values=values, quantity=quantity, unit=unit)
        model.attributes[key] = a
        model.layers[key] = {"base": dict(value=asdict(a), reason="CFIHOS 2.0.0 · " + v[0],
                                           datatype=v[3], width=v[4], dimension=v[5], picklist=v[6],
                                           unresolved=bool(v[6] and not values))}
    stage = model.basis.get("stage")
    if not stage:
        stage = model.add_term("stages", STAGE)
        model.basis["stage"] = stage
    for uid in added:
        for attr, si, imperial, source in links[uid]:
            cell = "/".join((known[uid], attr, stage))
            model.decide(cell, "undetermined", source, local=False, author="CFIHOS")
            model.requirements[cell]["rdl"] = dict(si=si, imperial=imperial, source=source)
    return known[min(wanted)] if all_classes else known[selected.split(",")[0]]
