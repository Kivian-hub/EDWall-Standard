"""Report incompatible data before creating a basic format file."""
from collections import defaultdict
from src.i18n import tr
from src.exchange.evidence import unsupported_policies
from src.model.profiles import check_profile
from src.model.registers import kind


def mask_assignment_issues(model, catalog, version):
    return [tr('Schema {0} supports one mask per class. {1} has {2}.').format(version, c.code, len(entries))
            for c in catalog.classes if len(entries := model.effective_masks(catalog, c.id)[0]) > 1]


def blockers(model, catalog, version="1.0.0"):
    issues = mask_assignment_issues(model, catalog, version)
    issues.extend(unsupported_policies(model, catalog))
    config = model.profiles.get("Synapse")
    if config is None:
        issues.append(tr("Configure profile {0}.").format(tr("Basic format")))
    elif config["dialect"] != "ECMAScript":
        issues.append(tr("Select ECMAScript and a limit of at most 2048 characters in Profiles."))
    else:
        try:
            check_profile(model,catalog,"Synapse")
        except ValueError as exc:
            issues.append(str(exc))
    if version == "2.0.0":
        return issues
    names = {c.id:c.code for c in catalog.classes}
    names.update({k:v.code for k,v in model.attributes.items()})
    groups = defaultdict(list)
    for c in catalog.classes:
        if c.role == "general":
            groups["General"].append(c.code)
    for key, row in sorted(model.definitions.items()):
        if key == "policy":
            continue
        ids = key.split("/")[1:]
        title = " / ".join(names.get(k,k) for k in ids)
        if isinstance(row,dict):
            title = row.get("Id") or title
            if kind(key)=="naming":
                title = names.get(row["Target"][6:],"?")+" → "+model.definitions[row["Template"]]["Id"]
        groups[kind(key)].append(title or key)
    if groups:
        issues.append(tr("Basic format 1.0.0 cannot represent these records. No fields were discarded."))
        for label, records in groups.items():
            issues.append(f"{label} ({len(records)}) · " + ", ".join(records[:5]) +
                          (" …" if len(records)>5 else ""))
    return issues


def require_supported(model, catalog):
    issues = blockers(model,catalog)
    if issues:
        raise ValueError("\n".join(issues))


def limitations(rows, catalog, *, technical=True):
    names = {c.id:c.code for c in catalog.classes}
    def explain(reason):
        if reason == "dialect":
            return tr("The basic format does not support this expression syntax.")
        if reason == "length":
            return tr("This expression exceeds the length limit for the basic format.")
        return tr("This element needs a source constraint supported by the basic format.")
    return [tr("Validation unavailable") + " · " + names[r["class_id"]] + " · " +
            (r["template_id"] if technical else r["template_id"].removeprefix("template/")) + " · " +
            explain(r["limitation"]) + (" · " + r["limitation"] if technical else "")
            for r in rows.get("ClassTemplates", ()) if r["limitation"]]
