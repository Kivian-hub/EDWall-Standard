"""Project scoped operations. All callers pass through dispatch under one lock."""
from dataclasses import asdict, replace
import json
from threading import RLock

from src.adapters.projects import ProjectError, connection, timestamp
from src.adapters.revisions import ACTIONS, TITLES, events_for, status, transition
from src.model.impact import impact
from src.model.diagnostics import diagnose
from src.server.favourites import favourites
from src.server.access import Denied
from src.server.download import download
from src.server import editor, rdl
from src.adapters import classes
from src.model.profiles import targets, check_profile
from src.model.standard import UNITS, STATES, KINDS
from src.model.tagging import compare


class Preview(Exception):
    pass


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
    if isinstance(changes, dict):
        details = changes
    else:
        old, new = changes
        details = dict(attribute=data["attribute"], before=asdict(old), after=asdict(new))
    db.execute("INSERT INTO server_edits VALUES(?,?,?,?,?,?)",
               (generation, revision, user, timestamp(), data["reason"], json.dumps(details)))


class Service:
    def __init__(self, office):
        self.office = office
        self.lock = RLock()

    def mutate(self, user, project, info, data):
        store = self.office.store
        def audit(db, generation):
            rev = info["revision"]
            if info["state"] == TITLES["published"]:
                rev = "R" + str(int(rev[1:]) + 1)
            record(db, generation, rev, user, data, details)
        try:
            with store.edit_standard(project, audit=audit, include_classes=True) as (model, writer):
                db = writer._db
                before = editor.snapshot(model, db)
                original = store._standard(db)
                key = editor.command(model, writer, data, user)
                catalog = classes.catalog(db)
                model.validate_classes(catalog)
                model.resolved(catalog)
                available = targets(model, catalog)
                for profile in model.profiles.values():
                    if profile["mappings"].keys() - available.keys():
                        raise ValueError("Сначала снимите сопоставление в профиле выгрузки.")
                diff = editor.differences(before, editor.snapshot(model, db))
                if not diff:
                    raise ValueError("Нет изменений.")
                details = dict(action=data["action"], diff=diff)
                if data["op"] == "plan":
                    labels = {c.id: c.code + " · " + c.name for c in catalog.classes}
                    result = dict(counts={k: len(v) for k,v in diff.items()},
                                  impact=impact(project, catalog, original, model))
                    if data["action"] == "requirement":
                        result["cells"] = [
                            labels[obj] + " · " + ("изменится" if "/".join((obj,data["attr"],data["stage"]))
                                                    in diff.get("requirements", {}) else "без изменения")
                            for obj in data["obj"].split(",")]
                    raise Preview
        except Preview:
            return result
        return dict(saved=True, key=key)

    def request(self, token, data):
        with self.lock:
            user, grants = self.office.identify(token)
            store = self.office.store
            op = data["op"]
            readable = bool({"editor","reader"}.intersection(grants.values()))
            if op == "list":
                projects = []
                for key, role in grants.items():
                    try:
                        projects.append(describe(store, key, role)[2])
                    except Denied:
                        continue
                return dict(user=user, projects=projects, create="editor" in grants.values(),
                            reference=rdl.REFERENCE if readable and rdl.LIBRARY.is_file() else None,
                            teaching=getattr(self.office, "teaching", False))
            if op in ("viewFile", "copyFile"):
                from src.exchange.viewer import read_upload, inspect_package
                from src.model.profiles import digest
                if not readable or (op == "copyFile" and "editor" not in grants.values()):
                    raise Denied
                rows = read_upload(data["files"], self.office.root)
                if op == "viewFile":
                    return inspect_package(rows)
                if data["fingerprint"] != digest(rows):
                    raise Conflict("Содержимое изменилось. Откройте файлы повторно.")
                return editor.create(self.office, user, data, package=rows)
            if op in ("create", "library", "card"):
                if "editor" not in grants.values() and (op == "create" or "reader" not in grants.values()):
                    raise Denied
                if op == "create" and data.get("edition") and grants.get(data.get("project")) != "editor":
                    raise Denied
                return editor.create(self.office, user, data) if op == "create" else rdl.browse(data)
            key = data["project"]
            if op == "favourites":
                if key == rdl.REFERENCE:
                    if not readable or not rdl.LIBRARY.is_file():
                        raise Denied
                elif key in grants:
                    describe(store, key, grants[key])
                else:
                    raise Denied
                return favourites(self.office.db, user, key, data)
            if key == rdl.REFERENCE:
                if not readable or op not in ("version","open"):
                    raise Denied
                if not rdl.LIBRARY.is_file():
                    raise ValueError("Проверьте установку локальной библиотеки CFIHOS.")
                stamp = rdl.LIBRARY.stat().st_mtime_ns
                if op == "version":
                    return dict(generation=stamp//1000)
                data_model, data_catalog = rdl.reference(stamp)
                return dict(id=key, reference=True, role="reader", actions=[], events=[],
                            name="CFIHOS Extended", revision=rdl.VERSION, state="Эталон",
                            generation=stamp//1000, model=data_model, attributes=data_model["attributes"],
                            catalog=data_catalog, kinds=KINDS, states=STATES, units=UNITS)
            if key not in grants:
                raise Denied
            project, events, info = describe(store, key, grants[key])
            reviewer = self.office.reviewer(key)
            if op == "version":
                return dict(generation=project.generation)
            if op == "editions":
                if data["generation"] != project.generation:
                    raise Conflict("Проект изменён. Обновите данные перед сравнением.")
                return editor.compare_editions(store, key, data["edition"], data.get("against", ""))
            if op in ("export", "inventory"):
                if grants[key] == "reviewer":
                    raise Denied
                return download(self.office, key, data)
            if op == "suggest" and "edit" in info["actions"]:
                return dict(items=rdl.proposals(store.read_standard(key)))
            if op == "diagnose":
                if data["generation"] != project.generation:
                    raise Conflict("Модель изменилась. Повторите проверку.")
                return dict(issues=diagnose(store.read_standard(key), store.read_classes(key)))
            if op in ("open", "inspect", "validate", "compare"):
                model = store.read_standard(key)
                catalog = store.read_classes(key)
                if op == "validate":
                    if not model.profiles or not catalog.classes:
                        raise ValueError("Добавьте классы и профиль выгрузки.")
                    for destination in model.profiles:
                        check_profile(model, catalog, destination)
                    return dict(ok=True)
                if op == "compare":
                    return dict(changes=compare(model.rule_history[data["rule"]][int(data["index"])]["value"],
                                                model.snapshot(data["rule"])))
                if op == "inspect":
                    rule = data.get("rule") or model.effective(catalog, data["obj"])[0]
                    if data.get("order"):
                        rule = model.save_rule("Предпросмотр", data["order"].split(","))
                    mask = model.calculate(catalog, data["obj"], rule)
                    return dict(expression=mask.expression, example=mask.example,
                                verdict=mask.inspect(data.get("sample", mask.example)))
                return dict(**info, reviewer=reviewer, code=project.code, description=project.description,
                    units=UNITS, kinds=KINDS, states=STATES, targets=targets(model, catalog), attributes={
                    k: asdict(a) for k, a in model.attributes.items()},
                    classes=[c.name + " · " + c.role for c in catalog.classes],
                    model=json.loads(model.encode()), catalog=asdict(catalog),
                    events=trail(store, key, events))
            action = "edit" if op in ("preview", "plan", "apply") else op
            if action not in info["actions"]:
                raise Denied
            if data["generation"] != project.generation:
                raise Conflict("Конфликт. Проект изменён. Скопируйте свои правки и обновите данные.")
            if not data["reason"].strip():
                raise ValueError("Укажите основание.")
            if op in ("plan", "apply"):
                return self.mutate(user, project, info, data)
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
