"""Effective Synapse 2 assignments and the editable definitions behind them."""
from collections import defaultdict
import hashlib
import json
import re

from src.exchange.contract import EXTRA, PackageError
from src.exchange.package import compact
from src.model import naming, registers, permissible, extensions, policy
from src.model.classes import ClassCatalog, ClassRecord, Origin
from src.model.expressions import Fragment
from src.model.profiles import digest
from src.model.standard import Standard
from src.model.tagging import ancestors


def fingerprint(rows):
    """Order-independent checksum over every table and typed cell except the checksum itself."""
    hashes = []
    for name, items in rows.items():
        for row in items:
            content = compact([name, {k:v for k,v in row.items() if k != "package_id"}])
            hashes.append(hashlib.sha256(content.encode()).hexdigest())
    return hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest()


def literal(text):
    return re.sub(r"([\\.^$|?*+(){}\[\]])", r"\\\1", text)


def fragment(part, prop, roles):
    row = part["row"]
    if "RegularExpression" in row:
        return literal(row.get("Prefix", "")) + Fragment(row["RegularExpression"]).expression + literal(
            row.get("Suffix", ""))
    if "FixedValue" in row:
        return literal(naming.render(part["key"], row, "", row["FixedValue"]))
    low, high, pad = naming.bounds(part["key"], row)
    kind = prop["type"] if prop else "Integer"
    if prop and prop["validation"] == "Enumeration":
        options = []
        for code in prop["constraint"].splitlines():
            try:
                permissible.check(prop, roles, [code])
                options.append(literal(naming.render(part["key"], row, kind, code)))
            except ValueError:
                continue
        if not options:
            return None
        value = "|".join(options)
    else:
        if prop and (prop["validation"] or int(prop["minimum"]) > 1):
            return None
        if prop and prop["size"]:
            if kind not in ("String", "Integer"):
                return None
            high = min(high, int(prop["size"]))
        if low > high:
            return None
        if kind == "Integer" and (not low or pad == "0") and not prop:
            value = "[0-9]{%s,%s}" % (max(1, low), high)
        elif kind == "Integer" and not low and prop and not prop["size"]:
            value = "[0-9]{1,%s}" % high
            if high > 1:
                value += "|[+-][0-9]{1,%s}" % (high - 1)
        elif kind == "String" and not low:
            # Unconstrained Unicode sources require a value and a whitespace check.
            return None
        elif kind == "Boolean" and not low and high >= 5:
            value = "true|false"
        else:
            return None
        value = literal(row.get("Prefix", "")) + "(?:" + value + ")" + literal(row.get("Suffix", ""))
    if row.get("TemporaryValue") or row.get("Mandatory") != "true":
        value += "|" + literal(naming.render(part["key"], row, kind, ""))
    return "(?:" + value + ")"


def compile_template(item, props, roles):
    if "Validation" not in item["purpose"]:
        return None, None
    if item["regex"]:
        body = Fragment(naming.pattern(item["regex"])).expression
    else:
        body = ""
        for part in item["parts"]:
            text = fragment(part, props.get(part["attr"]), roles)
            if text is None:
                return None, "source:" + part["key"]
            body += text
    if re.search(r"\\[a-zA-Z0-9]|(?<!\\)\.|[\U00010000-\U0010ffff]", body):
        return None, "dialect"
    if len(body) > 2046:
        return None, "length"
    return "^" + body + "$", None


def project(model, catalog, limit=2048):
    result = {k: [] for k in EXTRA}
    roles = {c.id: c.role for c in catalog.classes}
    properties = defaultdict(dict)
    records = model.definitions
    for key, row in sorted(records.items()):
        group = registers.kind(key)
        if key == "composition":
            row = {"pins": row["pins"]}
        if group == "property":
            _, owner, attr = key.split("/")
            properties[owner][attr] = key
        payload = compact(row)
        result["Definitions"].append(dict(id=key, kind=group, payload=payload[:15000]))
        for offset in range(15000, len(payload), 15000):
            pos = offset // 15000
            result["DefinitionChunks"].append(dict(id=digest([key, pos]), definition_id=key,
                                                   position=pos, payload=payload[offset:offset+15000]))
    codes = registers.catalogue(records)[0]
    assignments = naming.assignments(model, catalog)
    if not properties and not assignments:
        return result
    for obj, role in roles.items():
        props = {}
        for owner in ancestors(catalog, obj):
            for attr, key in properties[owner].items():
                if attr in props:
                    continue
                props[attr] = registers.resolved(records[key], codes)
                result["ClassProperties"].append(dict(id=digest([obj, attr]), class_id=obj, role=role,
                    attribute_id=attr, assigned_at_id=owner, definition_id=key))
        for pos, item in enumerate(assignments.get(obj, []), 1):
            uid = digest([obj, item["key"]])
            expr, reason = compile_template(item, props, roles)
            if expr and len(expr) > limit:
                raise PackageError(item["key"] + " · " + str(limit))
            result["ClassTemplates"].append(dict(id=uid, class_id=obj, role=role, assigned_at_id=item["owner"],
                assignment_id=item["key"], template_id=item["template"], position=pos,
                purpose=item["purpose"], expression=expr, limitation=reason))
            for index, part in enumerate(item["parts"], 1):
                row = part["row"]
                result["TemplateParts"].append(dict(id=digest([uid, part["key"]]), owner_id=uid, position=index,
                    occurrence_id=part["key"], element_id=row["Element"], attribute_id=part["attr"] or None,
                    sequence_id=row.get("SequenceId"), sequence_scope=row.get("SequenceScope"), settings=compact(row)))
    return result


def definitions(rows):
    payload = {r["id"]: [r["payload"]] for r in rows["Definitions"]}
    for chunk in sorted(rows["DefinitionChunks"], key=lambda c: c["position"]):
        payload[chunk["definition_id"]].append(chunk["payload"])
    result = {}
    for key, parts in payload.items():
        group = registers.kind(key)
        if key not in ("ism", "policy", "composition", "abstract") and (
                group not in (*registers.FIELDS, "property", "class", "attribute") or "/" not in key):
            raise PackageError("Definitions · " + key)
        value = json.loads("".join(parts))
        if not (type(value) is bool if key == "abstract" else isinstance(value, dict)):
            raise PackageError("Definitions · " + key)
        result[key] = value
    return result


def verify(rows):
    """Recompute the projection even for file inspection or format conversion."""
    if fingerprint(rows) != rows["Manifest"][0]["package_id"]:
        raise PackageError("Synapse 2 · package_id")
    try:
        parents = {r["child_id"]: r["parent_id"] for r in rows["Hierarchy"]}
        visited = set()
        for child in parents:
            path = set()
            while child in parents and child not in visited:
                if child in path:
                    raise PackageError("Hierarchy · " + child)
                path.add(child)
                child = parents[child]
            visited.update(path)
        cat = ClassCatalog(tuple(ClassRecord(r["id"], r["role"], r["code"], r["name"],
            Origin("Synapse", "2", r["id"])) for r in rows["Classes"]), parents=tuple(parents.items()))
        model = Standard()
        model.definitions = definitions(rows)
        from src.exchange.viewer import restore_attributes
        restore_attributes(model, rows)
        model.documents = {r["id"]: {} for r in rows["DocumentRequirements"]}
        permissible.validate(model, {c.id: c.role for c in cat.classes})
        extensions.validate(model, cat)
        policy.settings(model)
        for name, expected in project(model, cat).items():
            actual = {r["id"]: {k:v for k,v in r.items() if k != "package_id"} for r in rows[name]}
            if actual != {r["id"]: r for r in expected}:
                raise PackageError(name + " · inconsistent projection")
    except (KeyError, ValueError, AttributeError, IndexError, TypeError, RecursionError) as exc:
        raise PackageError("Synapse 2 · " + str(exc)) from exc
