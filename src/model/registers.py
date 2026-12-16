"""Project reference data. Edges carry stable keys, display values never act as foreign keys."""
from collections import defaultdict
import re
from urllib.parse import quote

from src.i18n import tr

ASPECTS = ("Assets AttributeGroups UoMClassGroups UoMUnitGroups FunctionalTypes DocumentTypes "
           "Disciplines SystemsWithSoftValidation NamingTemplateConformance GeneralTypes PhysicalTypes "
           "AssociationTypes Concepts DataIntents SchemaGroups SchemaInstanceGroups "
           "SchemaInstancePropertyBackingList").split()
CLASS_ASPECT = dict(tag="FunctionalTypes", equipment="PhysicalTypes", general="GeneralTypes",
                    document="DocumentTypes")
# Optional engineering classifications. These codes never weaken validation policy.
ASPECT_FIELDS = {
    "attribute": {"group": "AttributeGroups"},
    "measure": {"GroupId": "UoMClassGroups"},
    "unit": {"GroupId": "UoMUnitGroups"},
    "schema": {"GroupId": "SchemaGroups"},
    "instance": {"GroupId": "SchemaInstanceGroups", "Asset": "Assets", "DataIntent": "DataIntents"},
    "convention": {"Concept": "Concepts"},
    "template": {"SoftSystem": "SystemsWithSoftValidation", "Conformance": "NamingTemplateConformance"},
}


def aspect_fields(group, role=None):
    fields = {"Discipline":"Disciplines", "relation":"AssociationTypes", **ASPECT_FIELDS.get(group,{})}
    if group == "class" and role in CLASS_ASPECT:
        fields["classification"] = CLASS_ASPECT[role]
    return fields


PRESENCE = ("Not Applicable", "Optional", "Preferred", "Required")
COMMON = "Name Description Aspect SortOrder Obsolete "
ELEMENT = ("Source FixedValue RegularExpression Mandatory HideOnEmptyValue MinNumberOfCharacters "
           "MaxNumberOfCharacters PaddingCharacter Prefix Suffix TemporaryValue ")
FIELDS = dict(element=ELEMENT+"SequenceId", template="ApplicableFor RegularExpression",
              occurrence=ELEMENT+"Template Element SequenceScope", naming="Template Target ApplicableFor",
              measure="GroupId Parent", unit="GroupId Symbol Standard System",
              allowed="Measure Unit", enumeration="", item="Parent Code",
              convention="Separator", mapping="Target Convention Code",
              culture="", translation="Target Culture", level="Presence Discipline",
              taxonomy="Role", node="Parent", membership="Node Target",
              default="Node Target Unit Value", cycle="Role Levels", gate="Target Level Presence Discipline")
EDGES = dict(Template="template", Element="element", Node="node", Measure="measure", Unit="unit", Convention="convention", Culture="culture",
             Level="level", Levels="level", cycle="cycle", measure="measure",
             unit="unit", enumeration="enumeration")
EXTENSIONS = {
    "namespace": "Uri",
    "schema": "Namespace Version",
    "layout": "Schema Parent Mode Rows Columns",
    "field": ("Layout DataType Size Initial Low High Required Unique Multiple Separator "
              "Pattern Choices List Width Height Inherit"),
    "instance": "Schema Target Inherit",
    "formdata": "Instance Target Cells",
}
EXTENSION_REFS = {"Namespace":"namespace", "Schema":"schema", "Layout":"layout", "List":"enumeration",
         "Instance":"instance"}


FIELDS.update(EXTENSIONS)
for section, consumers in ASPECT_FIELDS.items():
    if section in FIELDS:
        FIELDS[section] = " ".join(dict.fromkeys([*FIELDS[section].split(), *consumers]))
EDGES.update(EXTENSION_REFS)
SHEETS = {"UoM Classes":"measure", "UoM Units":"unit", "Enumerations":"enumeration",
          "UoM Class Units":"allowed", "Maturity Levels":"level", "Life Cycle Types":"cycle"}


def path(kind, code):
    return kind + "/" + quote(code, safe="")


def kind(key):
    return key.partition("/")[0]


def fail(key, message):
    raise ValueError(key + " · " + tr(message))


def record(group, code, data):
    if group not in FIELDS or not code.strip() or "\0" in code:
        fail(code, "Invalid identifier.")
    row = {"Id": code}
    for field in (COMMON + FIELDS[group]).split():
        if data.get(field):
            row[field] = data[field]
    if group == "cycle":
        row.setdefault("Levels", [])
    if "Obsolete" in row:
        row["Obsolete"] = row["Obsolete"].lower()
    if group == "convention":
        row.setdefault("Separator", ":")
    if "SortOrder" in row:
        if not re.fullmatch(r"[+-]?[0-9]{1,10}", str(row["SortOrder"])):
            fail(code, "Invalid sort order.")
        row["SortOrder"] = int(row["SortOrder"])
    return row


def edit(model, data):
    group = data["section"]
    key = data.get("key")
    records = model.definitions
    if group == 'formdata' or group not in FIELDS or key and (kind(key) != group or key not in records):
        fail(group, "Invalid identifier.")
    if data.get("remove") == "yes":
        del records[key]
        return ""
    code = records[key]["Id"] if key else data["Id"].strip()
    if not key and path(group, code) in records:
        fail(code, "Duplicate code.")
    key = key or path(group, code)
    if group == "node" and not data.get("key"):
        parent = records.get(data.get("Parent"), {})
        if "|" in code or not code or "Id" not in parent:
            fail(code, "Invalid identifier.")
        code = parent["Id"] + "|" + code
        key = path(group, code)
        if key in records:
            fail(code, "Duplicate code.")
    row = record(group, code, data)
    if group in ("occurrence", "naming") and "SortOrder" not in row:
        field = "Template" if group == "occurrence" else "Target"
        row["SortOrder"] = 1 + max((v.get("SortOrder", 0) for k, v in records.items()
                                   if kind(k) == group and v.get(field) == row.get(field)), default=0)
    if group == "cycle":
        row["Levels"] = data.get("Levels", "").split(",") if data.get("Levels") else []
    records[key] = row
    return key


def magnitude(row):
    code = row["Id"]
    if code == "{null}":
        return None
    if re.fullmatch("[0-9]{1,10}", code):
        return int(code)
    if row.get("SortOrder", -1) < 0:
        fail(code, "Specify a non-negative maturity level.")
    return row["SortOrder"]


def ruling(records, cycle, targets, value):
    """Each target overrides the previous one, independently for each property."""
    levels = records[cycle]["Levels"]
    gates = {(r["Target"], r["Level"]): r for k, r in records.items() if kind(k) == "gate"}
    result = {}
    for target in targets:
        base = records.get(target, {})
        for field in ("Presence", "Discipline"):
            if base.get(field):
                result[field] = base[field]
        applicable = []
        for key in levels:
            if (target, key) not in gates:
                continue
            n = magnitude(records[key])
            if (value is None and n is None) or (value is not None and n is not None and n <= value):
                applicable.append((n, key))
        if applicable:
            _, key = max(applicable)
            result["Level"] = key
            for field in ("Presence", "Discipline"):
                item = gates[target, key].get(field) or records[key].get(field)
                if item:
                    result[field] = item
    return result


def catalogue(records):
    """Group nested items by list and index enabled aspect providers."""
    codes, aspects, roots = defaultdict(list), {}, {}
    for key, row in records.items():
        group = kind(key)
        if group == "enumeration" and row.get("Obsolete") != "true":
            aspect = row.get("Aspect", "").removeprefix("Enumerations.")
            if aspect in ASPECTS:
                if aspect in aspects:
                    fail(key, "Duplicate enumeration aspect.")
                aspects[aspect] = key
        if group not in ("item", "measure"):
            continue
        parent, seen = key, set()
        enabled = True
        while parent:
            if parent in seen or parent not in records:
                fail(key, "Missing parent or hierarchy cycle.")
            seen.add(parent)
            enabled &= records[parent].get("Obsolete") != "true"
            if group == "item" and kind(parent) == "enumeration":
                break
            if kind(parent) != group:
                fail(key, "Invalid parent.")
            parent = records[parent].get("Parent")
        if group == "item":
            code = row.get("Code", "")
            if not parent or not code.strip() or "|" in code or code.splitlines() != [code]:
                fail(key, "Invalid list item.")
            roots[key] = parent
            if enabled:
                if code in codes[parent]:
                    fail(key, "Duplicate code.")
                codes[parent].append(code)
    return codes, aspects, roots


def resolved(row, codes):
    if not row.get("enumeration"):
        return row
    return dict(row, constraint="\n".join(codes[row["enumeration"]]))


def validate(model, roles):
    records = model.definitions
    codes, aspects, _ = catalogue(records)
    valid = set(records) | {"class/" + k for k in roles} | {"attribute/" + k for k in model.attributes}
    valid.update("document/" + k for k in model.documents)
    unique, allowed = set(), set()
    for key, row in records.items():
        group = kind(key)
        if group not in (*FIELDS, "attribute", "property", "class"):
            continue
        for field, expected in EDGES.items():
            if field not in row:
                continue
            for ref in row[field] if field == "Levels" else [row[field]]:
                if kind(ref) != expected or ref not in records:
                    fail(key, "Reference missing or still in use.")
        if row.get("Presence") and row["Presence"] not in PRESENCE:
            fail(key, "Invalid presence.")
        if group in ("mapping", "translation", "gate"):
            target = row.get("Target", "")
            if target not in valid or kind(target) not in (
                    ("property", "attribute", "document") if group == "gate"
                    else ("class", "attribute", "property", *SHEETS.values(), "item", "taxonomy", "node", "element", "template", "occurrence", "naming")):
                fail(key, "Invalid target.")
        if group == "unit" and row.get("System", "") not in ("", "Metric", "US", "Imperial"):
            fail(key, "Invalid measurement system.")
        if group == "culture" and not re.fullmatch("[a-z]{2}-[A-Z]{2}", row["Id"]):
            fail(key, "Use a culture code such as en-GB.")
        if group == "level":
            magnitude(row)
        if group == "cycle":
            levels = row.get("Levels", [])
            if row.get("Role") not in CLASS_ASPECT or len({magnitude(records[k]) for k in levels}) != len(levels):
                fail(key, "Invalid role or duplicate threshold.")
        if group == "class":
            if row.get("cycle") and records[row["cycle"]]["Role"] != roles.get(key[6:]):
                fail(key, "Life cycle role mismatch.")
        fields = {"allowed": ("Measure", "Unit"), "mapping": ("Target", "Convention", "Code"),
                  "translation": ("Target", "Culture"), "gate": ("Target", "Level")}.get(group)
        if fields:
            identity = tuple(row.get(f) for f in fields)
            if not all(identity) or (group, identity) in unique:
                fail(key, "Missing or duplicate association.")
            unique.add((group, identity))
            if group == "allowed" and row.get("Obsolete", records[row["Unit"]].get("Obsolete")) != "true":
                allowed.add(identity)
        if group == "gate" and kind(target) in ("property", "document"):
            owner = target.split("/")[1]
            cycle = records.get("class/" + owner, {}).get("cycle")
            if not cycle or row["Level"] not in records[cycle]["Levels"]:
                fail(key, "Level outside the class life cycle.")
        checks = aspect_fields(group, roles.get(key[6:]) if group == "class" else None)
        for field, aspect in checks.items():
            if row.get(field) and aspect in aspects and row[field] not in codes[aspects[aspect]]:
                fail(key + " · " + field, "Code missing from dictionary.")
    for key, row in records.items():
        if kind(key) not in ("property", "attribute"):
            continue
        if row.get("unit") and (row.get("measure"), row["unit"]) not in allowed:
            fail(key, "Unit not permitted for this quantity.")
        if (row.get("measure") or row.get("UomRequired") == "true") and row["type"] != "Decimal":
            fail(key, "A quantity requires numeric data.")
        if row.get("enumeration") and records[row["enumeration"]].get("Obsolete") == "true":
            fail(key, "Reference missing or still in use.")
        if row.get("enumeration") and row["validation"] != "Enumeration":
            fail(key, "Select enumeration validation.")
        if kind(key) == "property":
            base = records.get("attribute/" + key.split("/")[-1], {})
            if base.get("measure") and base["measure"] != row.get("measure"):
                fail(key, "Unit not permitted for this quantity.")
    taxonomy(model, roles, allowed, codes)
    return codes


def taxonomy(model, roles, allowed=None, codes=None):
    """Resolve nearest defaults per field on each path, without changing class inheritance."""
    from src.model.permissible import check
    records = model.definitions
    members, defaults = defaultdict(list), defaultdict(dict)
    seen = set()
    for key, row in records.items():
        group = kind(key)
        if group == "taxonomy":
            if "|" in row["Id"] or row.get("Role") not in CLASS_ASPECT:
                fail(key, "Invalid taxonomy concept or path.")
        if group == "node":
            parent, _, local = row["Id"].rpartition("|")
            expected = path("node" if "|" in parent else "taxonomy", parent)
            if not local.strip() or not parent or row.get("Parent") != expected or expected not in records:
                fail(row["Id"], "Missing parent or hierarchy cycle.")
        if group not in ("membership", "default"):
            continue
        node, target = row.get("Node"), row.get("Target","")
        if not node or node not in records or (node,target) in seen:
            fail(key, "Missing or duplicate association.")
        seen.add((node,target))
        root = path("taxonomy", records[node]["Id"].split("|")[0])
        role = records.get(root, {}).get("Role")
        ref = target.partition("/")[2]
        if group == "membership":
            if kind(target) != "class" or not role or roles.get(ref) != role:
                fail(key, "Invalid target.")
            members[target].append(node)
        else:
            spec = records.get(target,{})
            if kind(target) != "attribute" or ref not in model.attributes or role not in spec.get("roles", CLASS_ASPECT):
                fail(key, "Invalid target.")
            if not row.get("Value","").strip() and not row.get("Unit"):
                fail(key, "Enter a value or unit.")
            if allowed is not None:
                if row.get("Unit") and (spec.get("measure"),row["Unit"]) not in allowed:
                    fail(key, "Unit not permitted for this quantity.")
                if row.get("Value"):
                    model.attributes[ref].check(row["Value"])
                    if spec:
                        check(resolved(spec,codes), roles, [row["Value"]])
            defaults[node][target] = key
    effective = defaultdict(dict)
    for owner, nodes in members.items():
        for node in nodes:
            local = set()
            current = node
            while current:
                for target, key in defaults[current].items():
                    values = effective[owner].setdefault(target,{})
                    for field in ("Value","Unit"):
                        value = records[key].get(field)
                        if not value or (target,field) in local:
                            continue
                        local.add((target,field))
                        source = values.get(field)
                        if source and records[source][field] != value:
                            paths = [records[records[k]["Node"]]["Id"] for k in (source,key)]
                            fail(" · ".join([owner,target,*paths]), "Conflicting taxonomy defaults.")
                        values[field] = key
                current = records[current].get("Parent")
    return dict(effective)


def index(model, roles):
    records = model.definitions
    codes, aspects, roots = catalogue(records)
    back = defaultdict(set)
    for key, row in records.items():
        group = kind(key)
        if group not in (*FIELDS, "class", "attribute", "property"):
            continue
        for field in (*EDGES, "Target", "Parent"):
            if field in row:
                for ref in row[field] if field == "Levels" else [row[field]]:
                    back[ref].add(key)
        if group == "formdata":
            back[key].add(row["Target"])
        if group in ("layout", "field"):
            back[key].add(row.get("Schema",row.get("Layout")))
        if group == "membership":
            back[key].add(row["Target"])
        if group == "default":
            back[key].add(row["Node"])
        if group == "property":
            _, owner, attr = key.split("/")
            back["attribute/" + attr].add(key)
            back["class/" + owner].add(key)
        if group == "allowed":
            back[row["Unit"]].add(row["Measure"])
        for field, aspect in aspect_fields(group, roles.get(key[6:]) if group == "class" else None).items():
            if row.get(field):
                back[aspects.get(aspect, "")].add(key)
    back.pop("", None)
    for block, source in model.blocks.items():
        if source.attribute:
            for rule, data in model.rules.items():
                if block in data["order"]:
                    back["attribute/" + source.attribute].add("rule/" + rule)
    return dict(defaults=taxonomy(model, roles), aspects=aspects, codes=dict(codes), roots=roots, providers=ASPECTS, consumers=ASPECT_FIELDS,
                back={k:sorted(v) for k, v in back.items()})


def consequences(model, catalog, key):
    info = index(model, {c.id:c.role for c in catalog.classes})
    queue = [key]
    if key in info["roots"]:
        queue.append(info["roots"][key])
    seen = set()
    classes = {c.id:c.code for c in catalog.classes}
    def label(k):
        if k in classes:
            return classes[k]
        if k in model.attributes:
            return model.attributes[k].code
        if k in model.rules:
            return model.rules[k]["name"]
        return k
    for k in queue:
        if k not in seen:
            seen.add(k)
            queue.extend(info["back"].get(k, ()))
    lines = [" / ".join(map(label, k.split("/"))) for k in sorted(seen)]
    if kind(key) == "unit":
        lines.insert(0, tr("No numerical conversion."))
    return lines


def evaluate(model, owner, value, catalog=None):
    from src.model.tagging import ancestors
    records = model.definitions
    cycle = records["class/" + owner]["cycle"]
    if value and not re.fullmatch("[0-9]{1,10}", value):
        fail(value, "Enter a non-negative integer.")
    chain = ancestors(catalog, owner) if catalog is not None else [owner]
    number = int(value) if value else None
    result = {}
    seen = set()
    for source in chain:
        prefix = "property/" + source + "/"
        for key in records:
            if key.startswith(prefix):
                attr = key[len(prefix):]
                if ("property", attr) not in seen:
                    seen.add(("property", attr))
                    result[key] = ruling(records, cycle, ["attribute/" + attr, key], number)
        if source != owner and not model.basis.get("propagate"):
            continue
        for key in model.documents:
            obj, suffix = key.split("/", 1)
            if obj == source and ("document", suffix) not in seen:
                seen.add(("document", suffix))
                target = "document/" + key
                result[target] = ruling(records, cycle, [target], number)
    return result
