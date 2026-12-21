"""Resolve authorised publication pins, never mutable source tables."""
import json

from src.adapters.composition import materialise
from src.adapters.revisions import events_for, publication
from src.i18n import tr
from src.model.composition import engineering, overlay, reconcile
from src.model.profiles import digest
from src.server import editor, versions
from src.server.access import Denied


def references(model):
    return {model.basis.get("id")} | {r["id"] for r in model.definitions.get("composition", {}).get("pins", [])}


def guard(office, key, model):
    projects, issues = office.store.catalog()
    known = {p.id for p in projects}
    pending, seen = list(references(model)), set()
    if issues and model.definitions.get("composition"):
        raise ValueError(tr("Cannot verify dependencies."))
    while pending:
        item = pending.pop()
        if item == key:
            raise ValueError(tr("Composition cycle."))
        if item not in known or item in seen:
            continue
        if versions.retired(office.db, item):
            raise ValueError(tr("Unavailable base version."))
        seen.add(item)
        pending.extend(references(office.store.read_standard(item)))


def options(office, grants, key):
    result = []
    for other, role in grants.items():
        if other == key or role == "reviewer" or versions.retired(office.db, other):
            continue
        p = office.store.open(other)
        releases = versions.tags(office.db, other)
        def version(e):
            previous = next((r for r in releases if r["generation"] <= e.generation), None)
            return versions.number(previous, e.generation)
        items = {e.revision: version(e)
                 for e in reversed(events_for(office.store, p)) if e.state == "published"}
        if items:
            result.append(dict(id=other, name=p.name, revisions=items,
                               actual=versions.number(next(iter(releases), None), p.generation)))
    return result


def build(office, store, grants, project, data, user):
    key = project.id
    model = store.read_standard(key)
    local = engineering(editor.contents(model, store.read_classes(key)))
    saved = model.definitions.get("composition", {})
    selected = json.loads(data["pins"])
    choices = json.loads(data.get("choices", "{}"))
    if not isinstance(selected, list) or not isinstance(choices, dict):
        raise TypeError
    available = {v["id"]:v for v in options(office, grants, key)}
    parts, names = [], {}
    for item in selected:
        other, revision = item["id"], item["revision"]
        if other == key:
            raise ValueError(tr("Composition cycle."))
        if other in names:
            raise ValueError(tr("Duplicate base."))
        if grants.get(other) not in ("reader", "editor"):
            raise Denied
        if other not in available or revision not in available[other]["revisions"]:
            raise ValueError(tr("Unavailable base version."))
        p = available[other]
        source = publication(office.store, other, revision)
        pin = dict(id=other, revision=revision, name=p["name"], checksum=source.checksum,
                   required=p["revisions"][revision], abstract=bool(source.model.definitions.get("abstract")))
        parts.append((pin, engineering(editor.contents(source.model, source.catalog))))
        names[other] = p["name"] + " · " + revision
    base, owners = overlay(parts)
    # Legacy "create from edition" kept a checksum but no composition. Recover that
    # exact ancestor when explicitly selecting its successor for the first time.
    origin = model.basis.get("id")
    if not saved and origin in names and model.basis.get("checksum"):
        for event in events_for(office.store, office.store.open(origin)):
            if event.state != "published" or event.generation != model.basis["version"]:
                continue
            original = publication(office.store, origin, event.revision)
            if original.checksum == model.basis["checksum"]:
                saved = dict(base=engineering(editor.contents(original.model, original.catalog)))
                break
    merged, rows = reconcile(saved.get("base", {}), base, local, owners, choices)
    pins = [pin for pin, _ in parts]
    if pins:
        merged["definitions"]["composition"] = dict(base=base, owners=owners, pins=pins)
    if data.get("abstract") == "yes":
        merged["definitions"]["abstract"] = True
    model.definitions = merged["definitions"]
    guard(office, key, model)
    # Presentation language and current draft numbers never affect a pinned calculation.
    fingerprint = digest([user, key, project.generation, data.get("started"), merged, rows])
    result = dict(rows=rows, pins=pins, names=names, titles=editor.names(local) | editor.names(merged),
                  fingerprint=fingerprint,
                  unresolved=sum(1 for r in rows if r["conflict"] and not r["choice"]))
    if data["op"] == "composePreview":
        return result
    if result["unresolved"] or data["fingerprint"] != fingerprint:
        raise ValueError(tr("Review all decisions and preview again."))
    layers = model.layers
    for k in set(saved.get("base", {}).get("attributes", {})) | set(base.get("attributes", {})):
        attr = base.get("attributes", {}).get(k)
        effective = merged["attributes"].get(k)
        if not attr or not effective:
            layers.pop(k, None)
            continue
        chain = dict(base=dict(value=attr, reason=names[owners["attributes"][k]]))
        if effective != attr:
            previous = layers.get(k, {}).get("project", {})
            chain["project"] = dict(value=effective, reason=previous.get("reason",data["reason"]),
                                    author=previous.get("author",user))
        layers[k] = chain
    merged.update(layers=layers, basis=model.basis, profiles=model.profiles, rule_history=model.rule_history)
    return merged, result


def apply(model, writer, merged, user, reason):
    materialise(model, writer, merged, user, reason)
