"""Catalogue versions tag immutable publications. Only owners and administrators can open archives."""
import re

from src.adapters.projects import timestamp
from src.adapters.revisions import publication, events_for, status
from src.i18n import tr
from src.server import catalogue, editor, work
from src.server.access import Denied

RELEASE_NUMBER = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


def retired(db, key):
    return bool(db.execute("SELECT 1 FROM retired WHERE project=?", (key,)).fetchone())


def tags(db, key):
    return [dict(version=v, revision=r, generation=g, author=a, time=t, checksum=c)
            for v, r, g, a, t, c in db.execute("""
                SELECT version,revision,generation,author,created,checksum FROM releases
                WHERE project=? ORDER BY generation DESC""", (key,))]


def number(latest, generation):
    prefix, base = ("0.0.0", 0) if not latest else (latest["version"], latest["generation"])
    return f"{prefix}.{generation - base}"


FIRST_PAGE = 9223372036854775807


def page(db, project, admin, events, before=FIRST_PAGE, remaining=None):
    if remaining is None:
        remaining = len(events)
    if (type(before) is not int or not 0 < before <= FIRST_PAGE or
            type(remaining) is not int or not 0 <= remaining <= len(events)):
        raise ValueError(tr("Project changed. Refresh before comparing."))
    # Imported operations can be older than rows already saved in Portable.
    anchor = None
    if before != FIRST_PAGE:
        anchor = db.execute("SELECT changed FROM operations WHERE project=? AND seq=?",
                            (project.id, before)).fetchone()
        if anchor is None:
            raise ValueError(tr("Project changed. Refresh before comparing."))
        anchor = anchor[0]
    rows = db.execute("""SELECT seq,name,operation,changed,note FROM operations
                         WHERE project=? AND (? IS NULL OR (changed,seq) < (?,?))
                         ORDER BY changed DESC,seq DESC LIMIT 201""",
                      (project.id, anchor, anchor, before)).fetchall()
    actions = [(a, op, t, note if admin or op != "recover" else "") for _, a, op, t, note in rows]
    merged = [(dict(author=a, state=op, time=t, reason=note, revision=""), row[0])
              for row, (a, op, t, note) in zip(rows, actions)]
    merged.extend(({k: v for k, v in event.items() if k != "changes"}, None)
                  for event in reversed(events[max(0, remaining-201):remaining]))
    merged.sort(key=lambda pair: pair[0]["time"], reverse=True)
    for _, seq in merged[:200]:
        if seq is None:
            remaining -= 1
        else:
            before = seq
    cursor = dict(before=str(before), remaining=str(remaining)) if len(merged) > 200 else None
    return dict(history=[item for item, _ in merged[:200]], cursor=cursor), actions[:200]


def details(office, project, user, role, admin, lock, events, page_data):
    db, key = office.db, project.id
    releases = tags(db, key)
    latest = releases[0] if releases else None
    stopped = retired(db, key)
    archive = [dict(id=k, owner=a, time=t, label=l) for k, a, t, l in db.execute("""
        SELECT id,owner,saved,label FROM archives WHERE project=? AND (owner=? OR ?)
        ORDER BY saved DESC""", (key, user, admin))]
    published = bool(events and events[-1]["state"] == "published"
                     and events[-1]["generation"] == project.generation)
    return dict(version=number(latest, project.generation), modified=project.modified,
                tags=releases, archives=archive, **page_data, retired=stopped,
                canTag=role=="editor" and published and not stopped and not lock and
                       (not latest or latest["generation"] < project.generation),
                canRetire=admin and role=="editor" and not stopped and not lock)


def archive(office, store, key, user, admin, data):
    row = office.db.execute("""SELECT body FROM archives WHERE id=? AND project=?
                            AND (owner=? OR ?)""", (data["archive"], key, user, admin)).fetchone()
    if not row:
        raise Denied
    with work.copy(office, key, row[0]) as saved:
        p = saved.open(key)
        before = editor.contents(saved.read_standard(key), saved.read_classes(key))
    current = store.open(key)
    if current.generation != data["generation"]:
        raise ValueError(tr("Project changed. Refresh before comparing."))
    after = editor.contents(store.read_standard(key), store.read_classes(key))
    for model, project in ((before, p), (after, current)):
        model["metadata"] = {"project": dict(name=project.name, code=project.code, description=project.description)}
    return dict(name=p.name, code=p.code, description=p.description, generation=p.generation,
                snapshot=before, **editor.compare_contents(before, after))


def change(office, key, user, data, admin):
    db, store = office.db, office.store
    p = store.open(key)
    if work.status(office, key) or retired(db, key) or p.generation != data["generation"]:
        raise ValueError(tr("Standard is locked, retired or out of date."))
    op = data["op"]
    with db:
        if op == "retireStandard":
            if not admin:
                raise Denied
            note = data["reason"].strip()
            if not note:
                raise ValueError(tr("Enter a reason."))
            from src.server.composition import references
            projects, issues = store.catalog()
            if issues or any(key in references(store.read_standard(item.id))
                             for item in projects if item.id != key):
                raise ValueError(tr("Cannot retire a referenced or unchecked base."))
            for other, body in db.execute("""SELECT project,body FROM work UNION ALL
                                            SELECT project,previous FROM work WHERE previous IS NOT NULL
                                            UNION ALL SELECT project,body FROM work_steps"""):
                with work.copy(office, other, body) as draft:
                    if key in references(draft.read_standard(other)):
                        raise ValueError(tr("Cannot retire a referenced or unchecked base."))
            db.execute("INSERT INTO retired VALUES(?,?,?,?)", (key, user, timestamp(), note))
        else:
            state, revision = status(events_for(store, p), p.generation)
            if state != "published":
                raise ValueError(tr("Publish the current revision before tagging it."))
            release = publication(store, key, revision)
            rows = tags(db, key)
            latest = rows[0] if rows else None
            note = data["version"]
            if not RELEASE_NUMBER.fullmatch(note):
                raise ValueError(tr("Enter Major.Minor.Revision using whole numbers."))
            current = number(latest, p.generation)
            if ((latest and latest["generation"] >= p.generation) or
                    tuple(map(int, (note+".0").split("."))) <= tuple(map(int, current.split(".")))):
                raise ValueError(tr("Use a new publication and a higher release number."))
            db.execute("INSERT INTO releases VALUES(?,?,?,?,?,?,?)",
                       (key, note, revision, p.generation, user, timestamp(), release.checksum))
        catalogue.log(db, key, user, op, note)
    return dict(saved=True)
