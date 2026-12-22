"""Full published EDWall-3D exchange with a lossless publication snapshot."""

from collections import defaultdict
from hashlib import sha256
import json

from src.exchange.contract import EDWALL_PROFILE, PackageError
from src.exchange.extended import fingerprint
from src.model.profiles import mask_errors, settings


CHUNK = 12000  # A Unicode chunk fits the UTF-16 cell limit even with non-BMP characters.


def projected_masks(model, catalog):
    config = settings({}, "ECMAScript", 2048)
    masks = list(model.resolved_masks(catalog))
    blocked = {(obj, rule) for obj, rule, _, _ in mask_errors(model, catalog, EDWALL_PROFILE, config, masks)}
    limitations = {(obj, rule): "length" if len(mask.expression) > config["limit"] else "dialect"
                   for obj, rule, _, mask in masks if (obj, rule) in blocked}
    return masks, limitations


def snapshot_rows(snapshot):
    if not snapshot.payload:
        raise PackageError("StandardSnapshot: a verified publication is required")
    for i, start in enumerate(range(0, len(snapshot.payload), CHUNK), 1):
        yield dict(position=i, payload=snapshot.payload[start:start + CHUNK])


def payload(rows):
    chunks = sorted(rows["StandardSnapshot"], key=lambda row: row["position"])
    if not chunks or any(row["position"] != i or not 0 < len(row["payload"]) <= CHUNK
                         for i, row in enumerate(chunks, 1)):
        raise PackageError("StandardSnapshot: missing or invalid chunks")
    text = "".join(row["payload"] for row in chunks)
    source = next((row for row in rows["Sources"] if row["id"] == "project"), {})
    if sha256(text.encode("utf-8")).hexdigest() != source.get("checksum"):
        raise PackageError("StandardSnapshot: publication checksum differs")
    return text


def verify(rows):
    header = rows["Manifest"][0]
    if fingerprint(rows) != header["package_id"]:
        raise PackageError("EDWall-3D · package_id")
    try:
        snapshot = json.loads(payload(rows))
        event = snapshot["publication"]
        if (snapshot["project"], snapshot["revision"], event["revision"], event["state"]) != (
                header["project_id"], header["revision"], header["revision"], "published"):
            raise PackageError("StandardSnapshot: publication identity differs")
        if not isinstance(json.loads(snapshot["standard"]), dict) or not isinstance(snapshot["catalog"], dict):
            raise PackageError("StandardSnapshot: incomplete standard or catalogue")
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise PackageError("StandardSnapshot: invalid publication") from exc
    positions = defaultdict(list)
    for row in rows["ClassRules"]:
        positions[row["class_id"]].append(row["position"])
        if (row["dialect"] != "ECMAScript" or row["match_mode"] != "full" or not row["case_sensitive"]
                or bool(row["expression"]) == bool(row["limitation"])
                or row["limitation"] not in (None, "length", "dialect")
                or len(row["expression"] or "") > 2048):
            raise PackageError("ClassRules: invalid validation data · " + row["id"])
    for key, seq in positions.items():
        if sorted(seq) != list(range(1, len(seq) + 1)):
            raise PackageError("ClassRules: missing position · " + key)


def limitations(rows):
    from src.i18n import tr

    classes = {row["id"]: row["code"] for row in rows["Classes"]}
    rules = {row["id"]: row["name"] for row in rows["Rules"]}
    reasons = {"length": tr('This expression exceeds the EDWall-3D length limit.'),
               "dialect": tr('This expression uses syntax outside the EDWall-3D profile.')}
    return [f"{classes[row['class_id']]} · {rules[row['rule_id']]} · {reasons[row['limitation']]}"
            for row in rows["ClassRules"] if row["limitation"]]
