"""Synthetic envelopes derived from the tracked PS-01 example and fresh exports."""
from hashlib import sha256
import json
from pathlib import Path

from src.exchange.e22 import read_wire
from src.exchange.reader import read_package

ROOT = Path(__file__).parent
PARENT = ROOT / "standard_wire_ps01"
E22 = ROOT / "e22_wire"
PAYLOAD = "data/payload.json"
NATIVE = "data/native.xlsx"


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def reference(raw):
    manifest = json.loads(raw)
    return {key: manifest[key] for key in ("projectId", "packageId", "revision", "kind")} | {
        "manifestSha256": digest(raw)}


def envelope(template, files, **changes):
    manifest = json.loads(template)
    manifest.update(changes)
    manifest["files"] = [dict(path=key, bytes=len(data), sha256=digest(data)) for key, data in files.items()]
    return encode(manifest), files


def proposal(purpose):
    raw, files = read_wire(E22)
    if purpose == "E22":
        return raw, files
    producer = {"E23": "edwall-3d", "E24": "edwall-handover"}[purpose]
    data = json.loads(files[PAYLOAD])
    data.update(actorId=producer + "-reviewer", reason="Synthetic proposal for " + purpose)
    return envelope(raw, {PAYLOAD: encode(data)}, purpose=purpose, producer=producer,
                    packageId="TRAINING-" + purpose)


def revision_wire(exports, revision):
    raw, files = read_wire(PARENT)
    path = exports / f"EDWall-3D_{revision}.xlsx"
    rows = read_package(path)
    payload = json.loads(files[PAYLOAD])
    payload["publicationSha256"] = next(r["checksum"] for r in rows["Sources"] if r["id"] == "project")
    files = {PAYLOAD: encode(payload), NATIVE: path.read_bytes()}
    root = envelope(raw, files, projectId=rows["Manifest"][0]["project_id"], revision=revision)
    return {"E03": root, **{
        purpose: envelope(root[0], files, purpose=purpose, packageId="TRAINING-" + purpose,
                          inputs=[reference(root[0])]) for purpose in ("E02", "E04")}}


def model_wires():
    raw, files = read_wire(PARENT)
    # The original E04 pin uses lexical file order. Directory traversal varies by filesystem.
    files = dict(sorted(files.items()))
    old = envelope(raw, files, purpose="E04", packageId="STD-2-L03-fixture-E04", inputs=[reference(raw)])
    rows = read_package(PARENT / "files" / NATIVE)
    document, = rows["DocumentRequirements"]
    relation, = rows["Relations"]
    required = dict(state="required", reason="Training model required at delivery")
    payload = dict(
        recipient="Handover", nativeVersion="1.1.0", format="xlsx",
        publicationSha256=json.loads(files[PAYLOAD])["publicationSha256"],
        sourcePackageId=rows["Manifest"][0]["package_id"], stageId=document["stage_id"],
        classes=[dict(classId=c["id"], role=c["role"]) for c in rows["Classes"]],
        documents=[dict(ruleId=document["id"], classId=document["class_id"], documentId=document["document_id"],
                        stageId=document["stage_id"], state=document["state"], reason="Training passport")],
        relations=[dict(ruleId=relation["id"], fromClassId=relation["from_id"], fromRole=relation["from_role"],
                        toClassId=relation["to_id"], toRole=relation["to_role"], relation=relation["relation"],
                        **required)],
        geometry=[dict(classId=c["id"], **required) for c in rows["Classes"] if c["role"] != "document"],
        completeness=[dict(category=k, **required)
                      for k in ("data", "documents", "geometry", "relations", "criticalFindings")])
    model = envelope(old[0], {PAYLOAD: encode(payload), NATIVE: files[NATIVE]}, profileVersion="0.2.0",
                     payloadVersion="0.2.0", packageId="STD-2-L03-fixture-E04-MODEL")
    return old, model
