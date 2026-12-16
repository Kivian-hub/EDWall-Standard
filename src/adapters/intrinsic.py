"""Resolve intrinsic definitions using project IDs. Preserve the original worksheets."""
from src.adapters import classes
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

    for name, old in base.items():
        if not name.endswith((" Classes", " Attributes")) or name.startswith("ISM ANWH"):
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
            if any(k in row for k in ("Abstract", "Obsolete", "SortOrder", "DocumentType", "Discipline")):
                assign("class/" + item.id, dict(abstract=row.get("Abstract","").lower()=="true",
                       obsolete=row.get("Obsolete","").lower()=="true",
                       classification=row.get("DocumentType" if role=="document" else "Discipline", ""),
                       sortOrder=int(row["SortOrder"]) if "SortOrder" in row else None))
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
            raise ValueError(tr("Resolve the enumeration before assignment: ") + rule)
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
        roles = [CONCEPT.get(c) for c in row.get("Concept","").split()] or list(ROLES)
        assign("attribute/" + attrs[code], dict(constraint(row), roles=roles, group=row.get("GroupId","")))
    for concept, role in CONCEPT.items():
        for row in rows(concept + " Class Attributes"):
            owner = keys[role,row["Class_Id"]]
            code = row["Id"]
            data = constraint(library[code] | row)
            assign("property/" + owner + "/" + attrs[code], dict(data,label=row.get("Name","")))
    definitions["ism"] = tables
    model.validate_classes(classes.catalog(db))
