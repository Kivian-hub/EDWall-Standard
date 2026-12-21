"""Ordered class naming templates. Sequence numbers are supplied by the receiver."""
from collections import defaultdict
import re

from src.i18n import tr
from src.model.expressions import Fragment, Mask, LIMIT, parse
from src.model.registers import fail, kind, resolved, catalogue
from src.model.tagging import ancestors

SOURCES = ("Source", "FixedValue", "RegularExpression")
USES = ("None", "Validation", "Allocation", "Validation Allocation")


def order(pair):
    key, row = pair
    return row.get("SortOrder", float("inf")), key


def pattern(text):
    if text.startswith("^") and text.endswith("$") and not text.endswith("\\$"):
        text = text[1:-1]
    parse(text)
    return text


def bounds(key, row):
    pad = row.get("PaddingCharacter", "")
    sizes = []
    for field, default in (("MinNumberOfCharacters", 0), ("MaxNumberOfCharacters", LIMIT)):
        v = row.get(field, str(default))
        if not re.fullmatch("[0-9]{1,3}", v) or field in row and not 1 <= int(v) <= LIMIT:
            fail(key, "Use lengths from 1 to 512.")
        sizes.append(int(v))
    low, high = sizes
    if low > high or len(pad) > 1 or low and not pad:
        fail(key, "Check length bounds and supply one padding character.")
    return low, high, pad


def check_element(key, row):
    count = sum(bool(row.get(f)) for f in SOURCES)
    if count > 1 or not count and not row.get("SequenceId"):
        fail(key, "Choose exactly one source, fixed value or expression.")
    for f in ("Mandatory", "HideOnEmptyValue"):
        if row.get(f, "false") not in ("true", "false"):
            fail(key, "Use true or false.")
    bounds(key, row)
    if "RegularExpression" in row:
        parse(row["RegularExpression"])
    if "FixedValue" in row:
        render(key, row, "", row["FixedValue"])


def render(key, row, data_type, raw):
    value = raw or row.get("TemporaryValue", "")
    if not value:
        if row.get("Mandatory") == "true":
            fail(key, "A mandatory element is empty.")
        if row.get("HideOnEmptyValue") == "true":
            return ""
    low, high, pad = bounds(key, row)
    if len(value) > high:
        fail(key, "Incorrect value length.")
    if value and low:
        value = (value.rjust if data_type in ("Integer", "Decimal") else value.ljust)(low, pad)
    return row.get("Prefix", "") + value + row.get("Suffix", "")


def source(model, chain, text, context):
    records = model.definitions
    forced = text.startswith("{") and text.endswith("}")
    matches = []
    for uid, attr in model.attributes.items():
        prop = next((records["property/" + owner + "/" + uid] for owner in chain
                     if "property/" + owner + "/" + uid in records), None)
        if not prop or prop.get("Presence") == "Not Applicable":
            continue
        if not forced and attr.code == text:
            return uid, prop
        if prop.get("Aspect", records.get("attribute/" + uid, {}).get("Aspect")) == (
                text[1:-1] if forced else text):
            matches.append((uid, prop))
    if len(matches) != 1:
        fail(context + " · " + text, "Expected one permissible attribute.")
    return matches[0]


def occurrences(records):
    groups = defaultdict(list)
    for key, row in records.items():
        if kind(key) == "element":
            check_element(key, row)
        if kind(key) == "template" and row.get("RegularExpression"):
            pattern(row["RegularExpression"])
        if kind(key) in ("template", "naming") and row.get("ApplicableFor", "None") not in USES:
            fail(key, "Invalid template purpose.")
        if kind(key) != "occurrence":
            continue
        if not row.get("Template") or not row.get("Element"):
            fail(key, "Reference missing or still in use.")
        base = records[row["Element"]].copy()
        if any(f in row for f in SOURCES):
            for f in SOURCES:
                base.pop(f, None)
        effective = base | row
        check_element(key, effective)
        if effective.get("Obsolete") != "true":
            groups[row["Template"]].append((key, effective))
    for key, rows in groups.items():
        if records[key].get("RegularExpression"):
            fail(key, "A whole-name expression cannot have elements.")
        rows.sort(key=order)
        names = [records[row["Element"]]["Id"] for _, row in rows]
        for k, row in rows:
            if "SequenceScope" not in row:
                continue
            scope = [s.strip() for s in row["SequenceScope"].split(",")]
            if (not row.get("SequenceId") or len(scope) != len(set(scope)) or
                    any(not s or names.count(s) != 1 or s == records[row["Element"]]["Id"] for s in scope)):
                fail(k, "Sequence scope must reference distinct, unique elements of this template.")
    return groups


def reorder(model, template, keys):
    """Move occurrences as a set, preserving reuse, local settings and sequence references."""
    records = model.definitions
    expected = {key for key,row in records.items()
                if kind(key) == "occurrence" and row.get("Template") == template}
    if (kind(template) != "template" or template not in records or not expected or
            not isinstance(keys, list) or any(not isinstance(k, str) for k in keys) or
            len(keys) != len(expected) or set(keys) != expected):
        fail(template, "Include each occurrence of this template exactly once.")
    for i, key in enumerate(keys, 1):
        records[key]["SortOrder"] = i
    return template


def assignments(model, catalog, obj=None):
    records = model.definitions
    if not any(kind(k) in ("element", "occurrence", "template", "naming") for k in records):
        return {}
    blocks = occurrences(records)
    targets = {"class/" + c.id for c in catalog.classes}
    links = defaultdict(dict)
    for key, row in records.items():
        if kind(key) != "naming":
            continue
        template = row.get("Template")
        target = row.get("Target")
        if target not in targets or not template or template in links[target]:
            fail(key, "Missing or duplicate association.")
        links[target][template] = key
    result = {}
    if not links:
        return result
    for record in catalog.classes:
        if obj is not None and record.id != obj:
            continue
        chain = ancestors(catalog, record.id)
        nearest = {}
        for owner in chain:
            for template, key in links["class/" + owner].items():
                nearest.setdefault(template, key)
        items = []
        for template, key in nearest.items():
            meta, link = records[template], records[key]
            if link.get("Obsolete", meta.get("Obsolete")) == "true":
                continue
            context = record.code + " · " + meta["Id"]
            parts = []
            regex = meta.get("RegularExpression", "")
            if not regex and not blocks[template]:
                fail(context, "Assign at least one element.")
            for i, (ref, part) in enumerate(blocks[template], 1):
                label = context + " · " + tr("Block") + " " + str(i) + " · " + part["Id"]
                uid = ""
                if part.get("Source"):
                    uid, _ = source(model, chain, part["Source"], label)
                parts.append(dict(key=ref, row=part, attr=uid, label=label))
            restricted = bool(regex or any(p["row"].get("RegularExpression") for p in parts))
            use = link.get("ApplicableFor", meta.get("ApplicableFor", "None"))
            if restricted and "Allocation" in use:
                fail(context, "Expressions allow validation only.")
            items.append(dict(key=key, template=template, owner=link["Target"][6:], purpose=use,
                              parts=parts, regex=regex, restricted=restricted,
                              order=link.get("SortOrder", meta.get("SortOrder"))))
        if items:
            result[record.id] = sorted(items, key=lambda x: (x["order"] is None, x["order"], x["key"]))
    return result


def inspect(model, catalog, obj, key, values, sample):
    """Test one concrete name and its boundaries without issuing a number."""
    from src.model.permissible import check
    item = next((r for r in assignments(model, catalog, obj).get(obj, ()) if r["key"] == key), None)
    if not item:
        fail(key, "Invalid target.")
    if not isinstance(values, dict) or sample is not None and not isinstance(sample, str):
        fail(key, "Invalid value.")
    roles = {c.id:c.role for c in catalog.classes}
    chain = ancestors(catalog, obj)
    codes = catalogue(model.definitions)[0]
    fragments = []
    if item["regex"]:
        fragments.append(Fragment(pattern(item["regex"])))
    for p in item["parts"]:
        row, label = p["row"], p["label"]
        if "RegularExpression" in row:
            prefix, suffix = (re.escape(row.get(f, "")) for f in ("Prefix", "Suffix"))
            rule = row["RegularExpression"]
            branches = ["".join(a.pattern.pattern + ("" if a.low == a.high == 1 else
                        "{%s,%s}" % (a.low, a.high)) for a in branch) for branch in parse(rule)]
            fragments.append(Fragment("|".join(prefix + b + suffix for b in branches)))
            continue
        attr = p["attr"]
        value, data_type = row.get("FixedValue", ""), ""
        if not attr and "FixedValue" not in row and row.get("SequenceId"):
            value, data_type = values.get(p["key"], ""), "Integer"
            if not isinstance(value, str) or value and not re.fullmatch("[0-9]+", value):
                fail(label, "Invalid numeric value.")
        if attr:
            _, prop = source(model, chain, row["Source"], label)
            data_type = prop["type"]
            value = values.get(attr, "")
            if not isinstance(value, str):
                fail(label, "Invalid value.")
            if value:
                try:
                    check(resolved(prop, codes), roles, [value])
                except ValueError as exc:
                    raise ValueError(label + " · " + str(exc)) from exc
        text = render(label, row, data_type, value)
        fragments.append(Fragment(re.escape(text) or "[0-9]{0}", text))
    mask = Mask(tuple(fragments))
    example = mask.example
    if len(example) > LIMIT:
        fail(key, "Maximum test length 512 chars.")
    verdict = mask.inspect(sample if sample is not None else example) if "Validation" in item["purpose"] else ""
    return dict(example=example, expression=mask.expression, verdict=verdict, purpose=item["purpose"])
