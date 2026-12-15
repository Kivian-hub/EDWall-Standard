"""Project scoped operations. All callers pass through dispatch under one lock."""
from dataclasses import asdict, replace
import json
from threading import RLock

from src.adapters.projects import ProjectError, connection, timestamp
from src.adapters.revisions import ACTIONS, TITLES, events_for, status, transition
from src.model.impact import impact
from src.server.access import Denied
from src.server.download import download


class Conflict(ProjectError):
    pass


def allowed(role, state):
    if role == "reviewer":
        return [s for s in ACTIONS[state] if s in ("returned", "approved")]
    if role == "editor":
        steps = [s for s in ACTIONS[state] if s in ("review", "published")]
        return steps if state in ("review", "approved") else ["edit", *steps]
    return []


def describe(store, key, role):
    project = store.open(key)
    events = events_for(store, project)
    state, rev = status(events, project.generation)
    if role == "reviewer" and state not in ("review", "approved"):
        raise Denied
    return project, events, dict(id=key, role=role, name=project.name, generation=project.generation,
                                state=TITLES[state], revision=rev, actions=allowed(role, state))


def change(model, data, author):
    key = data["attribute"]
    old = model.attributes[key]
    new = replace(old, ru=data["name"].strip(), definition=data["definition"],
                  length=data["length"], example=data["example"])
    if old == new:
        raise ValueError("Нет изменений.")
    if key in model.layers:
        model.override(key, "project", new, data["reason"], author)
    else:
        model.save_attribute(new, key)
    return old, new


def trail(store, key, events):
    rows = [asdict(e) for e in events]
    with connection(store.path(key)) as db:
        if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='server_edits'").fetchone():
            rows.extend(dict(generation=g, revision=r, state="edit", author=a, time=t,
                             reason=why, changes=json.loads(raw))
                        for g, r, a, t, why, raw in db.execute("SELECT * FROM server_edits"))
    return sorted(rows, key=lambda row: row["generation"])


def record(db, generation, revision, user, data, changes):
    db.execute("""CREATE TABLE IF NOT EXISTS server_edits(
        generation INTEGER PRIMARY KEY, revision TEXT NOT NULL, author TEXT NOT NULL,
        time TEXT NOT NULL, reason TEXT NOT NULL, changes TEXT NOT NULL) STRICT""")
    for op in ("UPDATE", "DELETE"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS prevent_edit_{op} BEFORE {op}
                       ON server_edits BEGIN SELECT RAISE(ABORT,'immutable audit'); END""")
    old, new = changes
    details = dict(attribute=data["attribute"], before=asdict(old), after=asdict(new))
    db.execute("INSERT INTO server_edits VALUES(?,?,?,?,?,?)",
               (generation, revision, user, timestamp(), data["reason"], json.dumps(details)))


class Service:
    def __init__(self, office):
        self.office = office
        self.lock = RLock()

    def request(self, token, data):
        with self.lock:
            user, grants = self.office.identify(token)
            store = self.office.store
            op = data["op"]
            if op == "list":
                projects = []
                for key, role in grants.items():
                    try:
                        projects.append(describe(store, key, role)[2])
                    except Denied:
                        continue
                return dict(user=user, projects=projects)
            key = data["project"]
            if key not in grants:
                raise Denied
            project, events, info = describe(store, key, grants[key])
            reviewer = self.office.reviewer(key)
            if op == "version":
                return dict(generation=project.generation)
            if op in ("export", "inventory"):
                if grants[key] == "reviewer":
                    raise Denied
                return download(self.office, key, data)
            if op == "open":
                model = store.read_standard(key)
                catalog = store.read_classes(key)
                return dict(**info, reviewer=reviewer, attributes={
                    k: asdict(a) for k, a in model.attributes.items()},
                    classes=[c.name + " · " + c.role for c in catalog.classes],
                    model=json.loads(model.encode()), catalog=asdict(catalog),
                    events=trail(store, key, events))
            action = "edit" if op == "preview" else op
            if action not in info["actions"]:
                raise Denied
            if data["generation"] != project.generation:
                raise Conflict("Конфликт. Проект изменён. Скопируйте свои правки и обновите данные.")
            if not data["reason"].strip():
                raise ValueError("Укажите основание.")
            if op == "preview":
                old, new = store.read_standard(key), store.read_standard(key)
                change(new, data, user)
                catalog = store.read_classes(key)
                new.validate_classes(catalog)
                return dict(impact=impact(project, catalog, old, new))
            if op == "edit":
                def audit(db, generation):
                    revision = info["revision"]
                    if info["state"] == TITLES["published"]:
                        revision = "R" + str(int(revision[1:]) + 1)
                    record(db, generation, revision, user, data, changes)
                with store.edit_standard(project, audit=audit) as model:
                    changes = change(model, data, user)
            else:
                if op == "review" and not reviewer:
                    raise ValueError("Администратор должен назначить согласующего.")
                transition(store, project, op, user, data["reason"])
            return dict(saved=True)
