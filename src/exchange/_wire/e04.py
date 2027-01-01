# EDWall contributors, Apache-2.0. Adapted for in-package exchange.
"""Strict payload for the addressable E04 draft."""
import json
from pathlib import Path

from .validation import digest, limit, parse, require

from .e04_profile import CONTRACT as PROJECT_CONTRACT, check_project_profile
from .projection import ID, SHA, _match, _shape, _text
from .standard import inspect_standard

CONTRACT = json.loads(Path(__file__).with_name("e04-0.2.0.json").read_bytes())
VERSION = CONTRACT["profileVersion"]
PROJECT_VERSION = PROJECT_CONTRACT["profileVersion"]
CATEGORIES = {"data", "documents", "relations", "geometry", "criticalFindings"}


def _record(row, fields, at):
    _shape(row, fields.keys(), at)
    for key, kind in fields.items():
        value = row[key]
        if isinstance(kind, list):
            valid = value in kind
        elif kind == "text":
            valid = _text(value)
        else:
            valid = _match(value, ID if kind == "id" else SHA)
        require(valid, at + "." + key, "registered E04 field")


def check_e04(manifest, files, raw_manifest, *, expected_scope, expected_manifest_sha256):
    require(_text(expected_scope), "manifest.scope", "trusted expected scope", "ACCESS_DENIED")
    require(manifest["scope"] == expected_scope, "manifest.scope", "recipient scope", "SCOPE_MISMATCH")
    require(_match(expected_manifest_sha256, SHA), "manifest", "trusted manifest digest", "ACCESS_DENIED")
    require(digest(raw_manifest) == expected_manifest_sha256, "manifest", "trusted manifest digest", "DIGEST_MISMATCH")
    require(manifest["completeness"] == "complete", "manifest.completeness", "complete E04 payload")
    raw = files["data/payload.json"]
    limit(len(raw), 16 * 1024 * 1024, "payload")
    data = parse(raw)
    fields, sections = CONTRACT["fields"], CONTRACT["sections"]
    profiled = manifest["profileVersion"] == PROJECT_VERSION
    extra = {"projectProfile"} if profiled else set()
    _shape(data, fields.keys() | sections.keys() | extra, "payload")
    _record({key: data[key] for key in fields}, fields, "payload")
    indexes = {}
    keys = dict(classes="classId", documents="ruleId", relations="ruleId",
                completeness="category", geometry="classId")
    for section, shape in sections.items():
        at = "payload." + section
        require(type(data[section]) is list, at, "array")
        index = {}
        for i, row in enumerate(data[section]):
            _record(row, shape, f"{at}[{i}]")
            identity = row[keys[section]]
            require(identity not in index, at, "unique keys")
            index[identity] = row
        indexes[section] = index

    native_path = "data/native.zip" if data["format"] == "csv" else "data/native.xlsx"
    profile_paths = check_project_profile(manifest, data, files) if profiled else set()
    require(files.keys() == {"data/payload.json", native_path} | profile_paths, "manifest.files", "exact E04 payload and native attachment")
    native = inspect_standard(files[native_path], data["format"], expected_version=data["nativeVersion"],
                              expected_project=manifest["projectId"])
    require(native.revision == manifest["revision"], "payload.revision", "same native revision", "STALE_REVISION")
    require(native.package_id == data["sourcePackageId"], "payload.sourcePackageId", "native publication ID", "DIGEST_MISMATCH")
    require(native.publication_sha256 == data["publicationSha256"],
            "payload.publicationSha256", "pinned native publication", "DIGEST_MISMATCH")

    classes = indexes["classes"]
    source_roles = {row["id"]: row["role"] for row in native.tables["Classes"]}
    require(classes and all(source_roles.get(key) == row["role"] for key, row in classes.items()),
            "payload.classes", "classes and roles in the native publication")
    require(any(row["id"] == data["stageId"] for row in native.tables["Stages"]),
            "payload.stageId", "stage in the native publication")
    model_classes = {key for key, row in classes.items() if row["role"] != "document"}
    require(model_classes and indexes["geometry"].keys() == model_classes,
            "payload.geometry", "one policy per tag or equipment class")
    require(indexes["completeness"].keys() == CATEGORIES, "payload.completeness", "all five assessment categories")

    source_documents = {row["id"]: row for row in native.tables["DocumentRequirements"]}
    for row in data["documents"]:
        source = source_documents.get(row["ruleId"])
        require(source and row["classId"] in model_classes and source_roles.get(row["documentId"]) == "document"
                and (row["classId"], row["documentId"], row["stageId"], row["state"])
                == (source["class_id"], source["document_id"], source["stage_id"], source["state"])
                and row["stageId"] == data["stageId"],
                "payload.documents", "document and requirement from the selected stage")
    relevant_documents = {key for key, row in source_documents.items()
                          if row["class_id"] in model_classes and row["stage_id"] == data["stageId"]}
    require(indexes["documents"].keys() == relevant_documents, "payload.documents", "all requirements in scope")
    source_relations = {row["id"]: row for row in native.tables["Relations"]}
    for row in data["relations"]:
        source = source_relations.get(row["ruleId"])
        require(source and {row["fromClassId"], row["toClassId"]} <= model_classes and
                (row["fromClassId"], row["fromRole"], row["toClassId"], row["toRole"], row["relation"])
                == (source["from_id"], source["from_role"], source["to_id"], source["to_role"], source["relation"]),
                "payload.relations", "native relation with its original direction and roles")
    relevant_relations = {key for key, row in source_relations.items()
                          if {row["from_id"], row["to_id"]} <= model_classes}
    require(indexes["relations"].keys() == relevant_relations, "payload.relations", "all directed relations in scope")
