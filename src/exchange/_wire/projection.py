# EDWall contributors, Apache-2.0. Adapted for in-package exchange.

"""Check the draft Audit projection at the recipient boundary."""
import re

from .validation import parse, require, utc

from .profiles import resolve_profile

ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}"
SHA = r"[0-9a-f]{64}"
FIELDS = {"projectId", "packageId", "revision", "kind", "producer", "profileVersion",
          "purpose", "createdAt", "scope", "inputs", "values", "links", "limitations"}
REFERENCE = {"projectId", "packageId", "revision", "kind", "manifestSha256"}
EVIDENCE = {"inputId", "inputRevision", "fileSha256", "locator"}


def _match(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _shape(row, required, at):
    require(type(row) is dict and row.keys() == required, at, "required fields")


def _reference(row, at):
    _shape(row, REFERENCE, at)
    require(all(_match(row[key], ID) for key in ("projectId", "packageId", "revision", "kind")), at, "exact identifiers")
    require(_match(row["manifestSha256"], SHA), at + ".manifestSha256")


def check_projection(raw, *, purpose, project_id):
    """Check a draft E12 or E16 projection before binding its parents or activating it."""
    require(purpose in ("E12", "E16"), "projection.purpose", "E12 or E16", "UNSUPPORTED_SCHEMA")
    data = parse(raw)
    _shape(data, FIELDS, "projection")
    require(all(_match(data[key], ID) for key in ("kind", "producer", "profileVersion", "purpose")),
            "projection.profile", "profile identifiers")
    profile = resolve_profile(data["kind"], data["producer"], data["profileVersion"], data["purpose"])
    require(profile is not None and profile.kind == "validated", "projection.profile", "registered profile",
            "UNSUPPORTED_SCHEMA")
    require(profile.purpose == purpose, "projection.purpose", "recipient's selected purpose", "PROFILE_MISMATCH")
    require(_match(data["projectId"], ID) and data["projectId"] == project_id,
            "projection.projectId", "same project", "PROJECT_MISMATCH")
    require(all(_match(data[key], ID) for key in ("packageId", "revision")), "projection", "exact identifiers")
    utc(data["createdAt"], "projection.createdAt")
    require(_text(data["scope"]), "projection.scope")
    require(type(data["limitations"]) is list and all(_text(item) for item in data["limitations"]),
            "projection.limitations")
    require(type(data["inputs"]) is list and data["inputs"], "projection.inputs", "pinned parents")
    parents = {}
    for index, entry in enumerate(data["inputs"]):
        at = f"projection.inputs[{index}]"
        _reference(entry, at)
        require(entry["projectId"] == project_id, at, "same project", "PROJECT_MISMATCH")
        key = entry["packageId"], entry["revision"]
        require(key not in parents, at, "unique references")
        parents[key] = entry
    require({"standard", "observations"} <= {entry["kind"] for entry in parents.values()},
            "projection.inputs", "standard and observations")
    for collection in ("values", "links"):
        rows = data[collection]
        require(type(rows) is list, "projection." + collection)
        seen = set()
        for i, row in enumerate(rows):
            at = f"projection.{collection}[{i}]"
            common = {"objectId", "classId", "status", "evidence", "decisionId"}
            fields = {"propertyId", "raw", "value", "unit"} if collection == "values" else {"relationId", "targetId"}
            _shape(row, common | fields, at)
            require(_match(row["objectId"], ID) and _match(row["classId"], ID), at, "object and class")
            require(isinstance(row["status"], str) and row["status"] in ("checked", "agreed"), at + ".status")
            if row["status"] == "agreed":
                require(_match(row["decisionId"], ID), at + ".decisionId", "agreement decision")
            else:
                require(purpose == "E12", at + ".status", "agreed for E16", "PROFILE_MISMATCH")
                require(row["decisionId"] is None, at + ".decisionId")
            _shape(row["evidence"], EVIDENCE, at + ".evidence")
            evidence = row["evidence"]
            require(all(_match(evidence[key], ID) for key in ("inputId", "inputRevision")) and
                    (evidence["inputId"], evidence["inputRevision"]) in parents,
                    at + ".evidence", "pinned input")
            require(_match(evidence["fileSha256"], SHA) and _text(evidence["locator"]), at + ".evidence", "source locator")
            if collection == "values":
                require(_match(row["propertyId"], ID) and type(row["raw"]) is str and type(row["value"]) is str and
                        (row["unit"] is None or _text(row["unit"])), at, "source text and typed projection")
                key = row["objectId"], row["propertyId"]
            else:
                require(_match(row["relationId"], ID) and _match(row["targetId"], ID), at, "link identifiers")
                key = row["objectId"], row["relationId"], row["targetId"]
            require(key not in seen, at, "unique projection key")
            seen.add(key)
    return data
