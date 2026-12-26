"""Minimal Standard recipient slice for an E22 rule proposal in envelope 0.1.0.

The shared Contracts package remains the authority for the envelope and the
registered E22 profile.  This module only turns a successful inspection into a
deterministic receipt and protects that receipt from a conflicting repeat.
It does not approve or apply a rule change: that is the methodologist's
separate decision.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
from pathlib import Path

RECEIPT_VERSION = "0.1.0"
RECEIVER = "Standard"
MAX_WIRE_MANIFEST_BYTES = 1024 * 1024
MAX_WIRE_FILE_BYTES = 16 * 1024 * 1024
MAX_WIRE_TOTAL_BYTES = 64 * 1024 * 1024


class IntakeRejected(ValueError):
    """The registered profile does not address the Standard recipient."""


class IntakeConflict(ValueError):
    """A different manifest already exists for this project/package/revision."""


def _contracts():
    try:
        from edwall_contracts.package import inspect_package
        from edwall_contracts.profiles import resolve_profile
    except ModuleNotFoundError:
        candidate = Path(os.environ.get(
            "EDWALL_CONTRACTS_SRC",
            Path(__file__).resolve().parents[4] / "Contracts" / "src",
        ))
        if not candidate.is_dir():
            raise
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        from edwall_contracts.package import inspect_package
        from edwall_contracts.profiles import resolve_profile
    return inspect_package, resolve_profile


def _is_link_or_reparse(path):
    if path.is_symlink():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _read_bounded_file(path, limit):
    if _is_link_or_reparse(path):
        raise ValueError(f"Symlink or reparse point rejected: {path}")
    size = os.lstat(path).st_size
    if size > limit:
        raise ValueError(f"File exceeds size limit: {path}")
    chunks = []
    total = 0
    with path.open("rb") as stream:
        while chunk := stream.read(65536):
            total += len(chunk)
            if total > limit:
                raise ValueError(f"File exceeds size limit: {path}")
            chunks.append(chunk)
    return b"".join(chunks)


def read_wire(folder):
    """Read the original manifest bytes and its exact relative file inventory."""
    folder = Path(folder)
    if _is_link_or_reparse(folder):
        raise ValueError(f"Symlink or reparse point rejected: {folder}")
    manifest_path = folder / "manifest.json"
    raw = _read_bounded_file(manifest_path, MAX_WIRE_MANIFEST_BYTES)
    files_dir = folder / "files"
    if _is_link_or_reparse(files_dir):
        raise ValueError(f"Symlink or reparse point rejected: {files_dir}")
    files = {}
    total = len(raw)
    for path in files_dir.rglob("*"):
        if _is_link_or_reparse(path):
            raise ValueError(f"Symlink or reparse point rejected: {path}")
        if path.is_file():
            remaining = MAX_WIRE_TOTAL_BYTES - total
            content = _read_bounded_file(path, min(MAX_WIRE_FILE_BYTES, remaining))
            total += len(content)
            files[path.relative_to(files_dir).as_posix()] = content
    return raw, files


class _ReceiptRegister:
    """Record validated proposals. Each wire format owns its checks and event shape."""

    def __init__(self):
        self._records = {}
        self.events = []

    def _record(self, checked, manifest, profile, files, *, include_purpose=False):
        payload = json.loads(files["data/payload.json"])
        if not isinstance(payload, dict):
            payload = {}
        identity = (checked.project_id, checked.package_id, checked.revision)
        previous = self._records.get(identity)
        if previous is not None:
            if previous["manifestSha256"] == checked.manifest_sha256:
                return {"accepted": False, "duplicate": True, "receipt": previous}
            raise IntakeConflict(
                "PACKAGE_REVISION_CONFLICT: " + "/".join(identity) +
                " existing=" + previous["manifestSha256"] +
                " new=" + checked.manifest_sha256
            )
        receipt = {
            "receiptVersion": RECEIPT_VERSION,
            "receiptId": "rcpt-" + checked.purpose.lower() + "-" + checked.manifest_sha256[:16],
            "receiver": RECEIVER,
            "status": "received_for_review",
            "projectId": checked.project_id,
            "packageId": checked.package_id,
            "revision": checked.revision,
            "kind": checked.kind,
            "purpose": checked.purpose,
            "profileVersion": manifest["profileVersion"],
            "profileState": profile.state,
            "producer": manifest["producer"],
            "manifestSha256": checked.manifest_sha256,
            "payloadSha256": hashlib.sha256(files["data/payload.json"]).hexdigest(),
            "subjectId": payload.get("subjectId"),
            "actorId": payload.get("actorId"),
            "changeCount": len(payload.get("changes") or ()),
            "inputs": [
                {"projectId": ref.project_id, "packageId": ref.package_id,
                 "revision": ref.revision, "kind": ref.kind,
                 "manifestSha256": ref.manifest_sha256}
                for ref in checked.inputs
            ],
            "partial": checked.partial,
            "synthetic": checked.synthetic,
        }
        self._records[identity] = receipt
        event = {"packageId": checked.package_id, "revision": checked.revision,
                 "manifestSha256": checked.manifest_sha256}
        if include_purpose:
            event = {"purpose": checked.purpose, **event}
        self.events.append(event)
        return {"accepted": True, "duplicate": False, "receipt": receipt}


class E22Inbox(_ReceiptRegister):
    """An idempotent, in-memory receipt register for one Standard intake."""

    def accept(self, raw_manifest, files, *, project_id, training=False):
        """Return accepted/duplicate and the stable receipt, or reject the input.

        The Contracts validator rejects malformed envelopes and syntax errors.
        A repeat with the same manifest digest returns the original receipt.
        A different manifest for the same identity raises IntakeConflict.
        """
        inspect_package, resolve_profile = _contracts()
        checked = inspect_package(
            raw_manifest, files, project_id=project_id, purpose="E22", training=training
        )
        manifest = json.loads(raw_manifest.decode("utf-8"))
        profile = resolve_profile(
            manifest["kind"], manifest["producer"], manifest["profileVersion"], manifest["purpose"]
        )
        if profile is None or profile.recipient != RECEIVER:
            raise IntakeRejected("PROFILE_RECIPIENT")
        return self._record(checked, manifest, profile, files)

    def snapshot(self):
        return {"schema": "standard-e22-inbox-1",
                "records": list(self._records.values()),
                "events": list(self.events)}
