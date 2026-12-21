"""Class-specific attribute constraints and directed references."""
from decimal import Decimal
import re

from src.model import registers
from src.i18n import tr
from src.model.classes import require_text
from src.model.expressions import Fragment, Mask, parse

ROLES = ("tag", "equipment", "document", "general")
TYPES = ("String", "Integer", "Decimal", "Boolean")
VALIDATIONS = ("", "Enumeration", "RegularExpression", "ValueRangeInclusive", "Association")


def integer(text):
    if not re.fullmatch("[0-9]{1,9}", text):
        raise ValueError(tr("Invalid occurrence count."))
    return int(text)


def numeric(value, kind):
    if not re.fullmatch(r"[+-]?[0-9]+" + (r"(?:\.[0-9]+)?" if kind == "Decimal" else ""), value):
        raise ValueError(tr("Invalid numeric value."))
    return Decimal(value)


def check(row, roles, values=None):
    kind = row["type"]
    mode = row["validation"]
    if kind not in TYPES or mode not in VALIDATIONS:
        raise ValueError(tr("Unknown attribute type."))
    low, high = integer(row["minimum"]), row["maximum"]
    limit = None if high == "unbounded" else integer(high)
    if (limit is not None and (limit < low or not limit)) or (
            values is not None and (len(values) < low or limit is not None and len(values) > limit)):
        raise ValueError(tr("Invalid occurrence count."))
    size = row["size"]
    if size and (kind == "Boolean" or not re.fullmatch(
            r"[1-9][0-9]{0,5}" + (r",[1-9][0-9]{0,5}" if kind == "Decimal" else ""), size)):
        raise ValueError(tr("Invalid size. Use digits or precision pairs for decimals."))
    rule = row["constraint"]
    if mode == "Association":
        targets = row["targets"]
        require_text(association=row["relation"])
        if (not targets or len(set(targets)) != len(targets) or kind != "String"
                or any(k not in roles for k in targets) or len({roles[k] for k in targets}) != 1):
            raise ValueError(tr("Select target classes of one role for a string attribute."))
    elif mode == "ValueRangeInclusive":
        if kind not in ("Integer", "Decimal") or rule.count(",") != 1:
            raise ValueError(tr("Enter two numeric bounds separated by a comma."))
        a, b = (numeric(v.strip(), kind) for v in rule.split(","))
        if a > b:
            raise ValueError(tr("Minimum exceeds maximum."))
    elif mode == "RegularExpression":
        parse(rule)
    elif mode == "Enumeration":
        require_text(values=rule)
        codes = rule.splitlines()
        if len(set(codes)) != len(codes) or any(not c.strip() for c in codes):
            raise ValueError(tr("Enter unique codes, one per line."))
    for value in values or ():
        require_text(value=value)
        if kind in ("Integer", "Decimal"):
            numeric(value, kind)
        if kind == "Boolean" and value not in ("true", "false"):
            raise ValueError(tr("Use true or false."))
        if size:
            parts = [value] if kind == "String" else value.lstrip("+-").split(".")
            if any(len(v) > int(n) for v, n in zip(parts, size.split(","))):
                raise ValueError(tr("Incorrect value length."))
        if mode == "Enumeration" and value not in codes:
            raise ValueError(tr("Code missing from dictionary."))
        if mode == "ValueRangeInclusive" and not a <= numeric(value, kind) <= b:
            raise ValueError(tr("Value outside range."))
        if mode == "RegularExpression":
            verdict = Mask((Fragment(rule),)).inspect(value)
            if verdict.startswith(tr("Block")):
                raise ValueError(verdict)


def validate(model, roles):
    records = model.definitions
    if not records:
        return
    codes = registers.validate(model, roles)
    for key, row in records.items():
        group, _, ref = key.partition("/")
        if group == "class" and ref not in roles:
            raise ValueError(tr("Class not found."))
        if group not in ("attribute", "property"):
            continue
        attr = ref.split("/")[-1]
        if attr not in model.attributes:
            raise ValueError(tr("Remove attribute references first."))
        if group == "attribute":
            if not row["roles"] or set(row["roles"]) - set(ROLES):
                raise ValueError(tr("Choose at least one role."))
        else:
            obj, attr = ref.split("/")
            library = records.get("attribute/" + attr, {})
            if roles.get(obj) not in library.get("roles", ROLES):
                raise ValueError(tr("Attribute not applicable to this role."))
            if library.get("type", row["type"]) != row["type"]:
                raise ValueError(tr("Review local attribute types first."))
        check(registers.resolved(row, codes), roles)
    for cell in (*model.requirements, *model.bindings):
        obj, attr = cell.split("/")[:2]
        if roles.get(obj) not in records.get("attribute/" + attr, {}).get("roles", ROLES):
            raise ValueError(tr("Attribute not applicable to this role."))


# Keep coupled constraint fields together so a local override cannot be partially replaced.
CONSTRAINT_GROUPS = (
    ("type", "size", "validation", "constraint", "relation", "targets", "enumeration",
     "measure", "unit", "UomRequired"),
    ("minimum", "maximum"), ("Presence",), ("Discipline",), ("Aspect",),
)


def follow_library(previous, updated, local):
    result = local.copy()
    for fields in CONSTRAINT_GROUPS:
        if all(local.get(k) == previous.get(k) for k in fields):
            for key in fields:
                result.pop(key, None)
                if key in updated:
                    result[key] = updated[key]
    return result


def edit(model, catalog, data):
    attr = data["attr"]
    obj = data.get("owner")
    key = "property/" + obj + "/" + attr if obj else "attribute/" + attr
    extra = data.get("alsoAssign", "")
    if data.get("remove") == "yes":
        if extra or data.get("followLibrary") == "yes":
            raise ValueError(tr("Choose either removal or assignment."))
        del model.definitions[key]
        return attr
    mode = data.get("validation", "")
    row = dict(type=data["dataType"], size=data.get("size", ""), minimum=data["minimum"],
               maximum=data["maximum"], validation=mode, constraint=data.get("constraint", "")
               if mode not in ("", "Association") else "")
    if mode == "Association":
        row.update(relation=data["relation"], targets=data["targets"].split(","))
    if obj:
        row["label"] = data.get("label", "")
    else:
        row.update(roles=data["roles"].split(","), group=data.get("folder", ""))
    roles = {c.id: c.role for c in catalog.classes}
    if not obj and not data["roles"]:
        raise ValueError(tr("Choose at least one role."))
    for field in ("measure", "unit", "Presence", "Discipline", "Aspect"):
        if data.get(field):
            row[field] = data[field]
    if row.get("measure") or data.get("UomRequired") == "true":
        row["UomRequired"] = "true"
    if mode == "Enumeration" and data.get("enumeration"):
        row.update(enumeration=data["enumeration"], constraint="")
    codes, _, _ = registers.catalogue(model.definitions)
    check(registers.resolved(row, codes), roles, data["examples"].splitlines() if data.get("examples") else None)
    previous = model.definitions
    pending = {key:row}
    if extra:
        for other in extra.split(","):
            target = "property/" + other + "/" + attr
            if not obj or other not in roles or target in pending or target in previous:
                raise ValueError(tr("Choose distinct classes without a direct assignment."))
            pending[target] = row.copy()
    if data.get("followLibrary") == "yes":
        if obj or key not in previous:
            raise ValueError(tr("Select an existing library attribute."))
        for target, local in previous.items():
            if target.startswith("property/") and target.endswith("/" + attr):
                pending[target] = follow_library(previous[key], row, local)
    model.definitions = previous | pending
    try:
        validate(model, roles)
    finally:
        model.definitions = previous
    previous.update(pending)
    return attr
