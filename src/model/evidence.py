"""Engineering evidence requested for one class, property and project stage."""
from src.i18n import tr

EVIDENCE = {"dataSheet": "Data sheet", "certificate": "Certificate", "register": "Register entry"}
CRITICALITY = {"blocking": "Blocking", "advisory": "Advisory"}


def validate_policy(policy, state):
    if (not isinstance(policy, dict) or set(policy) != {"evidence", "criticality"}
            or not isinstance(policy["evidence"], str) or policy["evidence"] not in EVIDENCE
            or not isinstance(policy["criticality"], str) or policy["criticality"] not in CRITICALITY):
        raise ValueError(tr("Select a valid evidence type and criticality."))
    if state not in ("required", "optional"):
        raise ValueError(tr("Clear the evidence type before excluding or deferring this requirement."))
    if state == "required" and policy["criticality"] != "blocking":
        raise ValueError(tr("Required values need blocking evidence."))
    return policy


def for_edit(state, old, evidence=None, criticality=None):
    """Omission preserves a policy. An empty selection explicitly clears it."""
    if evidence is None and criticality is None:
        return validate_policy(old, state).copy() if old is not None else None
    if evidence == "" and criticality in ("", None):
        return None
    if criticality in ("", None):
        criticality = "blocking" if state == "required" else "advisory"
    return validate_policy(dict(evidence=evidence, criticality=criticality), state)


def describe(policy):
    return tr(EVIDENCE[policy["evidence"]]) + " · " + tr(CRITICALITY[policy["criticality"]])
