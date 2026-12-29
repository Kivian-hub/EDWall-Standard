"""Compare the effective tag rules of two drafts without mutating either one."""
from src.i18n import tr
from src.model.classes import ROLE_NAMES
from src.model.profiles import profile_label
from src.model.standard import STATES


def evaluate(model, catalog, obj, entry, owner):
    if not entry:
        return None, "", None, tr('No assignment'), set()
    key = entry["rule"]
    rule = model.rules[key]
    attrs = {model.blocks[b].attribute for b in rule["order"]} - {""}
    try:
        mask = model.calculate(catalog, obj, key)
        return key, owner, mask, mask.expression, attrs
    except ValueError as exc:
        return key, owner, None, str(exc), attrs


def verdict(mask, example):
    if not mask:
        return tr('no check')
    try:
        result = mask.inspect(example)
    except ValueError as exc:
        return str(exc)
    if result.startswith(tr('Block')):
        return tr('rejected')
    return result.lower()


def changes_for_class(c, catalog, previous, old, new, changed):
    before, old_owner = old.effective_masks(previous, c.id)
    after, new_owner = new.effective_masks(catalog, c.id)
    if len(before) <= 1 and len(after) <= 1:
        pairs = [(next(iter(before), None), next(iter(after), None))]
    else:
        left, right = ({row["rule"]: row for row in entries} for entries in (before, after))
        pairs = [(left.get(key), right.get(key)) for key in dict.fromkeys([*left, *right])]
    for old_entry, new_entry in pairs:
        a = evaluate(old, previous, c.id, old_entry, old_owner)
        b = evaluate(new, catalog, c.id, new_entry, new_owner)
        if a != b or changed.intersection(a[4]):
            yield a, b


def impact(project, catalog, old, new, previous=None):
    if not old.nominations:
        return ""
    lines = []
    changed = {k for k in old.attributes if old.attributes[k] != new.attributes.get(k)}
    assessments = ((c, a, b) for c in catalog.classes
                   for a, b in changes_for_class(c, catalog, previous or catalog, old, new, changed))
    for c, a, b in assessments:
        old_name = old.rules[a[0]]["name"] if a[0] else tr("No mask")
        new_name = new.rules[b[0]]["name"] if b[0] else tr('No mask')
        lines.extend(["", f"{c.name} · {c.code} · {tr(ROLE_NAMES[c.role])} · {old_name} → {new_name}",
                      tr('Before    ') + a[3], tr('New value  ') + b[3]])
        for sample in dict.fromkeys(s[2].example for s in (a, b) if s[2]):
            lines.append(f"{sample}    {verdict(a[2], sample)} → {verdict(b[2], sample)}")
        attrs = a[4] | b[4]
        if changed.intersection(attrs):
            attrs &= changed
        targets = {"Classes/" + c.id: tr("Class") + " · " + c.code}
        for attr in sorted(attrs):
            field = new.attributes.get(attr) or old.attributes[attr]
            targets["Attributes/" + attr] = tr("Attribute") + " · " + field.code
            for key, decision in new.requirements.items():
                obj, field, stage = key.split("/")
                if obj == c.id and field == attr:
                    lines.append(f"{new.attributes[attr].code} · {new.stages[stage]} · "
                                 f"{tr(STATES[decision['state']])} · {decision['reason']}")
        for profile, settings in new.profiles.items():
            for target, name in settings["mappings"].items():
                if target in targets:
                    lines.append(f"{profile_label(profile)} · {targets[target]} → {name}")
    title = " · ".join(filter(None, (tr("Project"), project.name, project.code)))
    return "\n".join([title, *lines]) if lines else ""
