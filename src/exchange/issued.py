"""Versioned, project-bound E02 rules. No document decision or acceptance is inferred."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import re


def digest(raw):
    return sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def day(value):
    check(type(value) is str and date.fromisoformat(value).isoformat() == value, "Invalid date")
    return value


def validate(policy):
    check(policy["schema"] == "edwall.standard.range/1" and policy["purpose"] == "E02"
          and policy["recipient"] == "Audit" and policy["projectId"], "Wrong destination")
    check(policy["sources"] and all(re.fullmatch("[a-f0-9]{64}", h) for h in policy["sources"].values()),
          "Missing provenance")
    check(type(policy["digits"]) is int and 1 <= policy["digits"] <= 12, "Number width")
    ranges = {r["id"]: r for r in policy["ranges"]}
    check(len(ranges) == len(policy["ranges"]) and ranges, "Range ID")
    for item in ranges.values():
        check(item["prefix"] in policy["pbs"] and item["recipient"] and item["decision"]
              and item["status"] in ("issued", "requested") and day(item["effective"])
              and 0 < item["start"] <= item["end"] < 10**policy["digits"], "Range scope")
    versions = policy["versions"]
    for key in ("revision", "effective"):
        check(len({v[key] for v in versions}) == len(versions) > 0, "Ambiguous revision")
    for version in versions:
        check(day(version["effective"]) and version["revision"] and version["classId"] and version["unit"]
              and version["code"] and version["sourceMask"] and version["propertyId"] and version["ranges"]
              and isinstance(version["dn"], list) and version["dn"]
              and all(isinstance(n, str) and n.strip() for n in version["dn"]), "Incomplete rule")
        for key in version["ranges"]:
            item = ranges[key]
            check(item["status"] == "issued" and item["effective"] <= version["effective"]
                  and item["code"] == version["code"], "Unissued range")
    for item in ranges.values():
        check(any(v["revision"] == item["revision"] and
                  (item["status"] == "requested" or item["id"] in v["ranges"]) for v in versions),
              "Unknown issue revision")
    return policy


def collisions(policy):
    validate(policy)
    found = []
    ranges = policy["ranges"]
    for i, a in enumerate(ranges):
        for b in ranges[i+1:]:
            if (a["prefix"], a["code"]) != (b["prefix"], b["code"]):
                continue
            lo, hi = max(a["start"], b["start"]), min(a["end"], b["end"])
            if lo <= hi:
                found.append(dict(left=a["id"], right=b["id"], start=lo, end=hi, count=hi-lo+1))
    return found


def assess(policy, row):
    """Compare the exact tag and local rule on the document date. Fail closed on unknowns."""
    when = day(row["date"])
    candidates = [v for v in policy["versions"] if v["effective"] <= when]
    if not candidates:
        return ["NO_RULE"]
    rule = max(candidates, key=lambda v: v["effective"])
    errors = []
    if row["projectId"] != policy["projectId"]:
        errors.append("PROJECT")
    for field in ("revision", "classId", "code", "unit", "propertyId"):
        if row.get(field) != rule[field]:
            errors.append(field)
    if str(row.get("dn")) not in rule["dn"]:
        errors.append("DN")
    tag = row.get("tag", "")
    prefix, _, number = tag.rpartition("-" + rule["code"] + "-")
    if not prefix or not re.fullmatch("[0-9]{%s}" % policy["digits"], number) or not int(number):
        return errors + ["MASK"]
    if prefix not in policy["pbs"] or prefix != row.get("pbs"):
        errors.append("PBS")
    valid = [r for r in policy["ranges"] if r["prefix"] == prefix and r["code"] == rule["code"]
             and r["id"] in rule["ranges"] and r["status"] == "issued" and r["effective"] <= when
             and r["start"] <= int(number) <= r["end"]]
    if len(valid) != 1:
        errors.append("RANGE")
    elif valid[0]["recipient"] != row.get("recipient"):
        errors.append("RECIPIENT")
    return errors


def evaluate(policy, rows):
    validate(policy)
    keys = Counter((r["projectId"], r["document"], r["documentRevision"], r["tag"]) for r in rows)
    result = []
    for row in rows:
        reasons = assess(policy, row)
        if keys[row["projectId"], row["document"], row["documentRevision"], row["tag"]] > 1:
            reasons.append("DUPLICATE")
        result.append(dict(**row, errors=reasons, status="hold" if reasons else "candidate"))
    return result


def verify(folder):
    pins = json.loads((folder/"inventory.json").read_bytes())
    for name, h in pins.items():
        check(name == name.split("/")[-1] and "\\" not in name and ":" not in name and
              digest((folder/name).read_bytes()) == h, "Digest mismatch: " + name)
    policy = validate(json.loads((folder/"E02.json").read_bytes()))
    cases = json.loads((folder/"cases.json").read_bytes())
    check(evaluate(policy, cases) == json.loads((folder/"results.json").read_bytes()), "Replay mismatch")
    check(collisions(policy) == json.loads((folder/"collisions.json").read_bytes()), "Overlap mismatch")
    for case in json.loads((folder/"negative.json").read_bytes()):
        check(case["error"] in assess(policy, case["row"]), case["error"])
    print(policy["projectId"], len(cases), "rows verified", sum(x["count"] for x in collisions(policy)),
          "overlaps", digest((folder/"E04.json").read_bytes()))


if __name__ == "__main__":
    import sys
    from pathlib import Path
    verify(Path(sys.argv[1]))
