"""Build a synthetic published example for recipient-side conformance testing."""
import argparse
from dataclasses import replace
from base64 import b64encode
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.unit.test_inspection import plant
from src.demo import publish
from src.exchange.inspection import inspection_package, encode, preview_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--evidence", action="store_true",
                        help="Assign all three evidence types in the second publication.")
    args = parser.parse_args()
    dest = args.output.resolve()
    if not dest.is_relative_to(ROOT.parent / ".local/codex/release"):
        parser.error("Use an empty local release directory")
    dest.mkdir(parents=True)
    store, uid, params = plant(dest / "project")
    raw, files, policy = inspection_package(store, uid, "R1", **params)
    (dest / "requirements.json").write_bytes(encode(dict(manifest=b64encode(raw).decode(),
        files={key: b64encode(value).decode() for key, value in files.items()})))
    (dest / "inspection.json").write_bytes(policy)
    (dest / "coverage.json").write_bytes(encode(preview_policy(policy)))
    next_params = params | {"package_id": "STD-02"}
    with store.edit_standard(store.open(uid)) as model:
        key = next(k for k,a in model.attributes.items() if a.code == "POWER")
        model.save_attribute(replace(model.attributes[key], high="89"), key)
        if args.evidence:
            types = {"FLOW": "dataSheet", "POWER": "certificate", "STATE": "register"}
            next_params["policies"] = {}
            for cell in params["policies"]:
                attr = model.attributes[cell.split("/")[1]]
                rule = dict(evidence=types[attr.code], criticality="blocking")
                model.decide(cell, "required", "Supplier record", author="Engineer", **rule)
                next_params["policies"][cell] = rule
    publish(store, store.open(uid))
    later, additions, next_policy = inspection_package(store, uid, "R2", **next_params)
    (dest / "next-requirements.json").write_bytes(encode(dict(manifest=b64encode(later).decode(),
        files={key: b64encode(value).decode() for key, value in additions.items()})))
    (dest / "next-policy.json").write_bytes(next_policy)
    if inspection_package(store, uid, "R1", **params) != (raw,files,policy):
        raise ValueError("The published source changed.")


if __name__ == "__main__":
    main()
