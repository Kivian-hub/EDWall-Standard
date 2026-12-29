"""Export an addressed synthetic E04 plus an independently installed inspection policy.

The legacy envelope and the native tables remain unchanged. The operator must
pin the returned policy independently at Audit and Handover.
"""
import csv
from collections import Counter
from hashlib import sha256
from io import BytesIO, StringIO
import json
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from src.adapters.revisions import publication
from src.exchange.contract import EDWALL, EDWALL_PROFILE
from src.exchange.files import csv_records
from src.exchange.package import Package
from src.model.evidence import validate_policy


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def native_csv(tables):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, rows in sorted(tables.items()):
            text = StringIO(newline="")
            csv.writer(text).writerows(csv_records(name, rows, EDWALL))
            archive.writestr(ZipInfo(name + ".csv"), text.getvalue().encode(), compress_type=ZIP_DEFLATED)
    return output.getvalue()


def project_rules(tables, stage, classes, policies):
    """Match each policy to one effective Standard cell, including inherited rules."""
    applicable = [r for r in tables["Requirements"] if r["stage_id"] == stage and r["class_id"] in classes]
    if {r["id"] for r in applicable} != set(policies) or {r["class_id"] for r in applicable} != classes:
        raise ValueError("An explicit policy is required for every cell and every selected class.")
    attrs = {r["id"]: r for r in tables["Attributes"]}
    snapshot = json.loads("".join(row["payload"] for row in tables["StandardSnapshot"]))
    model = json.loads(snapshot["standard"])
    rules = []
    for cell in sorted(applicable, key=lambda row: row["id"]):
        key, obj, prop = cell["id"], cell["class_id"], cell["attribute_id"]
        policy = policies[key]
        inherited = json.loads(cell["format"]).get("inherited") if cell.get("format") else None
        decision = model["requirements"]["/".join((inherited or obj, prop, stage))]
        if "evidencePolicy" in decision and validate_policy(decision["evidencePolicy"], cell["state"]) != policy:
            raise ValueError("The inspection must match the published evidence type and criticality.")
        if (set(policy) != {"criticality", "evidence"} or policy["criticality"] not in ("blocking", "advisory")
                or policy["evidence"] not in ("dataSheet", "certificate", "register")
                or cell["state"] == "required" and policy["criticality"] != "blocking"):
            raise ValueError("Invalid evidence type or criticality for " + key)
        attr = attrs[prop]
        definitions = model.get("definitions", {})
        definition = definitions.get("property/" + obj + "/" + prop, definitions.get("attribute/" + prop, {}))
        minimum = max(int(cell["state"] == "required"), int(definition.get("minimum", 0)))
        maximum = definition.get("maximum", "1")
        kind = json.loads(attr["format"])["kind"]
        reasons = []
        if cell["state"] == "undetermined":
            reasons.append("unknown-applicability")
        if (definition or obj + "/" + prop in model.get("bindings", {}) or kind == "fixedByClass"
                or model.get("basis", {}).get("propagate") and (definitions or model.get("bindings"))):
            reasons.append("extended-constraint")
        if maximum != "1" or minimum > 1:
            reasons.append("multiple-values")
        if cell["state"] != "notApplicable" and not cell["data_source"]:
            reasons.append("unknown-source")
        rules.append(dict(id=key, classId=obj, propertyId=prop, state=cell["state"], kind=kind,
                          minimum=minimum, maximum=maximum, unit=attr["unit_id"], low=attr["minimum"],
                          high=attr["maximum"], length=attr["length"], source=cell["data_source"],
                          codes=sorted(v["code"] for v in tables["ListValues"] if v["list_id"] == prop),
                          losses=reasons, **policy))
    return rules


# The recipient installs the inspection policy separately from the native publication.
# These bounds belong to that profile and do not constrain the project catalogue.
_INSPECTION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
_ASSET_FIELDS = {"objectId", "classId", "site", "position", "instance", "sourceCode", "aliases", "revision"}


def _present(value):
    return isinstance(value, str) and value.strip() and "\0" not in value


def _identifier(value):
    return _present(value) and _INSPECTION_ID.fullmatch(value)


def _asset_index(assets):
    if not isinstance(assets, (list, tuple)) or not 1 <= len(assets) <= 2000:
        raise ValueError("Select between 1 and 2000 objects for inspection.")
    result = {}
    for item in assets:
        if (not isinstance(item, dict) or item.keys() != _ASSET_FIELDS
                or not all(_present(item[k]) for k in _ASSET_FIELDS - {"aliases"})
                or not isinstance(item["aliases"], list) or not all(map(_present, item["aliases"]))):
            raise ValueError("Specify the site, position, instance, source and revision of every object.")
        if not _identifier(item["objectId"]) or not _identifier(item["classId"]):
            raise ValueError("Use valid object and class identifiers of up to 96 characters.")
        if item["objectId"] in result:
            raise ValueError("Duplicate object identifiers.")
        result[item["objectId"]] = item
    return result


def _check_scope(assets, rules):
    if not 1 <= len(rules) <= 2000 or not all(_identifier(r["propertyId"]) for r in rules):
        raise ValueError("Select up to 2000 inspection rules with valid property identifiers.")
    # The recipient evaluates every class match, including exclusions and unknown applicability.
    # Count before expanding. Neither the number of observed values nor a full cross join is correct.
    cells = Counter(rule["classId"] for rule in rules)
    if sum(cells[asset["classId"]] for asset in assets) > 10000:
        raise ValueError("This inspection exceeds 10000 object checks. Select a smaller scope.")


def inspection_package(store, project, revision, *, scope, stage, organization, assets,
                       policies, geometry, created_at, package_id):
    """Build the attribute and geometry inspection subset from a frozen publication."""
    _asset_index(assets)
    if not all(_present(value) for value in (organization, scope, stage)):
        raise ValueError("Specify an organization, scope and stage.")
    snapshot = publication(store, project, revision)
    tables = Package(snapshot, EDWALL_PROFILE, EDWALL).assemble()
    classes = {asset["classId"] for asset in assets}
    roles = {r["id"]: r["role"] for r in tables["Classes"]}
    if (not classes or any(roles.get(k) not in ("tag", "equipment") for k in classes)
            or set(geometry) != classes or any(x not in ("required", "notApplicable") for x in geometry.values())):
        raise ValueError("Select unique object IDs and decide geometry for each in-scope class.")
    if (any(r["class_id"] in classes and r["stage_id"] == stage for r in tables["DocumentRequirements"])
            or any({r["from_id"], r["to_id"]} <= classes for r in tables["Relations"])):
        raise ValueError("Document and relationship checks require a wider profile.")
    rules = project_rules(tables, stage, classes, policies)
    _check_scope(assets, rules)
    categories = {"data"}
    if "required" in geometry.values():
        categories.add("geometry")
    data = dict(recipient="Handover", stageId=stage, sourcePackageId=tables["Manifest"][0]["package_id"],
                nativeVersion=EDWALL, format="csv", publicationSha256=snapshot.checksum,
                classes=[dict(classId=k, role=roles[k]) for k in sorted(classes)], documents=[], relations=[],
                geometry=[dict(classId=k, state=geometry[k], reason="Operator-selected model scope")
                          for k in sorted(classes)],
                completeness=[dict(category=k, state="required" if k in categories else "notApplicable",
                                   reason="Synthetic attribute and model scope")
                              for k in ("data", "geometry", "documents", "relations", "criticalFindings")])
    files = {"data/native.zip": native_csv(tables), "data/payload.json": encode(data)}
    manifest = encode(dict(schemaVersion="0.1.0", payloadVersion="0.2.0", producer="edwall-standard",
                           kind="standard", profileVersion="0.2.0", purpose="E04", projectId=project,
                           revision=revision, packageId=package_id, scope=scope, synthetic=True, inputs=[],
                           createdAt=created_at, completeness="complete", limitations=["Synthetic inspection only"],
                           files=[dict(path=k, bytes=len(v), sha256=digest(v)) for k, v in files.items()]))
    policy = encode(dict(schema="edwall.inspection.v1", manifestSha256=digest(manifest),
                         projectId=project, scope=scope, stageId=stage, revision=revision,
                         organization=organization, assets=sorted(assets, key=lambda a: a["objectId"]), rules=rules))
    if len(policy) > 2 * 1024 * 1024:
        raise ValueError("The inspection policy exceeds 2 MiB. Select a smaller scope.")
    return manifest, files, policy


def compare_rules(before, after):
    """Report semantic changes by stable class, attribute and stage ID, ignoring row order."""
    old, new = (json.loads(raw) for raw in (before, after))
    if any(old[k] != new[k] for k in ("projectId", "organization", "scope", "stageId", "schema")):
        raise ValueError("Select policies in the same project and scope.")
    left, right = ({r["id"]: r for r in obj["rules"]} for obj in (old, new))
    if len(left) != len(old["rules"]) or len(right) != len(new["rules"]):
        raise ValueError("Ambiguous rule IDs.")
    # Even an unchanged rule needs another review after replacement of the asset.
    # Keep each exact record. Equal position labels are not an object identity.
    old_assets, new_assets = _asset_index(old["assets"]), _asset_index(new["assets"])
    for policy in (old, new):
        _check_scope(policy["assets"], policy["rules"])
    by_class = {}
    for index in (old_assets, new_assets):
        for uid, asset in index.items():
            by_class.setdefault(asset["classId"], set()).add(uid)
    changes = []
    for key in sorted(left.keys() | right.keys()):
        previous, current = left.get(key), right.get(key)
        scope = set().union(*(by_class.get(rule["classId"], set()) for rule in (previous, current) if rule))
        replaced = sorted(uid for uid in scope if old_assets.get(uid) != new_assets.get(uid))
        if previous == current and not replaced:
            continue
        delta = dict(id=key, before=previous, after=current,
                     affected=sorted(scope) if previous != current else replaced)
        if replaced:
            delta["assetChanges"] = [dict(before=old_assets.get(uid), after=new_assets.get(uid))
                                     for uid in replaced]
        changes.append(delta)
    return changes


def preview_policy(raw):
    """Enumerate the scope before importing facts. Losses never count as exemptions."""
    policy = json.loads(raw)
    index = _asset_index(policy["assets"])
    _check_scope(policy["assets"], policy["rules"])
    assets = {}
    for item in index.values():
        assets.setdefault(item["classId"], []).append(item["objectId"])
    rows = []
    for rule in sorted(policy["rules"], key=lambda r: r["id"]):
        selected = sorted(assets.get(rule["classId"], ()))
        state = rule["state"]
        status = ("unsupported" if rule["losses"] else "empty" if not selected else
                  "excluded" if state == "notApplicable" else
                  "applicable" if state in ("required", "optional") else "unknown")
        rows.append(dict(ruleId=rule["id"], status=status, state=state, objects=selected,
                         source=rule["source"], evidence=rule["evidence"], criticality=rule["criticality"],
                         losses=rule["losses"], unit=rule["unit"], minimum=rule["minimum"], maximum=rule["maximum"]))
    usable = {item for row in rows if row["status"] == "applicable" and row["state"] == "required"
              for item in row["objects"]}
    complete = (bool(usable) and usable == {a["objectId"] for a in policy["assets"]}
                and all(row["status"] in ("applicable", "excluded") for row in rows))
    return dict(scope=policy["scope"], stageId=policy["stageId"], publication=policy["revision"],
                covered=complete, rules=rows)
