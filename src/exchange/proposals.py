"""Standard recipient intake for training E22/E23/E24 proposal returns.

The built-in exchange validator handles envelope/profile validation.  This module only
records the received_for_review receipt and protects its identity.  It is not a
decision on a proposed amendment.
"""
from __future__ import annotations

import json

from .e22 import _ReceiptRegister, RECEIPT_VERSION, RECEIVER, IntakeConflict, IntakeRejected, _contracts, read_wire

PROPOSAL_PURPOSES = ("E22", "E23", "E24")
MAX_MANIFEST_BYTES = 1024 * 1024


class ProposalInbox(_ReceiptRegister):
    """Idempotent, in-memory receipt register for Standard proposal returns."""

    def accept(self, raw_manifest, files, *, project_id, training=False):
        """Return accepted/duplicate and stable receipt, or reject the input."""
        if not isinstance(raw_manifest, (bytes, bytearray)) or len(raw_manifest) > MAX_MANIFEST_BYTES:
            raise IntakeRejected("PROFILE_RECIPIENT")
        try:
            manifest = json.loads(raw_manifest.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise IntakeRejected("PROFILE_RECIPIENT") from exc
        if not isinstance(manifest, dict):
            raise IntakeRejected("PROFILE_RECIPIENT")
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
        return self._record(checked, manifest, profile, files, include_purpose=True)

    def snapshot(self):
        return {"schema": "standard-proposal-inbox-1",
                "purposes": list(PROPOSAL_PURPOSES),
                "records": list(self._records.values()),
                "events": list(self.events)}
