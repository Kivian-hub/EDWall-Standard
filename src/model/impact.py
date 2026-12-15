"""Compare the effective tag rules of two drafts without mutating either one."""
from src.model.standard import STATES


def evaluate(model, catalog, obj):
    key, owner = model.effective(catalog, obj)
    if not key:
        return None, "", None, "Нет назначения", set()
    rule = model.rules[key]
    attrs = {model.blocks[b].attribute for b in rule["order"]} - {""}
    try:
        mask = model.calculate(catalog, obj, key)
        return key, owner, mask, mask.expression, attrs
    except ValueError as exc:
        return key, owner, None, str(exc), attrs


def verdict(mask, example):
    if not mask:
        return "нет проверки"
    try:
        result = mask.inspect(example)
    except ValueError as exc:
        return str(exc)
    if result.startswith("Блок"):
        return "отказ"
    return result.lower()


def impact(project, catalog, old, new):
    if not old.nominations:
        return ""
    lines = []
    changed = {k for k in old.attributes if old.attributes[k] != new.attributes.get(k)}
    for c in catalog.classes:
        a, b = (evaluate(m, catalog, c.id) for m in (old, new))
        if not a[0] or (a == b and not changed.intersection(a[4])):
            continue
        old_name = old.rules[a[0]]["name"]
        new_name = new.rules[b[0]]["name"] if b[0] else "Без маски"
        lines.extend(["", f"{c.name} · {c.code} · {c.role} · {old_name} → {new_name}",
                      "Было    " + a[3], "Будет  " + b[3]])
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
                                 f"{STATES[decision['state']]} · {decision['reason']}")
        for profile, settings in new.profiles.items():
            for target, name in settings["mappings"].items():
                if target in targets:
                    lines.append(f"{profile} · {target} → {name}")
    return "\n".join([f"Проект · {project.name} · {project.id}", *lines]) if lines else ""
