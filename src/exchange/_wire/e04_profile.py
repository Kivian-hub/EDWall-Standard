# EDWall contributors, Apache-2.0. Adapted for in-package exchange.
"""Validate the approved project profile carried in E04 0.3.0."""
import json
from pathlib import Path

from .validation import digest, limit, parse, require

from .projection import ID, SHA, _match, _shape, _text

CONTRACT = json.loads(Path(__file__).with_name("e04-0.3.0.json").read_bytes())
PROFILE_PATH = CONTRACT["profilePath"]
EXPECTED_DIRECTORY = CONTRACT["expectedSetDirectory"]
CATEGORIES = {"data", "documents", "relations", "geometry", "critical-findings"}
ASSESSMENT = {"unknownMandatory": "requires-clarification", "zeroApplicable": "not-applicable",
              "pinProfileInBaseline": True}


def _pin(files, path, reference, at):
    _shape(reference, {"id", "version", "sha256"}, at)
    require(_match(reference["id"], ID) and _match(reference["version"], ID) and
            _match(reference["sha256"], SHA), at, "ID, version and SHA-256")
    require(path in files, at, "pinned attachment", "REVISION_UNAVAILABLE")
    raw = files[path]
    limit(len(raw), 16 * 1024 * 1024, at)
    require(digest(raw) == reference["sha256"], at, "pinned bytes", "DIGEST_MISMATCH")
    return parse(raw)


def _expected_set(files, reference, rule, profile, at):
    require(isinstance(reference, dict) and _match(reference.get("id"), ID), at, "expected-set ID")
    path = EXPECTED_DIRECTORY + reference["id"] + ".json"
    data = _pin(files, path, reference, at)
    _shape(data, {"id", "version", "projectId", "scopeId", "ruleId", "pairs"}, at)
    require(all(data[key] == reference[key] for key in ("id", "version")) and
            all(data[key] == profile[key] for key in ("projectId", "scopeId")) and data["ruleId"] == rule["id"],
            at, "set identity, scope and rule")
    require(type(data["pairs"]) is list, at + ".pairs", "array")
    seen = set()
    for row in data["pairs"]:
        _shape(row, {"sourceId", "sourceRevision", "targetId", "targetRevision"}, at + ".pairs")
        require(all(_match(value, ID) for value in row.values()), at + ".pairs", "exact endpoint IDs and revisions")
        key = row["sourceId"], row["sourceRevision"], row["targetId"], row["targetRevision"]
        require(key not in seen, at + ".pairs", "unique directed pairs")
        seen.add(key)
    return path


def _rule(rule, at):
    base = {"id", "typeId", "direction", "mandatory", "counting", "applicability", "requirementRef"}
    require(type(rule) is dict and rule.keys() >= base, at, "relation rule fields")
    source = rule.keys() & {"sourceRole", "sourceClassId"}
    target = rule.keys() & {"targetRole", "targetClassId"}
    require(len(source) == len(target) == 1 and rule.keys() == base | source | target,
            at, "one class or role per endpoint")
    require(all(_match(rule[field], ID) for field in {"id", "typeId"} | source | target) and
            rule["direction"] == "source-to-target" and rule["mandatory"] in (None, True, False) and
            (rule["mandatory"] is None or type(rule["mandatory"]) is bool), at, "direction, identity and obligation")
    applicable = rule["applicability"]
    _shape(applicable, {"state", "basisRef"}, at + ".applicability")
    require(applicable["state"] in ("applicable", "not-applicable", "undetermined") and
            (_text(applicable["basisRef"]) or applicable["state"] == "undetermined" and applicable["basisRef"] is None)
            and (_text(rule["requirementRef"]) or rule["requirementRef"] is None), at, "applicability and requirement evidence")
    counting = rule["counting"]
    require(type(counting) is dict, at + ".counting", "counting rule")
    mode = counting.get("mode")
    require(mode in CONTRACT["modes"], at + ".counting.mode", "registered counting mode")
    if mode == "per-source-object":
        _shape(counting, {"mode", "minimumConfirmed"}, at + ".counting")
        require(type(counting["minimumConfirmed"]) is int and 0 < counting["minimumConfirmed"] <= 2**53 - 1,
                at + ".counting.minimumConfirmed", "positive safe integer")
    else:
        _shape(counting, {"mode", "expectedSetRef"}, at + ".counting")


def check_project_profile(manifest, data, files):
    at = "payload.projectProfile"
    reference = data["projectProfile"]
    body = _pin(files, PROFILE_PATH, reference, at)
    _shape(body, {"templateVersion", "profile", "relationRules", "criteria", "assessment"}, at)
    require(body["templateVersion"] == CONTRACT["projectProfileFormat"], at + ".templateVersion", "profile format")
    profile = body["profile"]
    fields = {"id", "version", "state", "projectId", "stage", "recipientId", "scopeId",
              "standardPublicationRef", "approvedBy", "decisionRef"}
    _shape(profile, fields, at)
    require(profile["state"] == "approved" and _text(profile["approvedBy"]) and _text(profile["decisionRef"]),
            at, "approved profile and decision reference", "ACCESS_DENIED")
    require(all(profile[key] == reference[key] for key in ("id", "version")), at, "profile identity")
    require((profile["projectId"], profile["stage"], profile["recipientId"], profile["scopeId"]) ==
            (manifest["projectId"], data["stageId"], data["recipient"], manifest["scope"]),
            at, "profile project, stage, recipient and scope", "SCOPE_MISMATCH")
    require(profile["standardPublicationRef"] == dict(packageId=data["sourcePackageId"],
            revision=manifest["revision"], sha256=data["publicationSha256"]),
            at + ".standardPublicationRef", "native publication reference", "DIGEST_MISMATCH")
    require(body["assessment"] == ASSESSMENT and body["assessment"]["pinProfileInBaseline"] is True,
            at + ".assessment", "required assessment policy")
    require(type(body["criteria"]) is list, at + ".criteria", "array")
    categories = set()
    for row in body["criteria"]:
        _shape(row, {"category", "mandatory", "criterionRef", "evidenceRef"}, at + ".criteria")
        category = row["category"]
        require(isinstance(category, str) and category in CATEGORIES - categories and
                (row["mandatory"] is None or type(row["mandatory"]) is bool) and
                all(row[key] is None or _text(row[key]) for key in ("criterionRef", "evidenceRef")),
                at + ".criteria", "five distinct assessment categories")
        categories.add(category)
    require(categories == CATEGORIES, at + ".criteria", "all five assessment categories")
    require(type(body["relationRules"]) is list, at + ".relationRules", "array")
    paths, rules = {PROFILE_PATH}, set()
    for i, rule in enumerate(body["relationRules"]):
        rule_at = f"{at}.relationRules[{i}]"
        _rule(rule, rule_at)
        require(rule["id"] not in rules, rule_at, "unique rule ID")
        rules.add(rule["id"])
        if rule["counting"]["mode"] == "per-expected-link":
            paths.add(_expected_set(files, rule["counting"]["expectedSetRef"], rule, profile, rule_at + ".expectedSetRef"))
    return paths
