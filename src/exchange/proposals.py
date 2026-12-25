"""Standard recipient intake for training E22/E23/E24 proposal returns.

The shared Contracts package owns envelope/profile validation.  This module only
records the received_for_review receipt and protects its identity.  It is not a
decision on a proposed amendment.
"""
from __future__ import annotations

import hashlib
import json

from .e22 import RECEIPT_VERSION, RECEIVER, IntakeConflict, IntakeRejected, _contracts, read_wire

PROPOSAL_PURPOSES = ("E22", "E23", "E24")


class ProposalInbox:
    """Idempotent, in-memory receipt register for Standard proposal returns."""

    def __init__(self):
        self._records = {}
        self.events = []

    def accept(self, raw_manifest, files, *, project_id, training=False):
        """Return accepted/duplicate and stable receipt, or reject the input."""
        manifest = json.loads(raw_manifest.decode("utf-8"))
        purpose = manifest.get("purpose")
        if purpose not in PROPOSAL_PURPOSES:
            raise IntakeRejected("PROFILE_RECIPIENT")
        inspect_package, resolve_profile = _contracts()
        checked = inspect_package(raw_manifest, files, project_id=project_id,
                                  purpose=purpose, training=training)
        profile = resolve_profile(manifest["kind"], manifest["producer"],
                                  manifest["profileVersion"], manifest["purpose"])
        if profile is None or profile.recipient != RECEIVER:
            raise IntakeRejected("PROFILE_RECIPIENT")
        payload = json.loads(files["data/payload.json"])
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
            "receiptId": "rcpt-" + purpose.lower() + "-" + checked.manifest_sha256[:16],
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
            "subjectId": payload["subjectId"],
            "actorId": payload["actorId"],
            "changeCount": len(payload["changes"]),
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
        self.events.append({"purpose": purpose, "packageId": checked.package_id,
                            "revision": checked.revision,
                            "manifestSha256": checked.manifest_sha256})
        return {"accepted": True, "duplicate": False, "receipt": receipt}

    def snapshot(self):
        return {"schema": "standard-proposal-inbox-1",
                "purposes": list(PROPOSAL_PURPOSES),
                "records": list(self._records.values()),
                "events": list(self.events)}
