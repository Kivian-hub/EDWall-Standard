"""Pilot IDS projection of explicitly mapped equipment code lists from a native publication."""
from collections import defaultdict
import json
import re
from xml.etree import ElementTree as ET

from src.adapters.revisions import read_publication
from src.exchange.contract import EDWALL, EDWALL_PROFILE, validate
from src.exchange.edwall import payload
from src.exchange.evidence import package_policies
from src.exchange.package import Package
from src.model.profiles import digest
from src.model.tagging import ancestors
from src.i18n import tr


IDS = "http://standards.buildingsmart.org/IDS"
XSD = "http://www.w3.org/2001/XMLSchema"
ENTITIES = {"IFCPUMP", "IFCVALVE", "IFCELECTRICMOTOR"}
FIELDS = {"entity", "propertySet", "baseName", "dataType"}
INVALID_XML = re.compile(r"[\x00-\x1f\ud800-\udfff\ufffe\uffff]")


def _text(value):
    return (isinstance(value, str) and 0 < len(value) <= 255 and value.strip() == value
            and not INVALID_XML.search(value))


def _publication(rows):
    """Verify both the package and its derivation, even if a table digest was recomputed."""
    validate(rows)
    head = rows["Manifest"][0]
    if head["schema_version"] != EDWALL or head["profile"] != EDWALL_PROFILE:
        raise ValueError(tr("Select a complete EDWall-3D export with its published revision."))
    source = next(row for row in rows["Sources"] if row["id"] == "project")
    snap = read_publication(payload(rows), source["checksum"], head["project_id"], head["revision"])
    if Package(snap, EDWALL_PROFILE, EDWALL).assemble()["Manifest"][0]["package_id"] != head["package_id"]:
        raise ValueError(tr("The tables differ from the published revision. Export it again."))
    return snap


def _targets(mapping, cells):
    """One equipment class per IFC entity and one property per rule, with no implicit mapping."""
    entities, classes, properties = {}, {}, set()
    if not isinstance(mapping, dict) or not mapping.keys() <= cells.keys():
        raise ValueError(tr("Select requirements from the chosen stage."))
    for key, target in mapping.items():
        if (not isinstance(target, dict) or target.keys() != FIELDS or not all(map(_text, target.values()))
                or target["entity"] not in ENTITIES or target["dataType"] != "IFCIDENTIFIER"):
            raise ValueError(tr("Check the IFC entity, property set, property name and identifier type."))
        entity, obj = target["entity"], cells[key]["class_id"]
        prop = (entity, target["propertySet"], target["baseName"])
        if (classes.setdefault(entity, obj) != obj or entities.setdefault(obj, entity) != entity
                or prop in properties):
            raise ValueError(tr("Each IFC entity needs a single class and distinct properties."))
        properties.add(prop)


def preview(rows, mapping):
    """Inventory the entire publication. Only selected, lossless cells can enter the draft."""
    snap = _publication(rows)
    head = rows["Manifest"][0]
    model = snap.model
    if (not isinstance(mapping, dict) or mapping.keys() != {"ifcVersion", "packageId", "stageId", "properties"}
            or mapping["ifcVersion"] != "IFC4" or mapping["packageId"] != head["package_id"]
            or not isinstance(mapping["stageId"], str) or mapping["stageId"] not in model.stages):
        raise ValueError(tr("Use an IFC4 mapping for this export and one published stage."))
    stage, targets = mapping["stageId"], mapping["properties"]
    cells = {r["id"]: r for r in rows["Requirements"] if r["stage_id"] == stage}
    _targets(targets, cells)
    classes = {r["id"]: r for r in rows["Classes"]}
    attrs = {r["id"]: r for r in rows["Attributes"]}
    policies = package_policies(rows, structured=True)
    codes = defaultdict(list)
    for value in rows["ListValues"]:
        codes[value["list_id"]].append(value["code"])
    names = {r["id"]: r["name"] for r in rows["Rules"]}
    result, omitted, chains = [], [], {}

    for row in sorted(rows["Requirements"], key=lambda r: r["id"]):
        uid, obj, attr = row["id"], row["class_id"], row["attribute_id"]
        stage_id = row["stage_id"]
        field, definition = attrs[attr], model.attributes[attr]
        reasons = []
        if uid not in cells:
            reasons.append("designation" if stage_id == "@tag" else "otherStage")
        elif uid not in targets:
            reasons.append("unmapped")
        if row["role"] != "equipment":
            reasons.append("role")
        if row["state"] != "required":
            reasons.append(row["state"])
        if uid in policies:
            reasons.append("evidence")
        if not row["data_source"]:
            reasons.append("source")
        if definition.kind != "list" or not codes[attr] or not all(map(_text, codes[attr])):
            reasons.append("values")
        chain = ancestors(snap.catalog, obj, chains)
        if ("attribute/" + attr in model.definitions or
                any("property/" + owner + "/" + attr in model.definitions
                    or owner + "/" + attr in model.bindings for owner in chain)):
            reasons.append("constraints")
        entry = dict(ruleId=uid, classId=obj, propertyId=attr, stageId=stage_id,
                     classCode=classes[obj]["code"], propertyCode=definition.code,
                     stage=model.stages.get(stage_id, ""), role=row["role"], state=row["state"],
                     source=row["data_source"], disciplineId=row["discipline_id"],
                     evidence=policies.get(uid), unit=field["unit_id"], listId=field["list_id"],
                     owner=json.loads(row["format"] or "{}").get("inherited") or obj,
                     target=targets.get(uid), reasons=reasons)
        if reasons:
            omitted.append(entry)
        else:
            if not all(map(_text, (entry["classCode"], entry["propertyCode"], entry["stage"], uid))):
                raise ValueError(tr("Check the length and characters in the rule names and identifiers."))
            result.append(dict(entry, codes=sorted(codes[attr])))

    for table, reason in (("DocumentRequirements", "document"), ("Relations", "relation"),
                          ("ClassRules", "mask")):
        for row in sorted(rows[table], key=lambda r: r["id"]):
            obj = row.get("class_id") or row.get("from_id")
            other = row.get("document_id") or row.get("to_id")
            title = classes[other]["code"] if other else names[row["rule_id"]]
            omitted.append(dict(ruleId=row["id"], classCode=classes[obj]["code"], propertyCode=title,
                                stage=model.stages.get(row.get("stage_id"), ""), state=row.get("state"),
                                reasons=[reason], target=None))

    plan = dict(projectId=snap.project, revision=snap.event.revision, publicationSha256=snap.checksum,
                packageId=head["package_id"], ifcVersion="IFC4", stageId=stage, stage=model.stages[stage],
                draftOnly=True, independentValidation=False, fullCompliance=False,
                supported=result, omitted=omitted,
                blocked=not result or any(row["target"] is not None for row in omitted))
    return dict(plan, reviewSha256=digest(plan))


def draft(rows, mapping, reviewed):
    """Regenerate the plan. Never trust a review file or a supplied list of allowed codes."""
    plan = preview(rows, mapping)
    if plan["reviewSha256"] != reviewed:
        raise ValueError(tr("The selection has changed. Review the current requirements again."))
    if plan["blocked"]:
        raise ValueError(tr("Resolve all unsupported selections before creating a draft."))
    root = ET.Element("ids", {"xmlns": IDS, "xmlns:xs": XSD})
    info = ET.SubElement(root, "info")
    ET.SubElement(info, "title").text = "EDWall · IFC4 · Draft · " + plan["revision"]
    specs = ET.SubElement(root, "specifications")

    def literal(parent, field, value):
        ET.SubElement(ET.SubElement(parent, field), "simpleValue").text = value

    for cell in plan["supported"]:
        target = cell["target"]
        name = " · ".join((cell["classCode"], cell["propertyCode"], cell["stage"]))
        spec = ET.SubElement(specs, "specification", name=name, identifier=cell["ruleId"], ifcVersion="IFC4")
        scope = ET.SubElement(spec, "applicability", minOccurs="0", maxOccurs="unbounded")
        literal(ET.SubElement(scope, "entity"), "name", target["entity"])
        prop = ET.SubElement(ET.SubElement(spec, "requirements"), "property",
                             dataType=target["dataType"], cardinality="required")
        literal(prop, "propertySet", target["propertySet"])
        literal(prop, "baseName", target["baseName"])
        restriction = ET.SubElement(ET.SubElement(prop, "value"), "xs:restriction", base="xs:string")
        for code in cell["codes"]:
            ET.SubElement(restriction, "xs:enumeration", value=code)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
