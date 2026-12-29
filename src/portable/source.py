"""Read a single published rule in a private, disposable copy of a local project."""
import base64
import csv
from hashlib import sha256
from io import StringIO
import re
from tempfile import TemporaryDirectory

from src.adapters.backup import verify
from src.adapters.projects import ProjectStore
from src.adapters.revisions import publication
from src.model.requirement_preview import effective_cell
from src.model.tagging import ancestors


ASSET = dict(project="project_id", site="site_id", position="position_id", instance="instance_id",
             revision="revision", document="document_id", tag="tag")
RULE = dict(revision="standard_revision", publicationSha256="publication_sha256",
            stageId="stage_id", classId="class_id", propertyId="property_id",
            requirementId="requirement_id")


def document_cell(raw, filename, link):
    """Resolve a row by file digest, exact key, physical address and declared references."""
    anchor = link["anchor"]
    if sha256(raw).hexdigest() != anchor["source"]:
        return None
    name, sep, address = anchor["cell"].rpartition("#")
    if not sep or name != filename:
        return None
    match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})", address)
    if not match:
        return None
    column = 0
    for ch in match[1]:
        column = column * 26 + ord(ch) - 64
    text = raw.decode("utf-8-sig")
    first = text.partition("\n")[0].partition("\r")[0]
    delimiter = next((d for d in (";", "\t") if d in first and "," not in first), ",")
    rows = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
    names = next(rows, None)
    if not names or len(names) != len(set(names)) or column > len(names):
        return None
    if names[column - 1] != "cost":
        return None
    if not {"work_id", "currency", *ASSET.values(), *RULE.values()} <= set(names):
        return None
    key = names.index("work_id")
    selected = None
    for n, row in enumerate(rows, 2):
        if not row:
            continue
        if len(row) != len(names):
            return None
        if row[key] != link["tag"]:
            continue
        if selected is not None or n != int(match[2]):
            return None
        selected = dict(zip(names, row))
    return selected


def read_source(message):
    """A CSV binds the asset to the rule. Only the publication supplies the rule itself."""
    link = message["link"]
    anchor = link["anchor"]
    stamp = anchor["standard"]
    key = anchor["project"]
    if not re.fullmatch("[0-9a-f]{32}", key) or message["name"] != key + ".soma.sqlite":
        return {"reason": "project"}
    raw = base64.b64decode(message["csv"], validate=True)
    try:
        row = document_cell(raw, message["filename"], link)
    except (UnicodeError, csv.Error):
        row = None
    if not row or row["document_id"] != anchor["document"]:
        return {"reason": "document"}
    if row["project_id"] != key or row["site_id"] != anchor["site"]:
        return {"reason": "project"}
    if (row["revision"] != anchor["revision"] or row["standard_revision"] != stamp["revision"]
            or row["publication_sha256"] != stamp["publicationSha256"]):
        return {"reason": "revision"}
    if (any(row[field] != anchor[k] for k, field in ASSET.items()) or
            any(row[field] != stamp[k] for k, field in RULE.items())):
        return {"reason": "missing"}
    obj, attr, stage = stamp["classId"], stamp["propertyId"], stamp["stageId"]
    if stamp["requirementId"] != "/".join((obj, attr, stage)):
        return {"reason": "missing"}
    with TemporaryDirectory(prefix="published-rule-") as tmp:
        store = ProjectStore(tmp)
        store.path(key).write_bytes(base64.b64decode(message["database"], validate=True))
        project = verify(store, key)
        snapshot = publication(store, key, stamp["revision"])
        if snapshot.checksum != stamp["publicationSha256"]:
            return {"reason": "revision"}
        catalog, model = snapshot.catalog, snapshot.model
        classes = {item.id: item for item in catalog.classes}
        if obj not in classes or attr not in model.attributes or stage not in model.stages:
            return {"reason": "missing"}
        owner, cell = effective_cell(model, ancestors(catalog, obj), attr, stage)
        if not owner:
            return {"reason": "missing"}
        field = model.attributes[attr]
        assignment = model.assignments.get(attr + "/" + stage, {})
        return dict(project=project.name, revision=snapshot.event.revision, published=snapshot.event.time,
                    stage=model.stages[stage], subject=classes[obj].code, owner=classes[owner].code,
                    evidencePolicy=cell.get("evidencePolicy"),
                    attribute=field.code, state=cell["state"], low=field.low, high=field.high,
                    unit=field.unit, source=model.sources.get(assignment.get("source"), ""),
                    value=row["cost"], valueUnit=row["currency"])
