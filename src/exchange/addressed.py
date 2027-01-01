"""Project bindings for an addressed inspection without editing any native publication."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from src.exchange.reader import read_package
from src.exchange.issued import check, digest
from src.exchange.inspection import encode, inspection_package


def reference(raw):
    data = json.loads(raw)
    return {k:data[k] for k in ("projectId", "packageId", "revision", "kind")} | {"manifestSha256":digest(raw)}


def addressed(store, key, previous, fields, rows, excluded, created, package_id):
    """Reissue E04 with valid examples and exact per-class units from the approved sidecar."""
    prior = json.loads(previous)
    check(fields["reference"] == reference(previous) and prior["projectId"] == key and
          prior["purpose"] == "E04" and fields["recipient"] == "Handover", "Wrong parent")
    classes = {}
    allowed = set()
    for item in fields["classes"]:
        cid = item["classId"]
        allowed.add((cid, item["code"]))
        check(classes.setdefault(cid, item["fields"]) == item["fields"], "Ambiguous slot unit")
    assets = {}
    for row in rows:
        cid, code, oid = row["Класс"], row["Код"], row["ID"]
        if oid in excluded or (cid,code) not in allowed or cid in assets:
            continue
        check(oid.startswith(fields["projectCode"]+"-"), "Wrong project")
        assets[cid] = dict(classId=cid, sourceCode=code, position=row["Тег"], instance=oid,
                           objectId=oid, site=fields["projectCode"], aliases=[], revision="01")
    check(assets.keys() == classes.keys(), "No eligible example for a class")
    stage = "CHECK"
    policies = {"/".join((cid, slot, stage)):dict(criticality="blocking", evidence="register")
                for cid, props in classes.items() for slot in props}
    manifest, files, policy = inspection_package(
        store, key, prior["revision"], scope=prior["scope"], stage=stage, organization="EPC",
        assets=list(assets.values()), policies=policies, geometry=dict.fromkeys(assets, "required"),
        created_at=created, package_id=package_id)
    data = json.loads(policy)
    for rule in data["rules"]:
        field = classes[rule["classId"]][rule["propertyId"]]
        check(rule["source"].partition(" / ")[0] == field["propertyId"]
              and "unit" in field and field["unit"] != "", "Property ID or unit mismatch")
        rule["unit"] = field["unit"]
    return manifest, files, encode(data), encode(dict(fields, reference=reference(manifest)))


def local_parent(code, original, fields_raw, native, published, created, package_id):
    """The E03 envelope uses the native project ID. The project code stays in the external binding."""
    fields = json.loads(fields_raw)
    check(fields["reference"] == reference(original) and fields["projectCode"] == code,
          "Wrong project or earlier publication")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "native.xlsx"
        path.write_bytes(native)
        tables = read_package(path)
    head = tables["Manifest"][0]
    check(head["project_id"] == fields["reference"]["projectId"]
          and head["revision"] == fields["reference"]["revision"]
          and head["schema_version"] == "1.1.0" and json.loads(original)["purpose"] == "E04"
          and [r["checksum"] for r in tables["Sources"] if r["id"] == "project"] == [published],
          "Native publication does not match the addressed revision")
    rules = [dict(kind=c["code"], field=slot, required=True, unit=v["unit"], type="text",
                  nonempty_after_strip=True) for c in fields["classes"] for slot,v in c["fields"].items()]
    payload = dict(nativeVersion="1.1.0", format="xlsx", publicationSha256=published,
                   rules=rules, unsupportedRules=[])
    files = {"data/native.xlsx":native, "data/payload.json":encode(payload)}
    raw = encode(dict(schemaVersion="0.1.0", profileVersion="0.1.0", payloadVersion="0.1.0",
                      kind="standard", producer="edwall-standard", projectId=head["project_id"], purpose="E03",
                      packageId=package_id, revision=fields["reference"]["revision"], createdAt=created,
                      inputs=[], scope=json.loads(original)["scope"], completeness="complete", synthetic=True,
                      limitations=["Local training projection. Verify the external E04 binding before use."],
                      files=[dict(path=k, bytes=len(v), sha256=digest(v)) for k,v in files.items()]))
    annex = encode(dict(schema="edwall.standard.binding/1", purpose="E03", reference=reference(raw),
                        e04=reference(original), fieldsSha256=digest(fields_raw), projectCode=code,
                        publicationSha256=published, nativeSha256=digest(native)))
    return raw, files, annex
