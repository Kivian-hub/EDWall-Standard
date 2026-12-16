"""Typed values and exact identity matching for one Extended RDL revision."""
from src.i18n import tr

from collections import defaultdict
from datetime import datetime
import json
from uuid import NAMESPACE_URL, uuid5


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def convert(value, rule):
    if value is None:
        return None
    if rule == "yes_no":
        if value.lower() not in ("yes", "no"):
            raise ValueError(tr('Unknown indicator {0!r}').format(value))
        return value.lower() == "yes"
    if rule == "integer_text":
        return int(value)
    if rule == "timestamp":
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
    if rule == "datatype" and value not in ("Boolean", "Number", "Text"):
        raise ValueError(tr('Unknown property type {0!r}').format(value))
    return value


def positions(spec, columns):
    # Profile 2.0.0 uses A:Z for all keys, including the table starting at B1.
    result = tuple(ord(letter) - ord(spec["range"][0]) for letter in columns)
    if not result or any(i < 0 or i >= len(spec["fields"]) for i in result):
        raise ValueError(tr('Key outside table {0}: {1}').format(spec['entity'], columns))
    return result


def pick(values, indices):
    return tuple(values[i] for i in indices)


def records(sheet, spec, rule, rows):
    primary = positions(spec, rule["key"])
    alternate = positions(spec, rule["alternate"]) if "alternate" in rule else ()
    status = next(i for i, f in enumerate(spec["fields"]) if f[1] == "status")
    seen, secondary = {}, {}
    for line, raw in rows:
        if len(raw) != len(spec["fields"]):
            raise ValueError(tr('{0}!{1}: incorrect field count').format(sheet, line))
        key = pick(raw, primary)
        if not all(key):
            raise ValueError(tr('{0}!{1}: incomplete key {2}').format(sheet, line, key))
        for value, index in ((key, seen), (pick(raw, alternate), secondary)):
            if not value:
                continue
            if value in index:
                raise ValueError(tr('{0}!{1}: duplicate {2}, first row {3}').format(sheet, line, value, index[value]))
            index[value] = line
        uid = uuid5(NAMESPACE_URL, encode(["CFIHOS", sheet, key])).hex
        try:
            typed = [convert(v, f[1]) for v, f in zip(raw, spec["fields"])]
        except ValueError as exc:
            raise ValueError(f"{sheet}!{line}: {exc}") from exc
        yield uid, sheet, line, encode(key), raw[status], encode(raw), encode(typed)


def normalized(key):
    return tuple(" ".join(v.split()).casefold() if v is not None else None for v in key)


def resolve(specs, source, rule, data):
    """Yield (source id, part, raw key, match kind, id). Candidates never become links."""
    target = rule["target"]
    columns = positions(specs[source], rule["from"])
    dest = positions(specs[target], rule["to"])
    filters = [(positions(specs[target], c)[0], v) for c, v in rule.get("where", {}).items()]
    exact, suggestions = defaultdict(list), defaultdict(list)
    for uid, row in data[target]:
        if all(row[i] == v for i, v in filters):
            key = pick(row, dest)
            if all(key):
                exact[key].append(uid)
                suggestions[normalized(key)].append(uid)
    for uid, row in data[source]:
        key = pick(row, columns)
        if not any(key):
            continue
        parts = [(x.strip(),) for x in key[0].split(rule["split"])] if "split" in rule else [key]
        for part, value in enumerate(parts, 1):
            hits = exact.get(value) or suggestions.get(normalized(value), [])
            if len(hits) == 1:
                kind = "exact" if value in exact else "candidate"
                yield uid, part, value, kind, hits[0]
            else:
                yield uid, part, value, "ambiguous" if hits else "missing", None


def unconfirmed_pairs(specs, source, check, data):
    """A pair of valid values need not be a valid combination."""
    available = set()
    for target in check["targets"]:
        cols = positions(specs[target["sheet"]], target["columns"])
        for _, row in data[target["sheet"]]:
            left, right = pick(row, cols)
            if left and right:
                parts = right.split(target["split_last"]) if "split_last" in target else [right]
                available.update((left, value) for value in parts)
    cols = positions(specs[source], check["from"])
    for uid, row in data[source]:
        pair = pick(row, cols)
        if all(pair) and pair not in available:
            yield uid, check["from"], encode(pair)
