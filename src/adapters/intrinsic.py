"""Resolve intrinsic definitions using project IDs. Preserve the original worksheets."""
from src.adapters import classes
from src.model.registers import path, record, SHEETS
from src.i18n import tr
from src.model.standard import Attribute
from src.model.permissible import ROLES
from src.model.profiles import targets
from src.exchange.ism import ROLES as CONCEPTS

CONCEPT = dict(zip(CONCEPTS, ROLES))


def resolve(model, writer, tables, user="Import"):
    """Project both worksheet states onto stable IDs before changing derived records."""
    base = model.definitions.get("ism", {})
    previous = project(model, writer, base, user, baseline=True) if base else {}
    updated = project(model, writer, tables, user, baseline=False)
    for key in sorted(previous.keys() | updated.keys()):
        local = model.definitions.get(key)
        if key in previous and previous[key] == updated.get(key) and local is not None:
            continue
        if local != previous.get(key) and local != updated.get(key):
            raise ValueError(tr("Conflicting project definition: ") + key)
        if key in updated:
            model.definitions[key] = updated[key]
        else:
            model.definitions.pop(key, None)
    model.definitions["ism"] = tables
    catalog = classes.catalog(writer._db)
    model.validate_classes(catalog)
    valid = targets(model, catalog)
    if any(profile["mappings"].keys() - valid.keys() for profile in model.profiles.values()):
        raise ValueError(tr('Remove the export profile mapping first.'))


def project(model, writer, tables, user, baseline):
    db = writer._db
    existing = {(c.role, c.code): c for c in classes.catalog(db).classes}
    attrs = {a.code: key for key, a in model.attributes.items()}
    keys = {}
    definitions = {}
    base = model.definitions.get("ism", {})

    def originals(sheet):
        return {row["Id"]: row for row in base.get("ISM "+sheet, [])}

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

    for row in rows("Extension Namespaces"):
        code = row["Prefix"]
        key = path("namespace", code)
        assign(key, record("namespace", code, row))
        related(key, row)
    for sheet, group in (("N&N Elements", "element"), ("N&N Templates", "template")):
        for row in rows(sheet):
            code = row["Id"]
            key = path(group, code)
            data = dict(row)
            for flag in ("Mandatory", "HideOnEmptyValue"):
                if flag in data:
                    data[flag] = data[flag].lower()
            assign(key, record(group, code, data))
            related(key, row)
    counts = {}
    for pos, row in enumerate(rows("N&N Template Elements"), 1):
        element, template = path("element", row["Id"]), path("template", row["Template_Id"])
        pair = template+"/"+element
        counts[pair] = counts.get(pair, 0)+1
        code = pair+"/"+str(counts[pair])
        data = dict(row, Element=element, Template=template)
        for flag in ("Mandatory", "HideOnEmptyValue"):
            if flag in data:
                data[flag] = data[flag].lower()
        data.setdefault("SortOrder", pos)
        assign(path("occurrence", code), record("occurrence", code, data))
    for concept, role in CONCEPT.items():
        prior = originals(concept + " Classes")
        for row in rows(concept + " Classes"):
            code = row["Id"]
            item = existing.get((role, code))
            if not item:
                if baseline:
                    conflict(code)
                item = writer.create(role, code, row.get("Name", code))
            elif not baseline:
                title = row.get("Name", code if "Name" in prior.get(code, {}) else item.name)
                previous = prior.get(code, {}).get("Name", code)
                if title != item.name and (code not in prior or title != previous):
                    if code not in prior or item.name != previous:
                        conflict(code)
                    writer.rename(item.id, title, user, "Excel / CSV import")
            keys[role, code] = item.id
            related("class/" + item.id, row)
            if any(k in row for k in ("LifeCycleType", "Abstract", "Obsolete", "SortOrder", "DocumentType", "Discipline")):
                assign("class/" + item.id, dict(abstract=row.get("Abstract","").lower()=="true",
                       obsolete=row.get("Obsolete","").lower()=="true",
                       classification=row.get("DocumentType" if role=="document" else "Discipline", ""),
                       sortOrder=int(row["SortOrder"]) if "SortOrder" in row else None,
                       **({"cycle":path("cycle", row["LifeCycleType"])} if "LifeCycleType" in row else {})))
    for concept, role in CONCEPT.items():
        def associate(owner, template, data):
            target = "class/" + keys[role, owner]
            code = target+"/"+path("template", template)
            assign(path("naming",code), record("naming",code,
                   dict(data, Target=target, Template=path("template", template))))
        for row in rows(concept + " Classes"):
            if row.get("NamingTemplate_Id"):
                purpose = row.get("NamingTemplate_ApplicableFor")
                associate(row["Id"], row["NamingTemplate_Id"], {"ApplicableFor": purpose})
        for row in rows(concept + " Class Naming Tpl"):
            associate(row["Class_Id"], row["Id"], row)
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
        prior = originals(concept + " Classes")
        for row in rows(concept + " Classes"):
            parent = row.get("Extends", "")
            before = prior.get(row["Id"], {}).get("Extends", "")
            if baseline or not parent and not before:
                continue
            obj = keys[role, row["Id"]]
            target = None if not parent or parent.startswith("ISM_ROOT_") else keys[role, parent]
            if parents.get(obj) != target:
                prev = existing.get((role, before))
                if (role,row["Id"]) in existing and (row["Id"] not in prior or
                        parents.get(obj) != (prev.id if prev else None)):
                    conflict(row["Id"])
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
    prior = originals("Attributes")
    for row in rows("Attributes"):
        code = row["Id"]
        name = row.get("Name",code)
        if code not in attrs:
            if baseline:
                conflict(code)
            attrs[code] = model.save_attribute(Attribute(code, name, row.get("Description",name)))
        elif not baseline:
            from dataclasses import replace
            current = model.attributes[attrs[code]]
            before = prior.get(code, {})
            updated = current
            for field, prop in (("Name","ru"), ("Description","definition")):
                if field not in row and field not in before:
                    continue
                value = row.get(field, name)
                old = before.get(field, before.get("Name", code))
                if value == getattr(current, prop) or code in prior and value == old:
                    continue
                if code not in prior or old != getattr(current, prop):
                    conflict(code)
                updated = replace(updated, **{prop:value})
            if updated != current:
                model.save_attribute(updated, attrs[code])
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
    if not baseline:
        from src.model.upgrade import retire
        from src.model.tagging import ancestors
        for code in prior.keys() - library.keys():
            old = prior[code]
            name = old.get("Name",code)
            if model.attributes[attrs[code]] != Attribute(code,name,old.get("Description",name)):
                conflict(code)
            retire(model, attrs[code])
        catalog = classes.catalog(db)
        removed = []
        for concept, role in CONCEPT.items():
            for code, old in originals(concept+" Classes").items():
                if (role, code) in keys:
                    continue
                item = existing[role, code]
                if item.name != old.get("Name",code):
                    conflict(code)
                removed.append((len(ancestors(catalog, item.id)), item.id))
        for _, obj in sorted(removed, reverse=True):
            writer.retire(obj)
    return definitions
