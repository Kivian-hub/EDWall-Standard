# EDWall contributors, Apache-2.0. Adapted for in-package exchange.

"""Inspect EDWall's draft exchange envelope without changing the recipient catalog."""
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .transport import MAX_FILE, MAX_FILES, MAX_MANIFEST, MAX_TOTAL, safe_path
from .validation import digest, dump, limit, parse, require, utc

from .e04 import VERSION as E04_VERSION, PROJECT_VERSION, check_e04
from .profiles import resolve_profile
from .standard import EDWALL_3D, inspect_standard
from .projection import ID, SHA, _match, _reference, _shape, _text, check_projection

CATALOG = json.loads(Path(__file__).with_name("payloads-0.1.3.json").read_bytes())
ENVELOPE_VERSION = CATALOG["envelopeVersion"]
PAYLOAD_TYPES = CATALOG["types"]
MANIFEST_FIELDS = {"schemaVersion", "payloadVersion", "kind", "producer", "profileVersion", "purpose",
                   "projectId", "packageId", "revision", "createdAt", "scope", "inputs", "files",
                   "completeness", "limitations", "synthetic"}
FILE_FIELDS = {"path", "bytes", "sha256"}
PAYLOAD_PATH = "data/payload.json"


@dataclass(frozen=True)
class PackageReference:
    project_id: str
    package_id: str
    revision: str
    kind: str
    manifest_sha256: str

    @property
    def identity(self):
        return self.project_id, self.package_id, self.revision


@dataclass(frozen=True)
class InspectedPackage:
    project_id: str
    package_id: str
    revision: str
    kind: str
    purpose: str
    manifest_sha256: str
    partial: bool
    synthetic: bool
    inputs: tuple[PackageReference, ...]
    inventory: tuple[tuple[str, str], ...] = field(default=(), compare=False, repr=False)

    def verify_files(self, files):
        """Check that a later read still supplies exactly the inspected byte inventory."""
        require(self.inventory and isinstance(files, Mapping)
                and set(files) == {path for path, _ in self.inventory}
                and all(type(files[path]) is bytes and digest(files[path]) == pin for path, pin in self.inventory),
                "manifest.files", "inspected file digests", "DIGEST_MISMATCH")

    @property
    def identity(self):
        return self.project_id, self.package_id, self.revision

    @property
    def reference(self):
        return PackageReference(*self.identity, self.kind, self.manifest_sha256)


def _files(entries, files):
    require(isinstance(files, Mapping), "manifest.files", "named byte inventory")
    require(type(entries) is list and entries, "manifest.files", "listed files")
    limit(len(entries), MAX_FILES, "manifest.files")
    paths, directories, exact = set(), {}, set()
    total = 0
    for entry in entries:
        _shape(entry, FILE_FIELDS, "manifest.files")
        safe_path(entry["path"])
        folded = entry["path"].lower()
        require(folded not in paths, "manifest.files", "unique paths")
        paths.add(folded)
        exact.add(entry["path"])
        for parent in Path(entry["path"]).parents:
            name = parent.as_posix()
            require(directories.setdefault(name.lower(), name) == name, "manifest.files", "consistent case")
        size = entry["bytes"]
        require(type(size) is int and size >= 0, "manifest.files.bytes")
        require(_match(entry["sha256"], SHA), "manifest.files.sha256")
        limit(size, MAX_FILE, "manifest.files.bytes")
        total += size
        limit(total, MAX_TOTAL, "manifest.files")
    require(not paths.intersection(directories), "manifest.files", "no directory aliases")
    require(exact == files.keys() and PAYLOAD_PATH in exact, "manifest.files", "exact inventory and payload")
    for entry in entries:
        content = files[entry["path"]]
        require(type(content) is bytes and len(content) == entry["bytes"] and digest(content) == entry["sha256"],
                "manifest.files", "matching byte count and SHA-256", "DIGEST_MISMATCH")


def _value(value, kind):
    if kind == "id":
        return _match(value, ID)
    if kind == "sha256":
        return _match(value, SHA)
    if kind == "text":
        return _text(value)
    if kind == "object":
        return type(value) is dict
    if kind == "array":
        return type(value) is list
    return type(value) is list and bool(value)


def _payload(manifest, files, definition):
    raw = files[PAYLOAD_PATH]
    limit(len(raw), 16 * 1024 * 1024, "payload")
    data = parse(raw)
    fields = definition["required"]
    require(type(data) is dict and data.keys() <= fields.keys(), "payload", "registered fields")
    missing = fields.keys() - data.keys()
    partial = manifest["completeness"] == "partial"
    reasons = {value.removeprefix("missing.") for value in manifest["limitations"] if value.startswith("missing.")}
    require((partial or not missing) and missing == reasons, "payload", "complete fields or exact missing reasons")
    for field, value in data.items():
        require(_value(value, fields[field]), "payload." + field, fields[field])
    if manifest["kind"] == "standard" and not missing:
        require(data["nativeVersion"] == EDWALL_3D, "payload.nativeVersion",
                "pinned Standard publication profile", "UNSUPPORTED_SCHEMA")
        require(data["format"] in ("csv", "xlsx"), "payload.format", "CSV ZIP or XLSX", "UNSUPPORTED_SCHEMA")
        path = "data/native.zip" if data["format"] == "csv" else "data/native.xlsx"
        require(path in files, "payload.format", "listed native attachment")
        native = inspect_standard(files[path], data["format"], expected_version=data["nativeVersion"],
                                  expected_project=manifest["projectId"])
        require(native.revision == manifest["revision"], "payload.revision", "same native revision", "STALE_REVISION")
        require(native.publication_sha256 == data["publicationSha256"], "payload.publicationSha256",
                "pinned native publication", "DIGEST_MISMATCH")
    if manifest["kind"] == "validated" and not missing:
        inherited = ("projectId", "packageId", "revision", "kind", "producer", "profileVersion", "purpose",
                     "createdAt", "scope", "inputs", "limitations")
        check_projection(dump({key: manifest[key] for key in inherited} | data),
                         purpose=manifest["purpose"], project_id=manifest["projectId"])
    if manifest["kind"] == "handover-set" and "entrypoint" in data:
        require(data["entrypoint"] in files and data["entrypoint"].endswith(".html"),
                "payload.entrypoint", "listed HTML attachment")
    if manifest["kind"] in ("return-data", "return-model"):
        inputs = manifest["inputs"]
        if "releaseId" in data and "releaseRevision" in data:
            require(any(row["kind"] == "handover-set" and row["packageId"] == data["releaseId"]
                        and row["revision"] == data["releaseRevision"] for row in inputs),
                    "payload.releaseId", "pinned handover-set input")
        if "baselineId" in data and "baselineRevision" in data:
            require(any(row["kind"] == "baseline" and row["packageId"] == data["baselineId"]
                        and row["revision"] == data["baselineRevision"] for row in inputs),
                    "payload.baselineId", "pinned baseline input")
        if manifest["kind"] == "return-data" and "subject" in data:
            subject = data["subject"]
            require(type(subject) is dict and subject.get("kind") in ("attribute", "relation"),
                    "payload.subject", "attribute or relation subject")
            subject_fields = ({"kind", "objectId", "propertyId"}
                              if subject.get("kind") == "attribute" else
                              {"kind", "objectId", "relationId", "targetId"})
            require(subject.keys() == subject_fields and all(_match(subject[key], ID)
                        for key in subject_fields if key != "kind"),
                    "payload.subject", "exact subject fields and identifiers")
        if manifest["kind"] == "return-model" and "snapshotId" in data:
            require(any(row["kind"] == "model-release" for row in inputs),
                    "payload.snapshotId", "pinned model-release input")
        if "dueAt" in data:
            utc(data["dueAt"], "payload.dueAt")
        if "status" in data:
            require(data["status"] in ("open", "reopened", "resolved", "withdrawn"),
                    "payload.status", "known return state")
        if "evidence" in data:
            require(all(_text(value) for value in data["evidence"]),
                    "payload.evidence", "non-empty evidence locators")

    if manifest["kind"] == "conflict-review":
        for observation in data.get("returnedObservations", []):
            require(type(observation) is dict and isinstance(observation.get("originRoot"), str)
                    and bool(observation["originRoot"].strip())
                    and observation.get("derivedFromAudit") is True
                    and observation.get("countedIndependent") is False,
                    "payload.returnedObservations", "derived observation provenance")
        for check in data.get("conflictChecks", []):
            require(type(check) is dict and check.get("state") == "unresolved"
                    and check.get("adjudicated") is False,
                    "payload.conflictChecks", "unresolved 3D checks; adjudication stays with Audit")
        if manifest["purpose"] == "E31" and "reviewedInputs" in data:
            require(data["reviewedInputs"] == manifest["inputs"], "payload.reviewedInputs",
                    "same pinned reviewed inputs")


def inspect_package(raw_manifest, files, *, project_id, purpose, training=False,
                    expected_scope=None, expected_manifest_sha256=None, expected_profile_version=None):
    """Validate envelope, exact route and bytes. Return an immutable reference.

    The catalog applies its own permissions, dependency resolution and domain
    acceptance. This draft does not issue an activation decision.
    """
    require(type(raw_manifest) is bytes, "manifest", "raw bytes")
    limit(len(raw_manifest), MAX_MANIFEST, "manifest")
    manifest = parse(raw_manifest)
    _shape(manifest, MANIFEST_FIELDS, "manifest")
    require(manifest["schemaVersion"] == ENVELOPE_VERSION, "manifest.schemaVersion",
            "supported EDWall envelope", "UNSUPPORTED_SCHEMA")
    ids = ("kind", "producer", "profileVersion", "purpose", "projectId", "packageId", "revision")
    require(all(_match(manifest[key], ID) for key in ids), "manifest", "exact identifiers")
    profile = resolve_profile(manifest["kind"], manifest["producer"], manifest["profileVersion"], manifest["purpose"])
    require(profile is not None, "manifest.profile", "registered profile", "UNSUPPORTED_SCHEMA")
    require(profile.purpose == purpose, "manifest.purpose", "recipient's selected purpose", "PROFILE_MISMATCH")
    if expected_profile_version is not None:
        require(profile.profile_version == expected_profile_version, "manifest.profileVersion",
                "recipient's selected profile version", "PROFILE_MISMATCH")
    definition = PAYLOAD_TYPES[profile.kind]
    addressed_e04 = profile.purpose == "E04" and profile.profile_version in (E04_VERSION, PROJECT_VERSION)
    payload_version = profile.profile_version if addressed_e04 else definition["payloadVersion"]
    require(manifest["payloadVersion"] == payload_version, "manifest.payloadVersion",
            "supported payload", "UNSUPPORTED_SCHEMA")
    require(manifest["projectId"] == project_id, "manifest.projectId", "same project", "PROJECT_MISMATCH")
    require(type(manifest["synthetic"]) is bool, "manifest.synthetic")
    require(not manifest["synthetic"] or training, "manifest.synthetic", "explicit test mode", "ACCESS_DENIED")
    if profile.purpose == "E31":
        require(manifest["synthetic"] is True and training is True, "manifest.purpose",
                "simulated training-only E31 route; not production", "ACCESS_DENIED")
    if profile.purpose in ("training-return-data", "training-return-model"):
        require(manifest["synthetic"] is True and training is True, "manifest.purpose",
                "training-only return profile; not production", "ACCESS_DENIED")
    require(_text(manifest["scope"]), "manifest.scope")
    utc(manifest["createdAt"], "manifest.createdAt")
    require(manifest["completeness"] in ("complete", "partial"), "manifest.completeness")
    partial = manifest["completeness"] == "partial"
    limitations = manifest["limitations"]
    require(type(limitations) is list and all(_text(value) for value in limitations) and
            len(set(limitations)) == len(limitations) and (bool(limitations) or not partial), "manifest.limitations")
    require(type(manifest["inputs"]) is list, "manifest.inputs")
    pins = {}
    for reference in manifest["inputs"]:
        _reference(reference, "manifest.inputs")
        require(reference["projectId"] == project_id, "manifest.inputs", "same project", "PROJECT_MISMATCH")
        identity = reference["packageId"], reference["revision"]
        require(identity not in pins, "manifest.inputs", "unique parent identity")
        pins[identity] = reference
    _files(manifest["files"], files)
    if addressed_e04:
        check_e04(manifest, files, raw_manifest, expected_scope=expected_scope,
                  expected_manifest_sha256=expected_manifest_sha256)
    else:
        if expected_scope is not None:
            require(manifest["scope"] == expected_scope, "manifest.scope", "recipient scope", "SCOPE_MISMATCH")
        if expected_manifest_sha256 is not None:
            require(digest(raw_manifest) == expected_manifest_sha256, "manifest",
                    "trusted manifest digest", "DIGEST_MISMATCH")
        _payload(manifest, files, definition)
    return InspectedPackage(project_id, manifest["packageId"], manifest["revision"], profile.kind,
                            profile.purpose, digest(raw_manifest), partial, manifest["synthetic"],
                            tuple(PackageReference(*(reference[key] for key in ("projectId", "packageId", "revision",
                                                                  "kind", "manifestSha256")))
                                  for reference in pins.values()),
                            tuple((e["path"], e["sha256"]) for e in manifest["files"]))


def verify_closure(root, lookup, *, training=False):
    """Resolve exact immutable parents before applying a complete package.

    lookup(reference) returns a freshly inspected package from the authorized
    repository or None. The returned sequence lists dependencies first.
    """
    known = {}
    active = set()
    sorted_packages = []
    stack = [(root.reference, root, False)]
    while stack:
        pin, packet, done = stack.pop()
        if done:
            active.remove(pin.identity)
            known[pin.identity] = pin
            sorted_packages.append(packet)
            continue
        require(pin.project_id == root.project_id, "package.inputs", "same project", "PROJECT_MISMATCH")
        require(pin.identity not in active, "package.inputs", "acyclic dependencies")
        previous = known.get(pin.identity)
        if previous is not None:
            require(previous == pin, "package.inputs", "consistent pins", "DIGEST_MISMATCH")
            continue
        if packet is None:
            packet = lookup(pin)
        require(packet is not None, "package.inputs", "available pinned parent", "REVISION_UNAVAILABLE")
        require(packet.reference == pin, "package.inputs", "exact parent", "DIGEST_MISMATCH")
        require(not packet.partial, "package.inputs", "complete publication", "INCOMPLETE_PACKAGE")
        require(not packet.synthetic or training and root.synthetic, "package.inputs",
                "explicit synthetic graph", "ACCESS_DENIED")
        active.add(pin.identity)
        stack.append((pin, packet, True))
        stack.extend((ref, None, False) for ref in reversed(packet.inputs))
    return tuple(sorted_packages)
