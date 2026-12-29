"""Typed project commands. Preview and commit share the same SQLite transaction path."""
from src.i18n import tr
from dataclasses import asdict
import json
from tempfile import TemporaryDirectory

from src.adapters import classes
from src.adapters.projects import ProjectStore, fields, connection
from src.adapters.revisions import publication, events_for
from src.server import retries
from src.server.cancel import checkpoint
from src.model.classes import require_text
from src.model.profiles import settings, targets, DESTINATIONS
from src.model.standard import Attribute, STATES
from src.model.tagging import Block
from src.model.upgrade import retire
from src.server import rdl


def from_edition(office, model, writer, project, edition):
    source = publication(office.store, project, edition)
    writer._draft()
    db = writer._db
    if any(c.role == "general" for c in source.catalog.classes):
        writer.enable_general()
    for c in source.catalog.classes:
        origin = c.origin
        db.execute("""INSERT INTO class_record(id,role,code,original_name,source,version,record_id)
                      VALUES(?,?,?,?,?,?,?)""", (c.id, c.role, c.code, c.name,
                                                origin.source, origin.version, origin.record_id))
    db.executemany("INSERT INTO class_parent VALUES(?,?)", source.catalog.parents)
    for item in source.catalog.installations:
        db.execute("""INSERT INTO installation(id,tag_id,equipment_id,source,version,record_id)
                      VALUES(?,?,?,?,?,?)""", (item.id, item.tag_id, item.equipment_id,
                                                item.origin.source, item.origin.version, item.origin.record_id))
    original = source.model
    for name in ("attributes", "stages", "disciplines", "sources", "assignments", "requirements",
                 "documents", "blocks", "rules", "bindings", "nominations", "profiles", "definitions"):
        setattr(model, name, getattr(original, name))
    model.definitions.pop("composition", None)
    model.definitions.pop("abstract", None)
    title = office.store.open(project).name + " · " + edition
    model.basis = dict(id=project, version=source.event.generation, name=title,
                       checksum=source.checksum, propagate=original.basis.get("propagate", False))
    if original.basis.get("stage"):
        model.basis["stage"] = original.basis["stage"]
    for key, a in model.attributes.items():
        base = original.layers.get(key, {}).get("base", {}).copy()
        if key in original.basis.get("copies", {}):
            base.update(original.basis["copies"][key])
        base.update(value=asdict(a), reason=title)
        model.layers[key] = dict(base=base)


def create(office, user, data, package=None, definitions=None, source=None, composed=None,
           *, sample=False, attempt=None):
    # New projects are private except for the explicitly isolated teaching workspace.
    with TemporaryDirectory(dir=office.root) as tmp:
        stage = ProjectStore(tmp)
        if sample:
            from src.demo import sample_plant
            return install(office, user, stage, sample_plant(stage), attempt)
        if definitions is not None:
            data = dict(name=data["name"], code="")
        elif composed is not None:
            data = dict(data, code="")
        p = stage.create(data["name"], data["code"], data.get("description", ""))
        with stage.edit_standard(p, include_classes=True) as (model, writer):
            model.basis.update(propagate=True, name="Собственная модель", id="LOCAL", version=1)
            model.profiles.update(Synapse=settings({}, "ECMAScript", 2048))
            if composed is not None:
                from src.adapters.composition import materialise
                materialise(model, writer, composed, user, data["reason"])
            elif definitions is not None:
                if source:
                    import dataclasses
                    source_store, key = source
                    original = source_store.read_standard(key)
                    for field in dataclasses.fields(original):
                        setattr(model, field.name, getattr(original, field.name))
                    writer._draft()
                    with connection(source_store.path(key)) as db:
                        if db.execute("PRAGMA user_version").fetchone()[0] >= 9:
                            writer.enable_general()
                        for table in ("class_record", "class_name_change", "installation", "class_parent", "class_event"):
                            if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?",
                                              (table,)).fetchone():
                                continue
                            cursor = db.execute(f"SELECT * FROM {table}")
                            names = ",".join(f'"{col[0].replace(chr(34),chr(34)*2)}"' for col in cursor.description)
                            marks = ",".join("?" for col in cursor.description)
                            writer._db.executemany(f"INSERT INTO {table}({names}) VALUES({marks})",cursor)
                from src.adapters.intrinsic import resolve
                resolve(model, writer, definitions, user)
            elif package is not None:
                from src.exchange.viewer import build_copy
                build_copy(model, writer, package)
            elif data.get("edition"):
                from_edition(office, model, writer, data["project"], data["edition"])
            elif data.get("selection") or data.get("attributes"):
                rdl.inherit(writer, model, data.get("selection",""), data.get("attributes",""),
                            data.get("method","inherit"), user)
        return install(office, user, stage, p, attempt)


def install(office, user, stage, project, attempt):
    dest = office.store.path(project.id)
    office.install_project(stage.path(project.id), dest)
    try:
        grants = [(project.id, user, "editor")]
        if getattr(office, "teaching", False):
            grants += [(project.id, role, role) for role in ("reviewer", "reader")]
        with office.db as db:
            db.executemany("INSERT INTO grants VALUES(?,?,?)", grants)
            return retries.record(db, attempt, dict(id=project.id))
    except Exception:
        dest.unlink(missing_ok=True)
        raise


def table(text):
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        code, sep, value = line.partition("=")
        if not sep or not code.strip() or not value.strip() or code in result:
            raise ValueError(tr('Enter unique rows in the form code=value.'))
        result[code] = value
    return result


def pairs(data, name):
    if name+"Rows" not in data:
        return table(data.get(name, ""))
    rows = json.loads(data[name+"Rows"])
    if not isinstance(rows, list):
        raise ValueError(tr('Check rows.'))
    result = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError(tr('Two fields required per row.'))
        code, label = row
        require_text(code=code, label=label)
        if code in result:
            raise ValueError(tr('Duplicate code ') + code)
        result[code] = label
    return result


def attribute(m, d, user):
    key = d.get("key")
    if d["action"] == "restore":
        m.override(key, d["layer"], None, d["reason"], user)
        return key
    if d["action"] == "removeAttribute":
        retire(m, key)
        m.definitions.pop("attribute/" + key, None)
        return ""
    values = pairs(d, "values") if d["kind"] == "list" else {}
    a = Attribute(**{k: d.get(k, "") for k in Attribute.__dataclass_fields__ if k != "values"},
                  values=values)
    if key in m.layers:
        return m.override(key, d["layer"], a, d["reason"], user)
    return m.save_attribute(a, key or None)


def term(m, d):
    group, key = d["group"], d.get("key")
    terms = {"stages": m.stages, "sources": m.sources, "disciplines": m.disciplines}[group]
    if not key:
        return m.add_term(group, d["name"])
    if key not in terms or key == m.basis.get("stage"):
        raise ValueError(tr('The system base stage is fixed.'))
    if d["action"] == "removeTerm":
        if group == "stages":
            m.remove_stage(key)
        else:
            if any(key in row.values() for row in [*m.assignments.values(), *m.documents.values()]):
                raise ValueError(tr('Remove assignments first.'))
            del terms[key]
    else:
        require_text(name=d["name"])
        if d["name"] in terms.values() and terms[key] != d["name"]:
            raise ValueError(tr('Name already exists.'))
        terms[key] = d["name"]
    return key


def command(m, writer, d, user):
    action, key, reason = d["action"], d.get("key", ""), d["reason"]
    db = writer._db
    if action == "inherit":
        return rdl.inherit(writer, m, d["selection"], d.get("attributes",""), d.get("method","inherit"), user)
    if action == "resolve":
        rdl.resolve(m, d["selection"], reason, user)
        return ""
    if action == "metadata":
        values = fields(d["name"], d["code"], d["description"])
        db.execute("UPDATE project SET name=?,code=?,description=?", values)
    elif action == "policy":
        from src.model.policy import edit
        return edit(m, d)
    elif action == "designSchema":
        from src.model.extensions import design
        return design(m, key, json.loads(d["layout"]))
    elif action == "migrateSchema":
        from src.model.extensions import migrate
        return migrate(m, key, d["schema"])
    elif action == "configuration":
        from src.model.extensions import save
        return save(m, d)
    elif action == "orderTemplate":
        from src.model.naming import reorder
        return reorder(m, key, json.loads(d["positions"]))
    elif action == "register":
        from src.model.registers import edit
        return edit(m, d)
    elif action == "class":
        if not key:
            key = writer.create(d["role"], d["code"], d["name"], d.get("parent") or None).id
        old = next((c for c in classes.catalog(db).classes if c.id == key), None)
        if not old:
            raise ValueError(tr('Class not found.'))
        if old.name != d["name"]:
            writer.rename(key, d["name"], user, reason)
        if old.origin.source == "PROJECT":
            if d["code"] != old.code:
                require_text(code=d["code"])
                db.execute("UPDATE class_record SET code=? WHERE id=?", (d["code"].strip(), key))
            writer.set_parent(key, d.get("parent") or None)
        if "sortOrder" in d:
            order = d["sortOrder"].strip()
            if order and (not order.isascii() or not order.isdecimal() or int(order) > 2147483647):
                raise ValueError(tr("Enter a non-negative sort order."))
            meta = dict(abstract=d.get("abstract") == "yes", obsolete=d.get("obsolete") == "yes",
                        sortOrder=int(order) if order else None, classification=d.get("classification", "").strip())
            if d.get("cycle"):
                meta["cycle"] = d["cycle"]
            if meta.get("cycle") or meta["abstract"] or meta["obsolete"] or meta["classification"] or order:
                m.definitions["class/" + key] = meta
            else:
                m.definitions.pop("class/" + key, None)
    elif action == "retire":
        writer.retire(key)
        m.definitions.pop("class/" + key, None)
        return ""
    elif action == "connect":
        return writer.connect(d["tag"], d["equipment"]).id
    elif action == "disconnect":
        writer.disconnect(key)
    elif action in ("permissible", "constraints"):
        from src.model.permissible import edit
        return edit(m, classes.catalog(db), d)
    elif action in ("attribute", "restore", "removeAttribute"):
        return attribute(m, d, user)
    elif action in ("term", "removeTerm"):
        return term(m, d)
    elif action == "assignment":
        if d["stage"] == m.basis.get("stage"):
            raise ValueError(tr('Select a project stage.'))
        m.assign(d["attr"], d["stage"], d["discipline"], d["source"])
    elif action == "range":
        stage = d["stage"]
        catalog = classes.catalog(db)
        objects, attrs = d["objects"].split(","), d["columns"].split(",")
        if (stage == m.basis.get("stage") or stage not in m.stages or
                len(objects)*len(attrs) > 1000 or len(set(objects)) != len(objects) or
                len(set(attrs)) != len(attrs) or not set(attrs) <= m.attributes.keys() or
                not set(objects) <= {c.id for c in catalog.classes}):
            raise ValueError(tr("Invalid matrix selection. Select up to 1000 cells."))
        for obj in objects:
            for attr in attrs:
                cell = "/".join((obj, attr, stage))
                old = m.requirements.get(cell, {})
                if old.get("local") or "rdl" in old or old.get("state") == d["state"]:
                    continue
                m.decide(cell, d["state"], reason, local=False, author=user, catalog=catalog)
                if old.get("copied"):
                    m.requirements[cell]["copied"] = old["copied"]
    elif action == "requirement":
        if d["stage"] == m.basis.get("stage"):
            raise ValueError(tr('Specify a project stage to edit.'))
        if d.get("discipline") or d.get("source"):
            m.assign(d["attr"], d["stage"], d["discipline"], d["source"])
        objects = set(d["obj"].split(","))
        catalog = classes.catalog(db)
        valid = {c.id for c in catalog.classes}
        for obj in objects:
            cell = "/".join((obj, d["attr"], d["stage"]))
            if obj not in valid:
                raise ValueError(tr('Select a class.'))
            if len(objects)>1 and m.requirements.get(cell, {}).get("local") and d.get("replace")!="yes":
                continue
            copied = m.requirements.get(cell,{}).get("copied")
            m.decide(cell, d["state"], reason, local=len(objects)==1, author=user,
                     evidence=d.get("evidence"), criticality=d.get("criticality"), catalog=catalog)
            if copied:
                m.requirements[cell]["copied"] = copied
    elif action == "document":
        m.require_document(d["obj"], d["document"], d["stage"], d["discipline"], reason)
        if d["state"] not in STATES:
            raise ValueError(tr('Check document status.'))
        m.documents["/".join((d["obj"], d["document"], d["stage"]))]["state"] = d["state"]
    elif action == "block":
        return m.save_block(Block(d["name"], d.get("attr", ""), d.get("regex", "")), key or None)
    elif action == "rule":
        return m.save_rule(d["name"], d["order"].split(","), key or None)
    elif action == "bind":
        m.bind(d["obj"], d["attr"], d["codes"].splitlines(), d["enabled"] == "yes")
    elif action == "nominate":
        m.nominate(classes.catalog(db), d["obj"], d["rule"] or None, reason)
    elif action == "attachMask":
        m.attach_mask(classes.catalog(db), d["obj"], d["rule"], reason)
    elif action == "detachMask":
        m.detach_mask(d["obj"], d["rule"])
    elif action == "profile":
        if d["destination"] not in DESTINATIONS:
            raise ValueError(tr('Choose a recipient.'))
        config = settings(pairs(d, "mappings"), d["dialect"], int(d["limit"]))
        if config["mappings"].keys() - targets(m, classes.catalog(db)).keys():
            raise ValueError(tr('Missing field reference.'))
        if d["dialect"] == "ECMAScript" and (d["destination"] != "Synapse" or config["limit"] > 2048):
            raise ValueError(tr('ECMAScript is available only in the basic format, up to 2048 characters.'))
        m.profiles[d["destination"]] = config
    elif action == "delete":
        group = d["group"]
        rows = {"rules": m.rules, "blocks": m.blocks, "bindings": m.bindings,
                "assignments": m.assignments, "requirements": m.requirements,
                "documents": m.documents, "profiles": m.profiles}[group]
        if group == "requirements" and "rdl" in rows[key]:
            raise ValueError(tr('Cannot delete source property CFIHOS.'))
        del rows[key]
        if group == "assignments" and any(k.endswith("/" + key) and
                v["state"] in ("optional", "required") for k, v in m.requirements.items()):
            raise ValueError(tr('Assignment used in matrix.'))
    else:
        raise ValueError(tr('Unknown operation.'))
    return key


def contents(model, catalog):
    return {**json.loads(model.encode()), "classes": {c.id: asdict(c) for c in catalog.classes},
            "parents": dict(catalog.parents), "relations": {i.id: asdict(i) for i in catalog.installations}}


def snapshot(model, db):
    data = contents(model, classes.catalog(db))
    data["metadata"] = dict(db.execute("SELECT 'project',name||char(10)||code||char(10)||description FROM project"))
    return data


def differences(before, after):
    result = {}
    for group in before.keys() | after.keys():
        a, b = before.get(group, {}), after.get(group, {})
        for k in a.keys() | b.keys():
            if a.get(k) != b.get(k):
                result.setdefault(group, {})[k] = dict(before=a.get(k), after=b.get(k))
    return result


def names(data):
    titles = {}
    for group in ("stages", "disciplines", "sources"):
        titles.update(data.get(group, {}))
    for group in ("blocks", "rules"):
        titles.update({k: v["name"] for k,v in data.get(group, {}).items()})
    for k, a in data["attributes"].items():
        titles[k] = a["code"] + " · " + a["ru"]
    roles = {"tag": tr('Position'), "equipment": tr('Equipment'), "document": tr('Document'), "general": tr("General")}
    for k, c in data["classes"].items():
        title = (c.get("change") or {}).get("name") or c["original_name"]
        titles[k] = " · ".join([roles[c["role"]], c["code"], title])
    for k, relation in data["relations"].items():
        titles[k] = titles[relation["tag_id"]] + " → " + titles[relation["equipment_id"]]
    return titles


def fields_changed(a, b, path=()):
    if a == b:
        return
    if (a is None or isinstance(a, dict)) and (b is None or isinstance(b, dict)) and (a or b):
        a, b = a or {}, b or {}
        for key in sorted(a.keys() | b.keys()):
            yield from fields_changed(a.get(key), b.get(key), (*path, key))
    else:
        yield dict(path=path, before=a, after=b)


def edition_names(content):
    """Index display names by stable model keys, keeping language and role separate."""
    for key, row in content["classes"].items():
        yield ("classes", key, "name"), (row.get("change") or {}).get("name") or row["original_name"]
    for key, row in content["attributes"].items():
        for field in ("ru", "en"):
            if row.get(field):
                yield ("attributes", key, field), row[field]
        for code, title in row.get("values", {}).items():
            yield ("attributes", key, "values/" + code), title
    for group in ("rules", "blocks"):
        for key, row in content.get(group, {}).items():
            yield (group, key, "name"), row["name"]
    for group in ("disciplines", "sources", "stages"):
        for key, name in content.get(group, {}).items():
            yield (group, key, "name"), name


def edition_renames(before, after, origin, target):
    old, new = dict(edition_names(before)), dict(edition_names(after))
    titles = names(after)
    for identity in sorted(old.keys() & new.keys()):
        if old[identity] == new[identity]:
            continue
        group, key, field = identity
        yield dict(group=group, key=key, title=titles[key], field=field,
                   origin=origin, target=target, before=old[identity], after=new[identity])


def compare_editions(store, project, edition, against):
    def read(revision):
        if revision:
            item = publication(store, project, revision)
            return contents(item.model, item.catalog)
        return contents(store.read_standard(project), store.read_classes(project))
    if not edition:
        raise ValueError(tr('Select source publication.'))
    old, new = read(edition), read(against)
    report = compare_contents(old, new)
    revisions = [e.revision for e in events_for(store, store.open(project)) if e.state == "published"] + [""]
    start, end = revisions.index(edition), revisions.index(against)
    direction = 1 if start < end else -1
    trail = []
    prior = old
    for i in range(start, end, direction):
        checkpoint()
        following = revisions[i + direction]
        current = new if following == against else read(following)
        trail.extend(edition_renames(prior, current, revisions[i], following))
        prior = current
    report["renames"] = trail
    return report


def compare_contents(old, new):
    titles = names(old) | names(new)
    diff = differences(old, new)
    diff.pop("rule_history", None)
    rows = []
    for group, changes in sorted(diff.items()):
        for key, change in sorted(changes.items()):
            a, b = change["before"], change["after"]
            label = " / ".join(titles.get(k, k) for k in key.split("/"))
            rows.append(dict(group=group, key=key, title=label,
                             kind="added" if a is None else "removed" if b is None else "changed",
                             fields=list(fields_changed(a, b))))
    return dict(rows=rows, titles=titles if rows else {})


def branch_changes(model, previous, catalog, key, labels):
    from src.model.tagging import ancestors

    def inherited(tree, obj):
        path = ancestors(tree, obj)
        result = {"↑": " / ".join(labels[k] for k in reversed(path[1:]))}
        for parent in path:
            for field, row in model.definitions.items():
                if field.startswith("property/" + parent + "/"):
                    attr = field.split("/")[2]
                    result.setdefault(model.attributes[attr].code, labels[parent])
            if parent != obj and not model.basis.get("propagate"):
                continue
            for group in (model.requirements, model.documents):
                for cell, row in group.items():
                    owner, item, stage = cell.split("/")
                    if owner == parent:
                        name = labels[item] if item in labels else model.attributes[item].code
                        result.setdefault(name + " · " + model.stages[stage],
                                          labels[parent] + " · " + tr(STATES[row["state"]]))
        return result

    for_object = []
    for obj in labels:
        if key not in ancestors(catalog, obj):
            continue
        old, new = inherited(previous, obj), inherited(catalog, obj)
        for field in sorted(old.keys() | new.keys()):
            if old.get(field) != new.get(field):
                for_object.append(f"{labels[obj]} · {field} · {old.get(field) or '—'} → {new.get(field) or '—'}")
    return for_object
