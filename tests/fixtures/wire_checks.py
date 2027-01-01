"""Independent assertions for this small set of training fixtures only.

The integration lane imports the actual receivers. No test substitute is
installed, imported by Standard or used when integration is requested.
"""
from dataclasses import dataclass
import json
import os
from types import SimpleNamespace
from unittest.mock import patch

from tests.fixtures.training_wire import digest, PAYLOAD

INTEGRATION = os.environ.get("STANDARD_TEST_RECEIVERS") == "1"
PROFILES = {
    "E02": ("standard", "edwall-standard", "Audit", "draft"),
    "E03": ("standard", "edwall-standard", "3D", "draft"),
    "E04": ("standard", "edwall-standard", "Handover", "draft"),
    "E11": ("observations", "edwall-audit", "3D", "accepted"),
    "E12": ("validated", "edwall-audit", "3D", "accepted"),
    "E16": ("validated", "edwall-audit", "Handover", "accepted"),
    "E22": ("proposal", "edwall-audit", "Standard", "accepted"),
    "E23": ("proposal", "edwall-3d", "Standard", "draft"),
    "E24": ("proposal", "edwall-handover", "Standard", "draft"),
}


class Rejected(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Pin:
    project_id: str
    package_id: str
    revision: str
    kind: str
    manifest_sha256: str

    @property
    def identity(self):
        return self.project_id, self.package_id, self.revision


def resolve(kind, producer, version, purpose):
    profile = PROFILES.get(purpose)
    if profile and profile[:2] == (kind, producer) and (
            version == "0.1.0" or (version, purpose) == ("0.2.0", "E04")):
        return SimpleNamespace(recipient=profile[2], state=profile[3])


def fixture_inspection(raw, files, *, project_id, purpose, training, expected_scope=None,
                       expected_manifest_sha256=None, expected_profile_version=None):
    m = json.loads(raw)
    if not training or m["synthetic"] is not True:
        raise Rejected("ACCESS_DENIED")
    if m["projectId"] != project_id:
        raise Rejected("PROJECT_MISMATCH")
    if (m["purpose"] != purpose or m["profileVersion"] != m["payloadVersion"]
            or not resolve(m["kind"], m["producer"], m["profileVersion"], purpose)):
        raise Rejected("UNSUPPORTED_SCHEMA")
    if expected_profile_version and m["profileVersion"] != expected_profile_version:
        raise Rejected("PROFILE_MISMATCH")
    if expected_scope and m["scope"] != expected_scope:
        raise Rejected("SCOPE_MISMATCH")
    if expected_manifest_sha256 and digest(raw) != expected_manifest_sha256:
        raise Rejected("DIGEST_MISMATCH")
    if (PAYLOAD not in files or len(files) != len(m["files"])
            or {row["path"] for row in m["files"]} != files.keys()):
        raise Rejected("INVENTORY_MISMATCH")
    for row in m["files"]:
        body = files[row["path"]]
        if (row["bytes"], row["sha256"]) != (len(body), digest(body)):
            raise Rejected("DIGEST_MISMATCH")
    pin = Pin(project_id, m["packageId"], m["revision"], m["kind"], digest(raw))
    parents = tuple(Pin(p["projectId"], p["packageId"], p["revision"], p["kind"], p["manifestSha256"])
                    for p in m["inputs"])
    return SimpleNamespace(**vars(pin), reference=pin, identity=pin.identity, purpose=purpose,
                           inputs=parents, synthetic=True, partial=m["completeness"] != "complete")


def fixture_closure(root, lookup, *, training):
    result, visiting = {}, set()

    def visit(item):
        if not training or item.partial or item.identity in visiting:
            raise Rejected("INCOMPLETE_PACKAGE")
        visiting.add(item.identity)
        for pin in item.inputs:
            parent = lookup(pin)
            if parent is None or parent.reference != pin or pin.project_id != root.project_id:
                raise Rejected("DIGEST_MISMATCH")
            visit(parent)
        visiting.remove(item.identity)
        result[item.identity] = item

    visit(root)
    return tuple(result.values())


if INTEGRATION:
    from src.exchange._wire.package import inspect_package, verify_closure
    from src.exchange._wire.profiles import resolve_profile
else:
    inspect_package, verify_closure, resolve_profile = fixture_inspection, fixture_closure, resolve


def configure_inbox(cls):
    if not INTEGRATION:
        for module in ("e22", "proposals"):
            cls.enterClassContext(patch(f"src.exchange.{module}._contracts",
                                        return_value=(inspect_package, resolve_profile)))
