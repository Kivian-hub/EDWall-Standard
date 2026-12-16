"""Resolve intrinsic definitions using project IDs. Preserve the original worksheets."""
from src.adapters import classes
from src.model.registers import path, record, SHEETS
from src.i18n import tr
from src.model.standard import Attribute
from src.model.permissible import ROLES
from src.exchange.ism import ROLES as CONCEPTS

CONCEPT = dict(zip(CONCEPTS, ROLES))


def resolve(model, writer, tables):
    db = writer._db
    existing = {(c.role, c.code): c for c in classes.catalog(db).classes}
    attrs = {a.code: key for key, a in model.attributes.items()}
    keys = {}
    definitions = model.definitions
    base = definitions.get("ism", {})

    def rows(name):
        return tables.get("ISM " + name, ())

    def conflict(code):
        raise ValueError(tr("Conflicting project definition: ") + code)

    def assign(path, data):
        if path in definitions and definitions[path] != data:
            conflict(path)
        definitions[path] = data

    def related(key, row):
        variants = {}
        thresholds = {}
        for field, value in row.items():
            name, _, suffix = field.partition(" ")
            if not suffix:
                continue
            if name in ("Name", "Description"):
                variants.setdefault(suffix, {})[name] = value
            if name in ("Discipline", "Presence"):
                thresholds.setdefault(suffix, {})[name] = value
        for culture, data in variants.items():
            ref = path("culture", culture)
            if ref not in definitions:
                assign(ref, record("culture", culture, {}))
            code = key + "/" + culture
            assign(path("translation", code), record("translation", code, dict(data, Target=key, Culture=ref)))
        for level, data in thresholds.items():
            code = key + "/" + level
            assign(path("gate", code), record("gate", code, dict(data, Target=key, Level=path("level", level))))

    for sheet, group in SHEETS.items():
        for row in rows(sheet):
            code = row["Id"]
            data = row.copy()
            section = group
            if group == "allowed":
                data.update(Measure=path("measure", row["Class_Id"]), Unit=path("unit", code))
                code = data["Measure"] + "/" + data["Unit"]
            if group == "enumeration" and "|" in code:
                section = "item"
                parent, _, local = code.rpartition("|")
                data.update(Parent=path("item" if "|" in parent else "enumeration", parent), Code=local)
            if group == "cycle":
                data.update(Role=CONCEPT.get(row.get("Concept", "Functional")),
                            Levels=[path("level", k.strip()) for k in row.get("MaturityLevels", "").split(",")]
                            if row.get("MaturityLevels") else [])
            key = path(section, code)
            assign(key, record(section, code, data))
            related(key, row)

    for name, old in base.items():
        if name != "ISM Taxonomies" and name[4:] not in SHEETS and (not name.endswith((" Classes", " Attributes")) or name.startswith("ISM ANWH")):
            continue
        if any(row not in tables.get(name, ()) for row in old):
            raise ValueError(tr("Changed or deleted definitions require reconciliation: ") + name)
    for concept, role in CONCEPT.items():
        for row in rows(concept + " Classes"):
            code = row["Id"]
            item = existing.get((role, code))
            if not item:
                item = writer.create(role, code, row.get("Name", code))
            elif row.get("Name", item.name) != item.name:
                conflict(code)
            keys[role, code] = item.id
            related("class/" + item.id, row)
            if any(k in row for k in ("LifeCycleType", "Abstract", "Obsolete", "SortOrder", "DocumentType", "Discipline")):
                assign("class/" + item.id, dict(abstract=row.get("Abstract","").lower()=="true",
                       obsolete=row.get("Obsolete","").lower()=="true",
                       classification=row.get("DocumentType" if role=="document" else "Discipline", ""),
                       sortOrder=int(row["SortOrder"]) if "SortOrder" in row else None,
                       **({"cycle":path("cycle", row["LifeCycleType"])} if "LifeCycleType" in row else {})))
    taxonomy_rows = rows("Taxonomies")
    for row in taxonomy_rows:
        code = row["Id"]
        parent, sep, _ = code.rpartition("|")
        if sep:
            if row.get("Concept"):
                conflict(code)
            data = dict(row, Parent=path("node" if "|" in parent else "taxonomy", parent))
            group = "node"
        else:
            if row.get("ClassIds"):
                conflict(code)
            data = dict(row, Role=CONCEPT.get(row.get("Concept", "Functional")))
            group = "taxonomy"
        key = path(group,code)
        assign(key,record(group,code,data))
        related(key,row)
    for row in taxonomy_rows:
        if not row.get("ClassIds"):
            continue
        code = row["Id"]
        root = definitions.get(path("taxonomy",code.split("|")[0]),{})
        ids = [s.strip() for s in row["ClassIds"].split(",")]
        if len(set(ids)) != len(ids):
            conflict(code)
        for token in ids:
            owner = keys.get((root.get("Role"),token.strip()))
            if not owner:
                conflict(code + " · " + token)
            name = code + "/" + owner
            assign(path("membership",name),record("membership",name,dict(
                Node=path("node",code),Target="class/"+owner)))
    parents = dict(classes.catalog(db).parents)
    for concept, role in CONCEPT.items():
        for row in rows(concept + " Classes"):
            parent = row.get("Extends", "")
            if not parent:
                continue
            obj = keys[role, row["Id"]]
            target = None if parent.startswith("ISM_ROOT_") else keys[role, parent]
            if (role,row["Id"]) in existing:
                if parents.get(obj) != target:
                    conflict(row["Id"])
            else:
                writer.set_parent(obj, target)

    def constraint(row):
        mode = row.get("ValidationType", "")
        rule = row.get("ValidationRule", "")
        result = dict(type="Decimal" if row.get("UomClassId") or row.get("UomRequired","").lower()=="true"
                      else row.get("DataType","String"), validation=mode, constraint=rule,
                      minimum=row.get("MinOccurs","0"), maximum=row.get("MaxOccurs","1"), size=row.get("Size",""))
        if mode == "Association":
            role, _, codes = rule.partition(":")
            ids = [keys.get((CONCEPT.get(role), c)) for c in codes.split("|")]
            if not all(ids):
                conflict(rule)
            result.update(relation=row.get("Name",row["Id"]), targets=ids, constraint="")
        elif mode == "Enumeration":
            # The worksheet contains a list identifier, never a literal code.
            result.update(enumeration=path("enumeration", rule), constraint="")
        if row.get("UomClassId"):
            result["measure"] = path("measure", row["UomClassId"])
        if row.get("UomClassId") or row.get("UomRequired", "").lower() == "true":
            result["UomRequired"] = "true"
        for field in ("Presence", "Discipline", "Aspect"):
            if row.get(field):
                result[field] = row[field]
        return result

    library = {}
    for row in rows("Attributes"):
        code = row["Id"]
        name = row.get("Name",code)
        if code not in attrs:
            attrs[code] = model.save_attribute(Attribute(code, name, row.get("Description",name)))
        elif "Name" in row and model.attributes[attrs[code]].ru != name:
            conflict(code)
        library[code] = row
        related("attribute/" + attrs[code], row)
        roles = [CONCEPT.get(c) for c in row.get("Concept","").split()] or list(ROLES)
        assign("attribute/" + attrs[code], dict(constraint(row), roles=roles, group=row.get("GroupId","")))
    for concept, role in CONCEPT.items():
        for row in rows(concept + " Class Attributes"):
            owner = keys[role,row["Class_Id"]]
            code = row["Id"]
            data = constraint(library[code] | row)
            related("property/" + owner + "/" + attrs[code], row)
            assign("property/" + owner + "/" + attrs[code], dict(data,label=row.get("Name","")))
    definitions["ism"] = tables
    model.validate_classes(classes.catalog(db))
