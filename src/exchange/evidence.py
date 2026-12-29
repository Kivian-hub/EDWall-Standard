"""Explain policy transfer without adding columns to existing interchange formats."""
import json

from src.i18n import tr
from src.model.evidence import describe, validate_policy
from src.model.requirement_preview import effective_cell
from src.model.tagging import ancestors


def package_policies(rows, *, structured=False):
    """Index effective requirements by stable key, without treating snapshot chunks as changes."""
    from src.exchange.edwall import payload
    if "StandardSnapshot" not in rows:
        return {}
    model = json.loads(json.loads(payload(rows))["standard"])
    decisions = model.get("requirements", {})
    if not any("evidencePolicy" in item for item in decisions.values()):
        return {}
    classes = {item["id"]: item["code"] for item in rows["Classes"]}
    attributes = {item["id"]: json.loads(item["format"])["code"] for item in rows["Attributes"]}
    stages = {item["id"]: item["name"] for item in rows["Stages"]}
    policies = {}
    for row in rows["Requirements"]:
        obj, prop, stage = row["class_id"], row["attribute_id"], row["stage_id"]
        if stage == "@tag":
            continue
        owner = json.loads(row["format"] or "{}").get("inherited") or obj
        decision = decisions.get("/".join((owner, prop, stage)), {})
        if "evidencePolicy" in decision:
            policy = validate_policy(decision["evidencePolicy"], row["state"])
            if structured:
                policies[row["id"]] = policy
                continue
            title = " · ".join((classes[obj], attributes[prop], stages[stage]))
            if owner != obj:
                title += " · " + tr("From class") + " " + classes[owner]
            policies[row["id"]] = dict(title=title, value=describe(policy))
    return policies


def selected_policies(model, catalog, requirements=None):
    """Use direct decisions for preflight and effective cells for assembled tables."""
    if not any("evidencePolicy" in cell for cell in model.requirements.values()):
        return
    classes = {c.id: c for c in catalog.classes}
    roles = {"tag": "Position", "equipment": "Equipment", "document": "Document", "general": "General"}
    if requirements is None:
        keys = model.requirements.keys()
    else:
        keys = (row["id"] for row in requirements if row["stage_id"] != "@tag")
    memo = {}
    for key in keys:
        obj, attr, stage = key.split("/")
        chain = ancestors(catalog, obj, memo) if model.basis.get("propagate") else [obj]
        owner, cell = effective_cell(model, chain, attr, stage)
        if "evidencePolicy" not in cell:
            continue
        policy = validate_policy(cell["evidencePolicy"], cell["state"])
        label = " · ".join((tr(roles[classes[obj].role]), classes[obj].code, model.attributes[attr].code,
                            model.stages[stage], describe(policy)))
        if obj != owner:
            label += " · " + tr("From class") + " " + classes[owner].code
        yield label


def unsupported_policies(model, catalog):
    cells = sorted(selected_policies(model, catalog))
    if not cells:
        return []
    return [tr("This format cannot carry evidence requirements. Export is blocked to avoid losing them."),
            *cells, tr("Select EDWall-3D to keep the published rules for separate review.")]


def stored_policies(model, catalog, requirements):
    cells = sorted(selected_policies(model, catalog, requirements))
    if not cells:
        return []
    return [tr("EDWall-3D stores these evidence requirements in the publication. Review the records separately."),
            *cells, tr("Checking the values alone cannot confirm compliance with these requirements.")]
