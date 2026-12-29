"""Append-only workflow. A published copy never consults current project tables."""
from src.i18n import tr
from dataclasses import asdict, dataclass
import json

from src.adapters import classes
from src.adapters.projects import ProjectError, ProjectStore, connection, read_project, timestamp
from src.model.classes import (ClassCatalog, ClassRecord, Installation, NameChange, Origin,
                               require_text)
from src.model.profiles import check_profile, digest
from src.model.standard import Standard

ACTIONS = {"draft": ("review",), "review": ("returned", "approved"),
           "returned": ("review",), "approved": ("returned", "published"),
           "published": ()}
TITLES = dict(draft='Draft', review='Under review', returned='Returned',
              approved='Approved', published='Published')


@dataclass(frozen=True)
class Event:
    generation: int
    revision: str
    state: str
    author: str
    reason: str
    time: str


def history(db):
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='workflow'").fetchone():
        return []
    return [Event(*row) for row in db.execute(
        "SELECT generation,revision,state,author,reason,time FROM workflow ORDER BY generation")]


def status(events, generation):
    if not events:
        return "draft", "R1"
    last = events[-1]
    if last.state == "published" and last.generation != generation:
        return "draft", "R" + str(int(last.revision[1:]) + 1)
    return last.state, last.revision


def events_for(store, project):
    with connection(store.path(project.id)) as db:
        return history(db)


def transition(store, project, action, author, reason):
    require_text(author=author, reason=reason)
    with connection(store.path(project.id)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if read_project(db, project.id) != project:
            raise ProjectError(tr('Project changed. Open the current version.'))
        state, revision = status(history(db), project.generation)
        if action not in ACTIONS[state]:
            raise ProjectError(tr('Transition unavailable for current revision.'))
        model, catalog = ProjectStore._standard(db), classes.catalog(db)
        if action != "returned":
            model.validate_classes(catalog)
            if not catalog.classes or not model.profiles:
                raise ValueError(tr('Add project classes and configure destination profile.'))
            for profile in model.profiles:
                check_profile(model, catalog, profile)
            from src.model.policy import evaluate, VERSIONS
            if "policy" in model.definitions or len(VERSIONS)>1:
                for issue in evaluate(model, catalog):
                    if issue["severity"] == "error":
                        raise ValueError(issue["message"])
        time = timestamp()
        event = Event(project.generation + 1, revision, action, author, reason, time)
        payload = checksum = None
        if action == "published":
            data = dict(project=project.id, revision=revision, catalog=asdict(catalog),
                        standard=model.encode(), publication=asdict(event))
            payload, checksum = json.dumps(data, ensure_ascii=False), digest(data)
        db.execute("""CREATE TABLE IF NOT EXISTS workflow(
            generation INTEGER PRIMARY KEY, revision TEXT NOT NULL, state TEXT NOT NULL,
            author TEXT NOT NULL, reason TEXT NOT NULL, time TEXT NOT NULL,
            snapshot TEXT, checksum TEXT, UNIQUE(revision,checksum)) STRICT""")
        for op in ("UPDATE", "DELETE"):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS lock_{op} BEFORE {op} ON workflow
                        BEGIN SELECT RAISE(ABORT,'immutable revision'); END""")
        db.execute("INSERT INTO workflow VALUES(?,?,?,?,?,?,?,?)",
                   (*asdict(event).values(), payload, checksum))
        if db.execute("PRAGMA user_version").fetchone()[0] < 7:
            db.execute("PRAGMA user_version=7")
        db.execute("UPDATE project SET modified=?,generation=generation+1", (time,))
        return read_project(db, project.id)


@dataclass(frozen=True)
class Publication:
    project: str
    event: Event
    model: Standard
    catalog: ClassCatalog
    checksum: str
    payload: str = ""


def publication(store, key, revision):
    with connection(store.path(key)) as db:
        read_project(db, key)
        if not any(e.revision == revision and e.state == "published" for e in history(db)):
            raise ProjectError(tr('Select a published revision.'))
        raw, checksum = db.execute(
            "SELECT snapshot,checksum FROM workflow WHERE revision=? AND state='published'",
            (revision,)).fetchone()
    return read_publication(raw, checksum, key, revision)


def read_publication(raw, checksum, key, revision):
    """Decode the same frozen revision from the store or a full native export."""
    data = json.loads(raw)
    if digest(data) != checksum or data["project"] != key or data["revision"] != revision:
        raise ProjectError(tr('Corrupt revision snapshot.'))
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True)
    c = data["catalog"]
    for row in c["classes"] + c["installations"]:
        row["origin"] = Origin(**row["origin"])
        if row.get("change"):
            row["change"] = NameChange(**row["change"])
    catalog = ClassCatalog(tuple(ClassRecord(**r) for r in c["classes"]),
                           tuple(Installation(**r) for r in c["installations"]),
                           tuple(map(tuple, c["parents"])))
    return Publication(key, Event(**data["publication"]), Standard.decode(data["standard"]),
                       catalog, checksum, payload)
