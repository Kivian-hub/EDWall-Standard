"""Collect findings for a single revision without altering the project."""
from src.model.profiles import DESTINATIONS, checked_settings, mask_errors, targets
from src.model.standard import UNITS


def diagnose(model, catalog):
    rows = []

    def issue(group, key, field, message, severity="error", **details):
        rows.append(dict(group=group, key=key, field=field, message=message,
                         severity=severity, **details))

    if not model.profiles or not catalog.classes:
        issue("standard", "", "profiles", "Добавьте классы и профиль выгрузки.")
    for k, a in model.attributes.items():
        chain = model.layers.get(k, {})
        source = chain.get("base", model.basis.get("copies", {}).get(k, {}))
        if source.get("unresolved") and a.kind != "list":
            issue("attributes", k, "values", f"Уточните справочники CFIHOS · {a.code} · "
                  + str(source.get("picklist") or a.ru))
        if a.quantity in UNITS and a.unit not in UNITS[a.quantity]:
            issue("attributes", k, "unit", f"{a.code} · единица {a.unit} не относится к {a.quantity}.")
        if not a.en:
            issue("attributes", k, "en", f"{a.code} · добавьте название EN.", "hint")
    for cell, rule in model.requirements.items():
        obj, attr, stage = cell.split("/")
        a = model.attributes[attr]
        si = (rule.get("rdl") or rule.get("copied") or {}).get("si")
        if si and a.unit and si != a.unit:
            issue("attributes", attr, "unit", f"{a.code} · в требовании {si}, в атрибуте {a.unit}.",
                  "warning", obj=obj, stage=stage)
        if rule["state"] == "undetermined" and stage != model.basis.get("stage"):
            issue("attributes", attr, "state", f"{a.code} · не определено требование на стадии "
                  + model.stages[stage], "suggestion", obj=obj, stage=stage)
    masks = {}
    if model.nominations:
        for c in catalog.classes:
            rule, owner = model.effective(catalog, c.id)
            if rule:
                try:
                    masks[c.id] = rule, owner, model.calculate(catalog, c.id, rule)
                except ValueError as exc:
                    issue("rules", rule, "order", str(exc), obj=c.id)
    available = targets(model, catalog)
    for dest in model.profiles:
        try:
            if dest not in DESTINATIONS:
                raise ValueError("Неизвестный профиль " + dest)
            config = checked_settings(model, dest)
        except ValueError as exc:
            issue("profiles", dest, "dialect", str(exc))
            continue
        for missing in sorted(config["mappings"].keys() - available.keys()):
            issue("profiles", dest, "mappings", f"{dest} · устаревшее сопоставление {missing}.")
        for obj, rule, pos, message in mask_errors(model, catalog, dest, config, masks):
            issue("rules", rule, "order", message, obj=obj, position=pos, profile=dest)
    order = ("error", "warning", "suggestion", "hint")
    return sorted(rows, key=lambda row: order.index(row["severity"]))
