"""Substantive review of an E24 return against two pinned training E04 packages."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import datetime

SLOTS = tuple(f"A{i}" for i in range(1, 9))


def require(test, code):
    if not test:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _unique(items):
    result = dict(items)
    require(len(result) == len(items), "DUPLICATE_KEY")
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=_unique)


def one(items, **where):
    found = [x for x in items if all(x[k] == v for k, v in where.items())]
    require(len(found) == 1, "AMBIGUOUS_OR_MISSING")
    return found[0]


def _package(files, root, pin, purpose, project):
    raw = files[root + "manifest.json"]
    require(digest(raw) == pin, "MANIFEST_PIN")
    manifest = parse(raw)
    require(manifest["purpose"] == purpose and manifest["projectId"] == project
            and manifest["synthetic"] is True and manifest["completeness"] == "complete"
            and manifest["producer"] == ("edwall-handover" if purpose == "E24"
                                         else "edwall-standard"), "ROUTE")
    paths = {"data/payload.json", "data/detail.json" if purpose == "E24" else "data/native.zip"}
    require(len(manifest["files"]) == 2 and {f["path"] for f in manifest["files"]} == paths,
            "INVENTORY")
    base = root + ("files/" if purpose == "E24" else "")
    for file in manifest["files"]:
        content = files[base + file["path"]]
        require(len(content) == file["bytes"] and digest(content) == file["sha256"], "ATTACHMENT")
    ref = {key: manifest[key] for key in ("kind", "projectId", "packageId", "revision")}
    return dict(ref, manifestSha256=pin), manifest, parse(files[base + "data/payload.json"])


def _profile(files, version, pin, project, code, delta, label):
    root = f"Handover/{version}/"
    ref, manifest, data = _package(files, root, pin, "E04", project)
    fields = parse(files[root + "fields.json"])
    policy = parse(files[root + "policy.json"])
    require(ref == delta[label] == fields["reference"] and ref["kind"] == "standard"
            and policy["manifestSha256"] == pin and policy["projectId"] == project
            and policy["revision"] == ref["revision"] and manifest["scope"] == policy["scope"]
            and data["publicationSha256"] == delta["publicationSha256"]
            and delta[label + "Fields"] == digest(files[root + "fields.json"])
            and fields["projectCode"] == code and fields["purpose"] == "E04"
            and fields["recipient"] == data["recipient"] == "Handover", "E04_BINDING")
    assets = _unique([(a["objectId"], a) for a in policy["assets"]])
    rules = _unique([((r["classId"], r["propertyId"]), r) for r in policy["rules"]])
    classes = _unique([((c["classId"], c["code"]), c["fields"]) for c in fields["classes"]])
    return assets, rules, classes


def _compare(old, new, delta, exceptions):
    before, previous, definitions = old
    assets, rules, classes = new
    removed, added = set(before) - set(assets), set(assets) - set(before)
    require(not set(assets).intersection(exceptions) and removed <= exceptions
            and sorted(removed) == delta["removed"] and sorted(added) == delta["added"],
            "EXCEPTION")
    dropped = {before[i]["classId"] for i in removed} - {x["classId"] for x in assets.values()}
    require(classes == definitions and rules.keys() == {(cid, s) for cid, _ in classes for s in SLOTS}
            and previous.keys() == rules.keys() | {(cid, s) for cid in dropped for s in SLOTS}
            and len(rules) == delta["rules"], "PROFILE_DRIFT")
    seen = set()
    declared = 0
    for (class_id, code), fields in classes.items():
        require(set(fields) == set(SLOTS), "SLOT_SET")
        for slot, spec in fields.items():
            key = class_id, slot
            rule = rules[key]
            require(rule["unit"] == spec["unit"] and rule["source"].split(" / ")[0] == spec["propertyId"]
                    and rule["state"] == ("required" if spec["required"] else "optional"),
                    "RULE_MISMATCH")
            if spec["unit"] is not None:
                seen.add(key)
                declared += 1
    require(len(seen) == delta["units"] and declared == delta["slotUnits"], "UNIT_COUNT")
    for asset in assets.values():
        require((asset["classId"], asset["sourceCode"]) in classes, "EXACT_CODE")
    return dict(removed=sorted(removed), added=sorted(added), classesByCode=len(classes),
                oldRules=len(previous), removedClasses=sorted(dropped), rules=len(rules),
                unitsByClassSlot=len(seen), unitsByCodeSlot=declared,
                changedUnits=sum(previous[k]["unit"] != r["unit"] for k, r in rules.items()),
                excludedIds=len(exceptions), invalidExamplesRemaining=0)


def _passport(files, scope, project, delta, tag, asset):
    raw = files["passport.json"]
    require(digest(raw) == scope["passportSha256"], "PASSPORT_PIN")
    preview = parse(raw)
    require(preview["format"] == "edwall.handover.preview/1"
            and digest(preview["payload"].encode()) == preview["sha256"], "PASSPORT_BYTES")
    data = parse(preview["payload"])
    binding, position = data["origin"]["binding"], data["position"]
    require(data["standardProjectId"] == project and data["project"] == scope["projectCode"]
            == binding["projectCode"] and binding["e04"] == delta["new"]
            and binding["fieldsSha256"] == delta["newFields"]
            and data["standard"] == scope["routes"]["E24"]["currentSha256"]
            and data["audit"] == scope["routes"]["E18"]["currentSha256"]
            and data["model"] == scope["routes"]["E19"]["currentSha256"]
            and position["package"] == scope["ds"] and position["tag"] == scope["tag"]
            and position["objectId"] == scope["objectId"] and position["globalId"] == tag["GlobalId"]
            and position["revision"] == asset["revision"] and position["classId"] == asset["classId"],
            "PASSPORT_BINDING")
    history = data["history"]
    require([e["action"] for e in history] == ["prepare", "technical_decision", "review",
                                              "approve", "release", "accept"]
            and all(e["project"] == data["project"] and e["object"] == scope["ds"]
                    and e["revision"] == "02" and e["sourceSha256"] == scope["tagsSha256"]
                    for e in history), "DS_HISTORY")
    return data


def review(files, project, code):
    """Read only frozen bytes supplied by the local registrar after Contracts intake."""
    scope, delta = parse(files["scope.json"]), parse(files["Handover/delta.json"])
    require(code == scope["projectCode"] and scope["edition"] == "03"
            and digest(files["case/Tags.csv"]) == scope["tagsSha256"], "CASE_PIN")
    pins = scope["routes"]["E24"]
    ref, envelope, request = _package(files, "E24/", pins["requestSha256"], "E24", project)
    detail = parse(files["E24/files/data/detail.json"])
    require(envelope["inputs"] == [delta["old"]] and detail["parent"] == delta["old"]
            and request["subjectId"] == delta["old"]["packageId"]
            and detail["owner"] == "Standard" and detail["projectCode"] == code
            and request["actorId"] == code + "-R03" and ref["kind"] == "proposal"
            and pins["parentSha256"] != pins["currentSha256"], "REQUEST_PARENT")
    change = one(request["changes"])
    require(change["profile"] == "Handover"
            and change["naming"] == ["projectId", "objectId", "objectRevision"]
            and change["passport"] == ["document", "revision", "page", "sha256", "decisionId", "unit"]
            and request["reason"] == ("Keep units and exact class codes in the handover profile, "
                                      "exclude invalid examples and preserve field history."), "UNREVIEWED_CHANGE")
    old = _profile(files, "inputs-3", pins["parentSha256"], project, code, delta, "old")
    new = _profile(files, "A2", pins["currentSha256"], project, code, delta, "new")
    native = digest(files["Handover/A2/data/native.zip"])
    require(native == digest(files["Handover/inputs-3/data/native.zip"]), "NATIVE_CHANGED")
    mapping = parse(files["mapping.json"])
    require(mapping["projectId"] == code, "MAPPING")
    checks = _compare(old, new, delta, {x["id"] for x in mapping["exceptions"]})
    oid = scope["objectId"]
    tags = csv.DictReader(io.StringIO(files["case/Tags.csv"].decode("utf-8-sig")), delimiter=";")
    tag = one(tags, ID=oid)
    asset = new[0][oid]
    cid, symbol = asset["classId"], asset["sourceCode"]
    require(asset == old[0][oid] and asset["site"] == code and detail["objectId"] == oid
            and scope["tag"] == detail["tag"] == tag["Тег"] == asset["position"]
            and cid == change["classId"] == detail["classId"] == tag["Класс"]
            and asset["revision"] == detail["objectRevision"] and symbol == tag["Код"]
            and scope["ds"] == tag["Пакет"], "POSITION")
    passport = _passport(files, scope, project, delta, tag, asset)
    require(len(change["fields"]) == len(passport["values"]) == len(SLOTS), "FIELD_COUNT")
    history = []
    for slot in SLOTS:
        field = one(change["fields"], slot=slot)
        current = new[2][cid, symbol][slot]
        value = one(passport["values"], slot=slot)
        require(field == dict(slot=slot, propertyId=current["propertyId"], unit=current["unit"])
                and all(value[k] == v for k, v in field.items()), "FIELD_MISMATCH")
        require(all(value[k] for k in ("value", "document", "edition", "decisionId", "reason"))
                and type(value["page"]) is int and value["page"] > 0
                and re.fullmatch("[0-9a-f]{64}", value["sha256"])
                and datetime.fromisoformat(value["at"]).tzinfo
                and [value[k] for k in ("author", "reviewer", "approver")]
                == [code + suffix for suffix in ("-R03", "-R02", "-R05")], "FIELD_HISTORY")
        history.append(dict(value, revision=value["edition"], oldRuleUnit=old[1][cid, slot]["unit"],
                            currentRuleUnit=new[1][cid, slot]["unit"]))
    correction = one(history, correctionId=code + "-TD01")
    require(correction["edition"] == "01" and correction["correctionId"]
            in passport["history"][1]["reason"], "CORRECTION")
    return dict(schema="edwall.standard.e24-review/1", training=True, request=ref,
                parent=delta["old"], current=delta["new"], nativeSha256=native,
                projectId=project, projectCode=code, objectId=oid, objectRevision=asset["revision"],
                tag=scope["tag"], classId=cid, sourceCode=symbol, ds=scope["ds"], dsRevision="02",
                edition=scope["edition"], passportSha256=scope["passportSha256"],
                tagsSha256=scope["tagsSha256"], oldFieldsSha256=delta["oldFields"],
                fieldsSha256=delta["newFields"], requested=request["reason"], checks=checks,
                correctionId=correction["correctionId"], history=history, pins=pins)


def grounds(proof, actor, at):
    """Compose only the Standard route. Other owners retain their own decisions."""
    require(actor == proof["projectCode"] + "-R07" and datetime.fromisoformat(at).tzinfo, "REVIEWER")
    scope = {k: proof[k] for k in ("projectCode", "objectId", "ds", "edition",
                                   "passportSha256", "tagsSha256")}
    checks = proof["checks"]
    reason = (f"{proof['request']['packageId']}: {proof['tag']} {proof['sourceCode']}/"
              f"{proof['classId']}, object rev. {proof['objectRevision']}. A2 matches A1-A8, "
              f"units and document history including {proof['correctionId']}. "
              f"Excluded {', '.join(checks['removed'])}. DS 02 retained.")
    route = dict(proof["pins"], purpose="E24", result="resolved", actor=actor, reason=reason, at=at)
    return dict(scope, schema="edwall.handover.grounds/1", training=True, routes=[route],
                relations=dict(complete=False, items=[]), criticalIssues=dict(complete=False, items=[]))
