"""Human-readable inventory for the native and browser editors. Never modify exchange rows."""
import re

from src.exchange.contract import EDWALL
from src.exchange.synapse import limitations
from src.i18n import language, tr
from src.model.classes import ROLE_NAMES
from src.model.profiles import DESTINATIONS
from src.model.standard import STATES

TABLE_LABELS = {
    "Manifest": "Package contents",
    "Schema": "Table structure",
    "Sources": "Sources",
    "Layers": "Layers",
    "Overrides": "Overrides",
    "Classes": "Classes",
    "Hierarchy": "Hierarchy",
    "Relations": "Relationships",
    "Attributes": "Attributes",
    "Units": "Units",
    "Lists": "Code lists",
    "ListValues": "List values",
    "Translations": "Translations",
    "Stages": "Stages",
    "Disciplines": "Disciplines",
    "Requirements": "Requirements",
    "DocumentRequirements": "Document requirements",
    "Rules": "Rules",
    "Blocks": "Tag components",
    "RuleBlocks": "Rule components",
    "ClassRules": "Class rules",
    "Mappings": "Mappings",
    "StandardSnapshot": "Published standard",
    "Definitions": "Definitions",
    "DefinitionChunks": "Definition parts",
    "ClassProperties": "Class properties",
    "ClassTemplates": "Class templates",
    "TemplateParts": "Template components",
}


def dictionary_titles(rows):
    """Resolve generated library references once, preserving external names and business codes."""
    names = {r["id"]: "CFIHOS" for r in rows["Sources"]
             if re.fullmatch(r"CFIHOS · [0-9a-f]{32}", r["name"])}
    if not names:
        return names
    classes = {c["id"]: c for c in rows["Classes"]}
    for c in classes.values():
        if c["layer_id"] in names:
            names[c["layer_id"]] = f"CFIHOS · {c['code']} · {tr(ROLE_NAMES[c['role']])}"
    for r in rows["Relations"]:
        if r["layer_id"] in names:
            left, right = classes[r["from_id"]], classes[r["to_id"]]
            names[r["layer_id"]] = f"CFIHOS · {left['code']} → {right['code']}"
    for r in rows["Overrides"]:
        key = r["base_layer_id"]
        if key in names and key.startswith("copy-") and r.get("old_value"):
            if r["target_table"] == "Classes" and r["field"] == "code":
                names[key] = f"CFIHOS · {r['old_value']}"
            elif r["target_table"] == "Attributes" and r["field"] == "format":
                import json
                try:
                    original = json.loads(r["old_value"])
                except (ValueError, TypeError, RecursionError):
                    continue
                if isinstance(original, dict) and isinstance(original.get("code"), str):
                    names[key] = f"CFIHOS · {original['code']}"
    return names


def source_titles(rows, snapshot, project_name):
    names = {"project": project_name, "customer": tr("Customer"), "corporate": tr("Corporate"),
             "base": snapshot.model.basis.get("name") or tr("Local base")}
    names.update(dictionary_titles(rows))
    return [f"{names.get(row['id'], row['name'])} · {row['version']}" for row in rows["Sources"]]


def validation_masks(rows):
    """Allocation-only templates do not participate in checking a designation."""
    yield from rows["ClassRules"]
    for item in rows.get("ClassTemplates", ()):
        if "Validation" in item["purpose"].split():
            yield item


def transfer_status(rows):
    """Assess automatic coverage of this projection, never receipt or acceptance."""
    from src.exchange.evidence import package_policies

    header = rows["Manifest"][0]
    checks = list(validation_masks(rows))
    unavailable = {r["id"]: r.get("limitation") or "missing" for r in checks
                   if r.get("limitation") or not r.get("expression")}
    undecided = [r["id"] for r in rows["Requirements"] if r["state"] == "undetermined"]
    documents = [r["id"] for r in rows["DocumentRequirements"] if r["state"] != "notApplicable"]
    policies = package_policies(rows, structured=True)
    blocking = [key for key, item in policies.items() if item["criticality"] == "blocking"]
    return dict(packageId=header["package_id"], profile=header["profile"],
                version=header["schema_version"], revision=header["revision"],
                maskCount=len(checks), usableMasks=len(checks) - len(unavailable),
                unavailableMasks=unavailable, undecided=sorted(undecided),
                separateDocuments=sorted(documents), evidence=policies, blockingEvidence=sorted(blocking),
                automaticCoverage=not (unavailable or undecided or documents or policies))


def transfer_notes(status):
    """A complete copy of a publication does not imply complete validation."""
    notes = []
    if status["blockingEvidence"]:
        notes.append(tr("Full compliance cannot be confirmed until the required supporting records are reviewed."))
    elif not status["automaticCoverage"]:
        notes.append(tr("Automatic checks are incomplete. Review the listed requirements separately."))
    if status["profile"] == "Synapse" and status["version"] == "2.0.0":
        notes.append(tr("Use 2.0.0 only in an isolated test environment. EDWall-3D cannot import this version."))
    return notes


def coverage(rows, snapshot, status=None):
    """Separate a stored definition from its executable expression and actual application."""
    header = rows["Manifest"][0]
    status = status or transfer_status(rows)
    summary = transfer_notes(status)
    unresolved = len(status["undecided"])
    summary.append(tr("Tag checks with a usable expression · {0} of {1}").format(
        status["usableMasks"], status["maskCount"]))
    if status["unavailableMasks"]:
        summary.append(tr("Some definitions are included without an executable check. Do not rely on complete validation."))
    if unresolved:
        # Russian uses the genitive after "for", singular for 1, 21, 31 ... but not 11.
        singular = (unresolved % 10 == 1 and unresolved % 100 != 11
                    if language() == "ru" else unresolved == 1)
        label = (tr("Applicability is undecided for {0} requirement.") if singular
                 else tr("Applicability is undecided for {0} requirements."))
        summary.append(label.format(unresolved))
    if header["schema_version"] == "1.0.0" and "policy" in snapshot.model.definitions:
        summary.append(tr("The local approval policy is outside this exchange profile."))
    if header["schema_version"] == EDWALL:
        from src.exchange.edwall import limitations as mask_limitations
        from src.exchange.evidence import stored_policies
        summary.append(tr("Complete publication snapshot included."))
        summary.extend(stored_policies(snapshot.model, snapshot.catalog, rows["Requirements"]))
        summary.extend(mask_limitations(rows))
    else:
        summary.append(tr(DESTINATIONS[header["profile"]]))
    summary.extend(limitations(rows, snapshot.catalog, technical=False))
    summary.append(tr("Check the import and the applied rules in the receiving system."))
    return summary


def rule_report(rows, snapshot, status=None):
    """Describe the actual projection. An executable expression is not an acceptance receipt."""
    from src.exchange.evidence import selected_policies

    model = snapshot.model
    classes = {c.id: c.code for c in snapshot.catalog.classes}
    stages = model.stages
    transferred, separate, unavailable = [], [], []
    for rule in validation_masks(rows):
        name = (model.rules[rule["rule_id"]]["name"] if "rule_id" in rule
                else model.definitions[rule["template_id"]]["Id"])
        title = " · ".join((tr("Mask"), classes[rule["class_id"]], name))
        if rule.get("limitation") or not rule.get("expression"):
            unavailable.append(title)
        else:
            transferred.append(title)
    for cell in rows["Requirements"]:
        stage = tr("Tagging") if cell["stage_id"] == "@tag" else stages[cell["stage_id"]]
        attribute = model.attributes[cell["attribute_id"]]
        line = " · ".join((tr("Attribute"), classes[cell["class_id"]], attribute.code,
                           stage, tr("Undecided" if cell["state"] == "undetermined" else STATES[cell["state"]])))
        (unavailable if cell["state"] == "undetermined" else transferred).append(line)
    for cell in rows["DocumentRequirements"]:
        group = transferred if cell["state"] == "notApplicable" else separate
        label = "Undecided" if cell["state"] == "undetermined" else STATES[cell["state"]]
        group.append(" · ".join((tr("Document"), classes[cell["class_id"]], classes[cell["document_id"]],
                                 stages[cell["stage_id"]], tr(label))))
    if rows["Manifest"][0]["schema_version"] == EDWALL:
        separate.extend(selected_policies(model, snapshot.catalog, rows["Requirements"]))
    lines = transfer_notes(status or transfer_status(rows))
    for title, items in (
        ("Checks unavailable or undecided", unavailable), ("Separate review required", separate),
        ("Conditions and expressions included", transferred),
    ):
        lines.append(tr(title) + " · " + str(len(items)))
        lines.extend("• " + line for line in sorted(items))
    return lines
