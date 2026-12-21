"""Compare the effective tag rules of two drafts without mutating either one."""
from src.i18n import tr
from src.model.standard import STATES


def evaluate(model, catalog, obj):
    key, owner = model.effective(catalog, obj)
    if not key:
        return None, "", None, tr('No assignment'), set()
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


def impact(project, catalog, old, new, previous=None):
    if not old.nominations:
        return ""
    lines = []
    changed = {k for k in old.attributes if old.attributes[k] != new.attributes.get(k)}
    for c in catalog.classes:
        a, b = evaluate(old, previous or catalog, c.id), evaluate(new, catalog, c.id)
        if (not a[0] and not b[0]) or (a == b and not changed.intersection(a[4])):
            continue
        old_name = old.rules[a[0]]["name"] if a[0] else tr("No mask")
        new_name = new.rules[b[0]]["name"] if b[0] else tr('No mask')
        lines.extend(["", f"{c.name} · {c.code} · {c.role} · {old_name} → {new_name}",
                      tr('Before    ') + a[3], tr('New value  ') + b[3]])
        for sample in dict.fromkeys(s[2].example for s in (a, b) if s[2]):
            lines.append(f"{sample}    {verdict(a[2], sample)} → {verdict(b[2], sample)}")
        attrs = a[4] | b[4]
        if changed.intersection(attrs):
            attrs &= changed
        targets = {"Classes/" + c.id}
        for attr in sorted(attrs):
            targets.add("Attributes/" + attr)
            for key, decision in new.requirements.items():
                obj, field, stage = key.split("/")
                if obj == c.id and field == attr:
                    lines.append(f"{new.attributes[attr].code} · {new.stages[stage]} · "
                                 f"{tr(STATES[decision['state']])} · {decision['reason']}")
        for profile, settings in new.profiles.items():
            for target, name in settings["mappings"].items():
                if target in targets:
                    lines.append(f"{profile} · {target} → {name}")
    return "\n".join([tr('Project · {0} · {1}').format(project.name, project.id), *lines]) if lines else ""
