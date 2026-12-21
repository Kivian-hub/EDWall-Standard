"""Select active CFIHOS classes by exact record identity. The release stays read-only."""
from src.i18n import tr
from collections import defaultdict
from contextlib import closing
from dataclasses import asdict, replace
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from src.adapters.catalog import read_card, read_index
from src.adapters.projects import ProjectStore
from src.model.classes import Origin
from src.model.standard import Attribute

LOCAL = Path(__file__).resolve().parents[2] / ".local"
BUNDLED = Path(__file__).resolve().with_name("cfihos-2.0.0.sqlite")
LIBRARY = LOCAL / "library" / BUNDLED.name
if BUNDLED.is_file():
    LIBRARY = BUNDLED
elif getattr(sys, "frozen", False):
    external = Path(sys.executable).resolve().parent / ".local/library" / BUNDLED.name
    if external.is_file() or not LIBRARY.is_file():
        LIBRARY = external
HASH = "32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318"
VERSION = "2.0.0"
STAGE = "CFIHOS · без стадии"
REFERENCE = "cfihos-2.0.0"


def database():
    if not LIBRARY.is_file():
        raise ValueError(tr('Install the local library for CFIHOS Extended 2.0.0.'))
    return closing(sqlite3.connect(LIBRARY.as_uri() + "?mode=ro&immutable=1", uri=True))


@lru_cache(maxsize=1)
def load(stamp):
    with LIBRARY.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASH:
            raise ValueError(tr('Library CFIHOS differs from the verified revision.'))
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
        raise ValueError(tr('Missing local library for CFIHOS Extended 2.0.0.'))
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
    for key, source in model.basis.get("copies", {}).items():
        a = model.attributes.get(key)
        if (source.get("unresolved") and a and a.kind == "text" and source["uid"] in suggestions
                and a.code == source["code"] + "-LOCAL" and not a.example and not a.length):
            result[key] = suggestions[source["uid"]]
    return result


def resolve(model, selection, reason, user):
    available = proposals(model)
    chosen = selection.split(",")
    lookup = {k + ":" + row["code"]: k for k, row in available.items()}
    if len(set(chosen)) != len(chosen) or set(chosen) - lookup.keys():
        raise ValueError(tr('Select available attribute and list pairs without duplicates.'))
    for pair in chosen:
        key = lookup[pair]
        row = available[key]
        note = f"{reason} · CFIHOS {VERSION} · {row['source']} → {row['name']} ({row['code']})"
        value = replace(model.attributes[key], kind="list", values=row["values"].copy())
        if key in model.layers:
            model.override(key, "project", value, note, user)
        else:
            model.save_attribute(value, key)
            model.basis["copies"][key].update(decision=note, decided_by=user)


def browse(data):
    index, props, links, _, _ = library()
    if data["op"] == "library":
        return dict(items=[dict(uid=c.uid, name=c.name, ru=c.ru, code=c.code, parent=c.parent,
                                role=c.role, count=len(links[c.uid]),
                                fields=[a for a,*_ in links[c.uid]]) for c in index.find("")],
                    properties=len(props), attributes=[dict(uid=k,code=v[0],name=v[1],ru="")
                                                       for k,(v,_) in props.items()])
    uid = data["uid"]
    with database() as db:
        return dict(item=asdict(index.items[uid]), **asdict(read_card(db, index, uid)))


def inherit(writer, model, selected, attributes="", method="inherit", author=""):
    index, props, links, pairs, _ = library()
    if method not in ("inherit", "copy"):
        raise ValueError(tr('Select transfer or inheritance.'))
    copy = method == "copy"
    all_classes = selected == "*"
    wanted = {c.uid for c in index.find("")} if all_classes else set(filter(None, selected.split(",")))
    extra = set(filter(None, attributes.split(",")))
    if extra - props.keys() or not (wanted or extra):
        raise ValueError(tr('Select active classes or attributes from CFIHOS.'))
    for uid in list(wanted):
        if uid not in index.items or index.items[uid].archived:
            raise ValueError(tr('Select an active class from CFIHOS.'))
        wanted.update(c.uid for c in index.ancestors(uid))
    if not copy:
        if model.basis.get("id") not in (None, "LOCAL", "CFIHOS"):
            raise ValueError(tr('Project already has a different base. Use independent transfer.'))
        if model.basis.get("id")=="CFIHOS" and model.basis.get("checksum") != HASH:
            raise ValueError(tr('Different revision of CFIHOS. Compare bases first.'))
        model.basis.update(id="CFIHOS", version=VERSION, name="CFIHOS Extended", checksum=HASH)
    db = writer._db
    writer._draft()
    copies = model.basis.setdefault("copies", {}) if copy else {}
    def provenance(key, uid, code, group, **metadata):
        copies[key] = dict(uid=uid, code=code, group=group, version=VERSION, author=author,
                           checksum=HASH, **metadata)
    if copy:
        active = {key for key, in db.execute("SELECT id FROM class_record WHERE retired=0")}
        known = {r["uid"]: k for k,r in copies.items() if k in active and r["group"]=="classes"}
    else:
        known = {record: key for key, record in db.execute(
            "SELECT id,record_id FROM class_record WHERE source='CFIHOS'")}
    added = []
    for uid in sorted(wanted - known.keys()):
        c = index.items[uid]
        if copy:
            item = writer.create(c.role, c.code + "-LOCAL", c.title)
            provenance(item.id, uid, c.code, "classes")
        else:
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
            if copy:
                if left in added or right in added:
                    writer.connect(known[left], known[right])
            else:
                writer.install(known[left], known[right], Origin("CFIHOS", VERSION, rid))
    fields = set(props) if all_classes else extra | {k for uid in added for k, *_ in links[uid]}
    mapped = ({r["uid"]: k for k,r in copies.items() if k in model.attributes and r["group"]=="attributes"}
              if copy else {k:k for k in model.layers})
    if not added and fields <= mapped.keys():
        raise ValueError(tr('Selected items already exist in this model.'))
    units = defaultdict(set)
    for uid in links:
        for attr, si, *_ in links[uid]:
            if si:
                units[attr].add(si)
    codes = {a.code for a in model.attributes.values()}
    for key in sorted(fields - mapped.keys()):
        v, values = props[key]
        code = v[0] + ("-LOCAL" if copy else "")
        target = uuid4().hex if copy else key
        if code in codes or target in model.attributes:
            raise ValueError(tr('Project attribute conflict ') + code)
        codes.add(code)
        kind = "list" if values else "decimal" if v[3] == "Number" else "text"
        quantity = "CFIHOS · " + (v[5] or "Number") if kind == "decimal" else ""
        unit = next(iter(units[key])) if quantity and len(units[key]) == 1 else ""
        a = Attribute(code, v[1], v[2], en=v[1], english=v[2], kind=kind,
                      values=values.copy(), quantity=quantity, unit=unit)
        mapped[key] = target
        model.attributes[target] = a
        if copy:
            provenance(target, key, v[0], "attributes", unresolved=bool(v[6] and not values),
                       datatype=v[3], width=v[4], dimension=v[5], picklist=v[6])
            continue
        model.layers[key] = {"base": dict(value=asdict(a), reason="CFIHOS 2.0.0 · " + v[0],
                                           datatype=v[3], width=v[4], dimension=v[5], picklist=v[6],
                                           unresolved=bool(v[6] and not values))}
    stage_key = "copy_stage" if copy else "stage"
    stage = model.basis.get(stage_key)
    if added and stage not in model.stages:
        stage = model.add_term("stages", "Перенос CFIHOS · без стадии" if copy else STAGE)
        model.basis[stage_key] = stage
    for uid in added:
        for attr, si, imperial, source in links[uid]:
            cell = "/".join((known[uid], mapped[attr], stage))
            model.decide(cell, "undetermined", source, local=copy, author=author if copy else "CFIHOS")
            model.requirements[cell]["copied" if copy else "rdl"] = dict(si=si, imperial=imperial, source=source)
    if not wanted:
        return ""
    return known[min(wanted)] if all_classes else known[next(filter(None,selected.split(",")))]


@lru_cache(maxsize=1)
def reference(stamp):
    """A read-only projection. No grants, projects or data are added to the installation."""
    with TemporaryDirectory() as temp:
        store = ProjectStore(temp)
        project = store.create("CFIHOS Extended")
        with store.edit_standard(project, include_classes=True) as (model, writer):
            model.basis["propagate"] = True
            inherit(writer, model, "*")
        catalog = asdict(store.read_classes(project.id))
        # The public keys of the reference are the source UIDs, even after restart.
        keys = {c["id"]:c["origin"]["record_id"] for c in catalog["classes"]}
        for c in catalog["classes"]:
            c["id"] = keys[c["id"]]
        catalog["parents"] = [(keys[a],keys[b]) for a,b in catalog["parents"]]
        for row in catalog["installations"]:
            row.update(id=row["origin"]["record_id"], tag_id=keys[row["tag_id"]],
                       equipment_id=keys[row["equipment_id"]])
        model.stages = {REFERENCE: STAGE}
        model.basis["stage"] = REFERENCE
        requirements = {}
        for cell, row in model.requirements.items():
            obj, attr, _ = cell.split("/")
            requirements["/".join((keys[obj],attr,REFERENCE))] = row
        model.requirements = requirements
        return json.loads(model.encode()), catalog
