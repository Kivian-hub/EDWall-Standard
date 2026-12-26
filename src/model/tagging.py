"""Project-local reusable blocks and ordered occurrences."""
from src.i18n import tr
import re
from dataclasses import asdict, dataclass, field
from uuid import uuid4

from src.model.classes import require_text
from src.model.expressions import Fragment, Mask, parse


@dataclass(frozen=True)
class Block:
    name: str
    attribute: str = ""
    regex: str = ""

    def __post_init__(self):
        require_text(block=self.name)
        if not isinstance(self.attribute, str) or not isinstance(self.regex, str) or (
                bool(self.attribute) == bool(self.regex)):
            raise ValueError(tr('{0} · exactly one block source required.').format(self.name))
        if self.attribute:
            require_text(attribute=self.attribute)
        if self.regex:
            parse(self.regex)
        if "\0" in self.regex:
            raise ValueError(tr('Invalid expression character.'))


@dataclass
class Tagging:
    blocks: dict[str, Block] = field(default_factory=dict)
    rules: dict = field(default_factory=dict)

    def save_block(self, block, key=None):
        if key is not None and key not in self.blocks:
            raise ValueError(tr('Missing block.'))
        if block.attribute and block.attribute not in self.attributes:
            raise ValueError(tr('{0} · missing attribute.').format(block.name))
        key = key or uuid4().hex
        self.blocks[key] = block
        return key

    def save_rule(self, name, order, key=None):
        require_text(mask=name)
        if key is not None and key not in self.rules:
            raise ValueError(tr('Missing mask.'))
        if not order or any(b not in self.blocks for b in order):
            raise ValueError(tr('{0} · references to existing blocks required.').format(name))
        if any(r["name"] == name and k != key for k, r in self.rules.items()):
            raise ValueError(tr('Mask name already in use.'))
        key = key or uuid4().hex
        self.rules[key] = dict(name=name, order=list(order))
        return key

    bindings: dict = field(default_factory=dict)

    def bind(self, obj, attr, codes=(), enabled=True):
        if not obj or attr not in self.attributes:
            raise ValueError(tr('Select class and attribute.'))
        for code in codes:
            self.attributes[attr].check(code)
        if len(set(codes)) != len(codes):
            raise ValueError(tr('Duplicate code.'))
        self.bindings[obj + "/" + attr] = dict(enabled=enabled, codes=list(codes))

    def fragment(self, block, lineage, memo=None):
        memo = {} if memo is None else memo
        if block.regex:
            return Fragment(block.regex)
        attr = self.attributes[block.attribute]
        for obj in lineage:
            key = obj + "/" + block.attribute
            link = self.bindings.get(key)
            if link is not None:
                if not link["enabled"]:
                    raise ValueError(tr('{0} unavailable for class.').format(attr.code))
                codes = link["codes"]
                break
            decisions = [d["state"] for k, d in self.requirements.items() if k.startswith(key + "/")]
            if decisions:
                if not set(decisions).intersection(("required", "optional")):
                    raise ValueError(tr('{0} unavailable in matrix.').format(attr.code))
                codes = []
                break
        else:
            raise ValueError(tr('{0} unavailable for class.').format(attr.code))
        if self.definitions:
            from src.model.registers import catalogue
            rule = next((self.definitions["property/" + obj + "/" + block.attribute] for obj in lineage
                         if "property/" + obj + "/" + block.attribute in self.definitions),
                        self.definitions.get("attribute/" + block.attribute, {}))
            if rule.get("enumeration"):
                if "lists" not in memo:
                    memo["lists"] = catalogue(self.definitions)[0]
                available = memo["lists"][rule["enumeration"]]
                if not available or set(codes) - set(available):
                    raise ValueError(tr("Code missing from dictionary."))
                values = codes or sorted(available)
                for value in values:
                    attr.check(value)
                return Fragment("|".join(re.escape(v) for v in values), values[0])
        if codes or attr.values:
            values = codes or sorted(attr.values)
            for code in values:
                attr.check(code)
            return Fragment("|".join(re.escape(v) for v in values), values[0])
        if attr.kind == "asciiDigits" and attr.length:
            return Fragment("[0-9]{" + attr.length + "}", attr.example)
        if attr.kind == "text" and attr.length:
            return Fragment(r"[\s\S]{" + attr.length + "}", attr.example)
        raise ValueError(tr('For {0} no class format or code.').format(attr.code))

    def calculate(self, catalog, obj, rule, memo=None):
        memo = {} if memo is None else memo
        if "classes" not in memo:
            memo["classes"] = {c.id: c for c in catalog.classes}
        classes = memo["classes"]
        if obj not in classes or rule not in self.rules:
            raise ValueError(tr('Select class and mask.'))
        item = self.rules[rule]
        chains = memo.setdefault("chains", {})
        if obj not in chains:
            chains[obj] = ancestors(catalog, obj, memo)
        lineage = chains[obj]
        parts = []
        for position, key in enumerate(item["order"], 1):
            block = self.blocks[key]
            try:
                part = self.fragment(block, lineage, memo)
                parse(part.source)
                parts.append(part)
            except ValueError as exc:
                raise ValueError(tr('{0} · {1} · block {2} «{3}» · {4}').format(classes[obj].code, item['name'], position, block.name, exc)) from exc
        mask = Mask(tuple(parts))
        if len(mask.example) > 512:
            raise ValueError(tr('Sample exceeds 512 chars.'))
        return mask

    nominations: dict = field(default_factory=dict)

    def local_masks(self, obj):
        entry = self.nominations.get(obj, [])
        return [entry] if isinstance(entry, dict) else entry

    def effective_masks(self, catalog, obj, memo=None):
        if not self.nominations:
            return [], None
        chains = {} if memo is None else memo.setdefault("chains", {})
        if obj not in chains:
            chains[obj] = ancestors(catalog, obj, memo)
        for key in chains[obj]:
            if key in self.nominations:
                return self.local_masks(key), key
        return [], None

    def effective(self, catalog, obj, memo=None):
        entries, owner = self.effective_masks(catalog, obj, memo)
        if entries:
            return entries[0]["rule"], owner
        return None, None

    def _set_masks(self, obj, entries):
        if not entries:
            self.nominations.pop(obj, None)
        else:
            # Preserve the established on-disk representation for a single assignment.
            self.nominations[obj] = entries[0] if len(entries) == 1 else entries

    def attach_mask(self, catalog, obj, rule, reason):
        require_text(reason=reason)
        self.calculate(catalog, obj, rule)
        entries = self.local_masks(obj)
        if any(entry["rule"] == rule for entry in entries):
            raise ValueError(tr('This mask is already linked to the class.'))
        self._set_masks(obj, [*entries, dict(rule=rule, reason=reason)])

    def detach_mask(self, obj, rule):
        entries = self.local_masks(obj)
        remaining = [entry for entry in entries if entry["rule"] != rule]
        if len(remaining) == len(entries):
            raise ValueError(tr('This mask is not linked directly to the class.'))
        self._set_masks(obj, remaining)

    def nominate(self, catalog, obj, rule, reason):
        if not obj:
            raise ValueError(tr('Select a class.'))
        if rule is None:
            if len(self.local_masks(obj)) > 1:
                raise ValueError(tr('Select a mask to unlink.'))
            self.nominations.pop(obj, None)
            return
        entries = self.local_masks(obj)
        old = entries[0] if entries else None
        if old and old["rule"] != rule:
            self.calculate(catalog, obj, rule)
            first = self.rules[old["rule"]]
            second = self.rules[rule]
            code = next(c.code for c in catalog.classes if c.id == obj)
            a, b = first["order"], second["order"]
            pos = next((i for i, pair in enumerate(zip(a, b), 1) if pair[0] != pair[1]),
                       min(len(a), len(b))+1 if len(a) != len(b) else 1)
            raise ValueError(tr('{0} · assignment conflict «{1}» and «{2}» · block {3}. Remove previous assignment.').format(code, first['name'], second['name'], pos))
        if old:
            require_text(reason=reason)
            self.calculate(catalog, obj, rule)
            self._set_masks(obj, [dict(rule=rule, reason=reason), *entries[1:]])
        else:
            self.attach_mask(catalog, obj, rule, reason)

    def resolved_masks(self, catalog):
        memo = {}
        for c in catalog.classes:
            entries, owner = self.effective_masks(catalog, c.id, memo)
            for entry in entries:
                rule = entry["rule"]
                yield c.id, rule, owner, self.calculate(catalog, c.id, rule, memo)

    def resolved(self, catalog):
        result = {}
        for obj, rule, owner, mask in self.resolved_masks(catalog):
            result.setdefault(obj, (rule, owner, mask))
        return result

    rule_history: dict = field(default_factory=dict)

    def uses(self, block=None, attribute=None):
        return [(key, n) for key, r in self.rules.items()
                for n, b in enumerate(r["order"], 1)
                if b == block or self.blocks[b].attribute == attribute]

    def snapshot(self, key):
        rule = self.rules[key]
        return dict(name=rule["name"], items=[dict(id=b, **asdict(self.blocks[b])) for b in rule["order"]])

    def record_rules(self, generation):
        for key in self.rules:
            history = self.rule_history.setdefault(key, [])
            value = self.snapshot(key)
            if not history or history[-1]["value"] != value:
                history.append(dict(generation=generation, value=value))

    def validate_tags(self, catalog):
        ids = {c.id for c in catalog.classes}
        for obj in self.nominations:
            entries = self.local_masks(obj)
            if obj not in ids or not entries or any(entry["rule"] not in self.rules for entry in entries):
                raise ValueError(tr('Class or mask used in assignment.'))
            if len({entry["rule"] for entry in entries}) != len(entries):
                raise ValueError(tr('This mask is already linked to the class.'))
            for entry in entries:
                require_text(reason=entry["reason"])
        for key, link in self.bindings.items():
            obj, attr = key.split("/")
            if obj not in ids or attr not in self.attributes:
                raise ValueError(tr('Class or attribute used for tagging.'))
            self.bind(obj, attr, **link)
        for key, block in list(self.blocks.items()):
            self.save_block(block, key)
        for key, rule in list(self.rules.items()):
            self.save_rule(rule["name"], rule["order"], key)


def ancestors(catalog, obj, memo=None):
    # An operation-scoped memo is shared by mask resolution and evaluation.
    if memo is None:
        parents = dict(catalog.parents)
    else:
        if "parents" not in memo:
            memo["parents"] = dict(catalog.parents)
        parents = memo["parents"]
    path = [obj]
    while obj in parents:
        obj = parents[obj]
        if obj in path:
            raise ValueError(tr('Mask inheritance cycle.'))
        path.append(obj)
    return path


def compare(left, right):
    """Match repeated occurrences one to one, preferring IDs over equal copied values."""
    a, b = left["items"], right["items"]
    used, pairs = set(), {}
    for fields in (("id",), ("attribute", "regex", "name")):
        for i, old in enumerate(a):
            if i in pairs:
                continue
            for j, new in enumerate(b):
                if j not in used and all(old[k] == new[k] for k in fields):
                    used.add(j)
                    pairs[i] = j
                    break
    for i, j in zip((i for i in range(len(a)) if i not in pairs),
                    (j for j in range(len(b)) if j not in used)):
        pairs[i] = j
        used.add(j)
    changes = []
    for i, old in enumerate(a):
        if i not in pairs:
            changes.append(f"− {i+1} · {old['name']}")
            continue
        j = pairs[i]
        new = b[j]
        if i != j:
            changes.append(tr('Reorder {0} → {1} · {2}').format(i + 1, j + 1, old['name']))
        for field, label in (("attribute", tr('Attribute')), ("regex", "Regex"), ("name", tr('Name')),
                             ("id", tr('Block reference'))):
            if old[field] != new[field]:
                changes.append(f"{j+1} · {label} · {old[field]} → {new[field]}")
    for j, new in enumerate(b):
        if j not in used:
            changes.append(f"+ {j+1} · {new['name']}")
    return changes
