"""Collect findings for a single revision without altering the project."""
from src.i18n import tr
from src.model.profiles import DESTINATIONS, profile_label, checked_settings, mask_errors, targets
from src.model.standard import UNITS


def diagnose(model, catalog):
    rows = []

    def issue(group, key, field, message, severity="error", **details):
        rows.append(dict(group=group, key=key, field=field, message=message,
                         severity=severity, **details))

    if not model.profiles or not catalog.classes:
        issue("standard", "", "profiles", tr('Add classes and an export profile.'))
    for k, a in model.attributes.items():
        chain = model.layers.get(k, {})
        source = chain.get("base", model.basis.get("copies", {}).get(k, {}))
        if source.get("unresolved") and a.kind != "list":
            issue("attributes", k, "values", tr('Check dictionaries CFIHOS · {0} · ').format(a.code)
                  + str(source.get("picklist") or a.ru))
        if a.quantity in UNITS and a.unit not in UNITS[a.quantity]:
            issue("attributes", k, "unit", tr('{0} · unit {1} does not belong to {2}.').format(a.code, a.unit, a.quantity))
        if not a.en:
            issue("attributes", k, "en", tr('{0} · add a name EN.').format(a.code), "hint")
    for cell, rule in model.requirements.items():
        obj, attr, stage = cell.split("/")
        a = model.attributes[attr]
        si = (rule.get("rdl") or rule.get("copied") or {}).get("si")
        if si and a.unit and si != a.unit:
            issue("attributes", attr, "unit", tr('{0} · in requirement {1}, in attribute {2}.').format(a.code, si, a.unit),
                  "warning", obj=obj, stage=stage)
        if rule["state"] == "undetermined" and stage != model.basis.get("stage"):
            issue("attributes", attr, "state", tr('{0} · requirement missing at stage ').format(a.code)
                  + model.stages[stage], "suggestion", obj=obj, stage=stage)
    masks = []
    if model.nominations:
        for c in catalog.classes:
            entries, owner = model.effective_masks(catalog, c.id)
            for entry in entries:
                rule = entry["rule"]
                try:
                    masks.append((c.id, rule, owner, model.calculate(catalog, c.id, rule)))
                except ValueError as exc:
                    issue("rules", rule, "order", str(exc), obj=c.id)
    available = targets(model, catalog)
    for dest in model.profiles:
        try:
            if dest not in DESTINATIONS:
                raise ValueError(tr('Unknown profile ') + dest)
            config = checked_settings(model, dest)
        except ValueError as exc:
            issue("profiles", dest, "dialect", str(exc))
            continue
        for missing in sorted(config["mappings"].keys() - available.keys()):
            issue("profiles", dest, "mappings", tr('{0} · obsolete mapping {1}.').format(profile_label(dest), missing))
        for obj, rule, pos, message in mask_errors(model, catalog, dest, config, masks):
            issue("rules", rule, "order", message, obj=obj, position=pos, profile=dest)
    order = ("error", "warning", "suggestion", "hint")
    return sorted(rows, key=lambda row: order.index(row["severity"]))
