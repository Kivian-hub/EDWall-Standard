"""Project scoped operations. All callers pass through dispatch under one lock."""
from src.i18n import tr, labels
from dataclasses import asdict, replace
import json
from threading import RLock

from src.adapters.projects import ProjectError, connection, timestamp
from src.adapters.revisions import ACTIONS, TITLES, events_for, status, transition
from src.model import registers, naming, extensions
from src.model.impact import impact
from src.server import validation
from src.model import policy
from src.server.favourites import favourites
from src.server.access import Denied
from src.server.download import download
from src.server import editor, rdl, catalogue, work, versions
from src.adapters import classes
from src.model.profiles import targets, check_profile
from src.model.standard import UNITS, STATES, KINDS
from src.model.tagging import compare
from src.exchange.proposals import PROPOSAL_PURPOSES, ProposalInbox
from src.exchange.e22 import RECEIPT_VERSION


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
                                state=tr(TITLES[state]), revision=rev, actions=allowed(role, state))


def change(model, data, author):
    key = data["attribute"]
    old = model.attributes[key]
    new = replace(old, ru=data["name"].strip(), definition=data["definition"],
                  length=data["length"], example=data["example"])
    if old == new:
        raise ValueError(tr('No changes.'))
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
    MAX_PROPOSALS = 200

    def __init__(self, office):
        self.office = office
        self.lock = RLock()
        self._proposal_inbox = ProposalInbox()
        self._proposals = []

    def authorize_upload(self, token):
        with self.lock:
            self.office.identify(token)

    def mutate(self, user, project, info, data, store):
        def audit(db, generation):
            rev = info["revision"]
            if info["state"] == tr(TITLES["published"]):
                rev = "R" + str(int(rev[1:]) + 1)
            record(db, generation, rev, user, data, details)
        try:
            with store.edit_standard(project, audit=audit, include_classes=True) as (model, writer):
                db = writer._db
                previous = classes.catalog(db)
                before = editor.snapshot(model, db)
                original = store._standard(db)
                key = editor.command(model, writer, data, user)
                catalog = classes.catalog(db)
                model.validate_classes(catalog)
                model.resolved(catalog)
                available = targets(model, catalog)
                for profile in model.profiles.values():
                    if profile["mappings"].keys() - available.keys():
                        raise ValueError(tr('Remove the export profile mapping first.'))
                diff = editor.differences(before, editor.snapshot(model, db))
                if not diff:
                    raise ValueError(tr('No changes.'))
                details = dict(action=data["action"], diff=diff)
                if data["op"] == "plan":
                    labels = {c.id: c.code + " · " + c.name for c in catalog.classes}
                    result = dict(counts={k: len(v) for k,v in diff.items()},
                                  impact=impact(project, catalog, original, model, previous))
                    if data["action"] == "migrateSchema":
                        result["cells"] = [original.definitions[key]["Schema"] + " → " + model.definitions[key]["Schema"]]
                        result["cells"].extend(r["Target"] + " · " + str(sum(map(len, r["Cells"].values())))
                                               for k, r in model.definitions.items()
                                               if k.startswith("formdata/") and r["Instance"] == key)
                    if data["action"] == "designSchema":
                        result["cells"] = [k for k, row in model.definitions.items()
                                           if row != original.definitions.get(k)]
                    if data["action"] == "register":
                        result["cells"] = sorted(set(registers.consequences(original, previous, data.get("key", "")) +
                                                     registers.consequences(model, catalog, key)) - {""})
                    if data["action"] == "class" and data.get("key") and "parents" in diff:
                        result["cells"] = editor.branch_changes(model, previous, catalog, key, labels)
                    if data["action"] == "range":
                        result["cells"] = []
                        for obj in data["objects"].split(","):
                            for attr in data["columns"].split(","):
                                cell = "/".join((obj, attr, data["stage"]))
                                old = original.requirements.get(cell, {})
                                message = tr("Protected") if old.get("local") or "rdl" in old else (
                                    tr("will change") if cell in diff["requirements"] else tr("no change"))
                                result["cells"].append(" · ".join((labels[obj],model.attributes[attr].code,message)))
                    if data["action"] == "requirement":
                        result["cells"] = [
                            labels[obj] + " · " + (tr('will change') if "/".join((obj,data["attr"],data["stage"]))
                                                    in diff.get("requirements", {}) else tr('no change'))
                            for obj in data["obj"].split(",")]
                    raise Preview
        except Preview:
            return result
        return dict(saved=True, key=key)

    def _projects(self, user, grants, assigned):
        store, db = self.office.store, self.office.db
        projects = []
        for key, role in grants.items():
            try:
                project, _, item = describe(store, key, role)
                item["sample"] = (project.code == "DEMO-01" and
                                  project.name == "North Sea Separator Unit" and
                                  project.description == "Synthetic offshore processing unit standard")
                lock = work.status(self.office, key)
                if lock or assigned:
                    if lock and lock["owner"]==user and role=="editor":
                        item["generation"] = lock["generation"]
                        item["actions"] = ["edit"]
                    elif lock:
                        item["actions"] = []
                    elif "edit" in item["actions"]:
                        item["actions"].remove("edit")
                if versions.retired(db, key):
                    item["actions"] = []
                    item["retired"] = True
                projects.append(item)
            except Denied:
                continue
        return projects

    def _collaboration(self, token, user, key, role, data):
        store, db, op = self.office.store, self.office.db, data["op"]
        from src.server import extras
        describe(store, key, role)
        if op == "totals":
            return extras.totals(self.office, key)
        if op == "attachments":
            return extras.list_attachments(self.office, key)
        if op == "attachment":
            return extras.read_attachment(self.office, key, data.get("id", ""))
        if op == "jobs":
            return extras.list_jobs(self.office, key)
        if role != "editor" or versions.retired(db, key):
            raise Denied
        lock = work.status(self.office, key)
        active = lock and lock["owner"] == user and role == "editor"
        if lock and not active:
            raise Denied
        if op == "attach":
            return extras.add_attachment(self.office, key, user, data)
        if op == "detach":
            return extras.remove_attachment(self.office, key, data.get("id", ""))
        return extras.start_job(self, token, key, user, data)

    def request(self, token, data):
        with self.lock:
            user, grants = self.office.identify(token)
            store = self.office.store
            op = data["op"]
            db = self.office.db
            # Read the assigned role once per locked request. The fallback role
            # must reflect the effective grants after permission rules run.
            assigned = catalogue.capacity(db, user)
            grants, profiles = catalogue.resolve(db, user, grants, assigned)
            role_name = catalogue.role_for(assigned, grants)
            if getattr(self.office, "desktop", False):
                profiles.update(k for k, role in grants.items() if role == "editor")
            admin = role_name == "Administrator"
            create = role_name in ("Creator","Administrator")
            if op in ("access","permission","placePermission","team","removeTeam","join","leave"):
                return catalogue.admin(db,user,data,self.office)
            if op in ("catalogue","link","move","unlink","folder","renameFolder","removeFolder"):
                visible = {k for k,r in grants.items() if r!="reviewer"}
                return catalogue.catalogue(self.office,user,visible,role_name,data)
            if op == "proposalSubmit":
                return self._submit_proposal(db, user, grants, admin, data)
            if op == "proposalsList":
                return self._list_proposals(grants, admin, data)
            readable = create or bool({"editor","reader"}.intersection(grants.values()))
            if op == "list":
                projects = self._projects(user, grants, assigned)
                return dict(user=user, projects=projects, create=create, capacity=role_name,
                            reference=rdl.REFERENCE if readable and rdl.LIBRARY.is_file() else None,
                            teaching=getattr(self.office, "teaching", False))
            if op in ("ismPreview","ismApply"):
                from src.exchange.ism import merge
                mode, key = data["mode"], data.get("project","")
                if not readable or mode not in ("new","active","copy"):
                    raise Denied
                if op=="ismApply" and mode!="active" and not create:
                    raise Denied
                if mode!="new" and grants.get(key) not in ("editor","reader"):
                    raise Denied
                lock = work.status(self.office,key) if mode!="new" else None
                active = lock and lock["owner"]==user and grants[key]=="editor"
                if mode == "active" and versions.retired(db, key):
                    raise Denied
                if mode=="active" and (not active or lock["started"]!=data.get("started")
                                       or store.open(key).generation!=lock["base"]):
                    raise Denied
                save = mode=="active" and op=="ismApply"
                with work.session(self.office,key,user,active,"apply" if save else op) as stage:
                    if mode!="new" and stage.open(key).generation!=data["generation"]:
                        raise Conflict(tr('Version changed. Preview again.'))
                    base = {} if mode=="new" else stage.read_standard(key).definitions.get("ism",{})
                    tables, report = merge(data["files"],base,json.loads(data.get("decisions","{}")))
                    from src.model.profiles import digest
                    report["fingerprint"] = digest([report["fingerprint"],user,mode,key,
                                                     data.get("generation"),data.get("started")])
                    from src.adapters.intrinsic import resolve
                    if op=="ismPreview":
                        if not report["errors"]:
                            from tempfile import TemporaryDirectory
                            from src.adapters.projects import ProjectStore
                            with TemporaryDirectory(dir=self.office.root) as folder:
                                trial = ProjectStore(folder)
                                if mode == "new":
                                    item = trial.create("Preview")
                                else:
                                    trial.path(key).write_bytes(stage.path(key).read_bytes())
                                    item = trial.open(key)
                                try:
                                    with trial.edit_standard(item, include_classes=True) as (model, writer):
                                        resolve(model, writer, tables, user)
                                except ValueError as exc:
                                    report["errors"].append(str(exc))
                        return report
                    if report["errors"]:
                        raise ValueError(report["errors"][0])
                    if report["fingerprint"]!=data["fingerprint"]:
                        raise Conflict(tr('Queue or base changed. Preview again.'))
                    if not save:
                        source = (stage,key) if mode=="copy" else None
                        return editor.create(self.office,user,dict(name=data["name"],code=""),definitions=tables,
                                             source=source)
                    project, _, info = describe(stage,key,grants[key])
                    if "edit" not in info["actions"]:
                        raise Denied
                    if base==tables:
                        raise ValueError(tr('No changes.'))
                    def audit(db, generation):
                        rev = info["revision"]
                        if info["state"]==tr(TITLES["published"]):
                            rev = "R"+str(int(rev[1:])+1)
                        record(db,generation,rev,user,{"reason":"Excel / CSV import"},
                               dict(action="ism",counts=report["counts"],fingerprint=report["fingerprint"]))
                    with stage.edit_standard(project,audit=audit,include_classes=True) as (model, writer):
                        resolve(model, writer, tables, user)
                    return dict(id=key)
            if op in ("viewFile", "copyFile", "convertFile"):
                from src.exchange.viewer import read_upload, inspect_package
                from src.model.profiles import digest
                if not readable or (op == "copyFile" and not create):
                    raise Denied
                rows = read_upload(data["files"], self.office.root)
                if op == "viewFile":
                    return inspect_package(rows)
                if data["fingerprint"] != digest(rows):
                    raise Conflict(tr('Contents changed. Reopen the files.'))
                if op == "convertFile":
                    from src.server.download import encode
                    head = rows["Manifest"][0]
                    if (head["profile"],head["schema_version"],head["profile_version"]) not in (
                            ("Synapse","1.0.0","1"),("Synapse","2.0.0","2"),("EDWall-3D","1.1.0","1")):
                        raise ValueError(tr("Select a Synapse or EDWall-3D package."))
                    return encode(self.office, rows, data["format"])
                return editor.create(self.office, user, data, package=rows)
            if op == "demo":
                if not readable or not create:
                    raise Denied
                from tempfile import TemporaryDirectory
                from src.adapters.projects import ProjectStore
                from src.demo import sample_plant
                with TemporaryDirectory(dir=self.office.root) as tmp:
                    stage = ProjectStore(tmp)
                    created = sample_plant(stage)
                    dest = store.path(created.id)
                    self.office.install_project(stage.path(created.id), dest)
                    try:
                        grants_rows = [(created.id, user, "editor")]
                        if getattr(self.office, "teaching", False):
                            grants_rows += [(created.id, role, role) for role in ("reviewer", "reader")]
                        with self.office.db as gdb:
                            gdb.executemany("INSERT INTO grants VALUES(?,?,?)", grants_rows)
                    except Exception:
                        dest.unlink(missing_ok=True)
                        raise
                return dict(id=created.id)
            if op in ("create", "library", "card"):
                if not readable or (op == "create" and not create):
                    raise Denied
                if op == "create" and data.get("edition") and grants.get(data.get("project")) != "editor":
                    raise Denied
                if op == "create" and data.get("edition") and versions.retired(db, data["project"]):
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
                    raise ValueError(tr('Check local library installation for CFIHOS.'))
                stamp = rdl.LIBRARY.stat().st_mtime_ns
                if op == "version":
                    return dict(generation=stamp//1000)
                data_model, data_catalog = rdl.reference(stamp)
                return dict(id=key, reference=True, role="reader", actions=[], events=[],
                            name="CFIHOS Extended", revision=rdl.VERSION, state=tr('Reference'),
                            generation=stamp//1000, model=data_model, attributes=data_model["attributes"],
                            catalog=data_catalog, kinds=labels(KINDS), states=labels(STATES), units=UNITS)
            if key not in grants:
                raise Denied
            if op in ("totals", "attachments", "attachment", "attach", "detach", "jobs", "jobStart"):
                return self._collaboration(token, user, key, grants[key], data)
            lock = work.status(self.office,key)
            active = lock and lock["owner"]==user and grants[key]=="editor"
            if op in ("tagRelease", "retireStandard"):
                if grants[key] != "editor":
                    raise Denied
                return versions.change(self.office, key, user, data, admin)
            if op in ("composition", "composePreview", "composeSave", "composeCopy"):
                from src.server import composition
                if grants[key] == "reviewer":
                    raise Denied
                if op == "composition":
                    return dict(items=composition.options(self.office, grants, key))
                if op == "composeCopy" and not create:
                    raise Denied
                if op == "composeSave" and (not active or versions.retired(db, key)):
                    raise Denied
                if active and (lock["started"] != data.get("started") or store.open(key).generation != lock["base"]):
                    raise Conflict(tr("Change set base changed. Complete check-in or save separately."))
                with work.session(self.office, key, user, active, op) as stage:
                    p, _, info = describe(stage, key, grants[key])
                    if p.generation != data["generation"]:
                        raise Conflict(tr("Version changed. Preview again."))
                    if op == "composePreview":
                        return composition.build(self.office, stage, grants, p, data, user)
                    if not data["reason"].strip():
                        raise ValueError(tr("Enter a reason."))
                    merged, result = composition.build(self.office, stage, grants, p, data, user)
                    if op == "composeCopy":
                        return editor.create(self.office, user, dict(data,code=""), composed=merged)
                    def audit(conn, generation):
                        rev = info["revision"]
                        if info["state"] == tr(TITLES["published"]):
                            rev = "R" + str(int(rev[1:])+1)
                        record(conn, generation, rev, user, data, dict(action="composition", **result))
                    with stage.edit_standard(p, audit=audit, include_classes=True) as (model, writer):
                        before = editor.snapshot(model, writer._db)
                        composition.apply(model, writer, merged, user, data["reason"])
                        if before == editor.snapshot(model, writer._db):
                            raise ValueError(tr("No changes."))
                    return dict(id=key)
            if versions.retired(db, key) and op not in (
                    "open", "unitConversion", "relationships", "historyPage", "matrixReport", "selectionReport", "version", "compareFiles", "archive", "editions", "validate", "compare",
                    "inspect", "nameTest", "preflight", "export", "inventory"):
                raise Denied
            if op in ("take","undo","redo","discard","recover","accept","saveWork"):
                if op=="recover":
                    if not admin:
                        raise Denied
                elif "edit" not in describe(store,key,grants[key])[2]["actions"]:
                    raise Denied
                return work.checkout(self.office,key,user,op,data,lock,admin)
            if lock and store.open(key).generation!=lock["base"] and op in ("apply","plan","preview","edit"):
                raise Conflict(tr('Change set base changed. Complete check-in or save separately.'))
            if op in ("apply","plan","preview","edit"):
                if (lock and not active) or (not lock and assigned):
                    raise Denied
                if (data.get("action")=="profile" or data.get("group")=="profiles") and key not in profiles:
                    raise Denied
            if lock and op in ("review","returned","approved","published"):
                raise Denied
            with work.session(self.office,key,user,active,op) as store:
                return self.project_request(store, user, grants, key, data, lock, active, key in profiles, assigned)

    def project_request(self, store, user, grants, key, data, lock, active, profile, assigned):
        db, op = self.office.db, data["op"]
        project, events, info = describe(store,key,grants[key])
        info.update(lock=lock, profile=profile, take="edit" in info["actions"])
        if lock or assigned and info["take"]:
            info["actions"] = ["edit"] if active else ([] if lock else [
                a for a in info["actions"] if a!="edit"])
        stopped = versions.retired(db, key)
        if stopped:
            info.update(actions=[], take=False)
        if op == "historyPage":
            if project.generation != data["generation"]:
                raise Conflict(tr("Project changed. Refresh before comparing."))
            return versions.page(db, project, assigned == "Administrator",
                                 trail(store, key, events), int(data["before"]), int(data["remaining"]))[0]
        if op == "archive":
            if grants[key] == "reviewer":
                raise Denied
            return versions.archive(self.office, store, key, user,
                                    assigned == "Administrator", data)
        reviewer = self.office.reviewer(key)
        if op == "version":
            return dict(generation=lock["generation"] if active else project.generation,
                        lock=lock, role=grants[key], profile=profile, retired=stopped)
        if op == "compareFiles":
            from src.server.comparison import compare as compare_files
            if grants[key] == "reviewer":
                raise Denied
            if data["generation"] != project.generation:
                raise Conflict(tr("Project changed. Refresh before comparing."))
            return compare_files(self.office, store, project, data)
        if op == "editions":
            if data["generation"] != project.generation:
                raise Conflict(tr('Project changed. Refresh before comparing.'))
            return editor.compare_editions(store, key, data["edition"], data.get("against", ""))
        if op == "matrixReport":
            if grants[key] == "reviewer":
                raise Denied
            if project.generation != data["generation"] or (lock["started"] if active else "") != data.get("started",""):
                raise Conflict(tr("Project changed. Refresh before comparing."))
            from src.server.selection import matrix
            return matrix(store, key, data, self.office.root)
        if op == "selectionReport":
            if grants[key] == "reviewer":
                raise Denied
            from src.server.selection import report
            return report(self.office, user, key, data)
        if op in ("export", "inventory"):
            if grants[key] == "reviewer":
                raise Denied
            return download(self.office, key, data)
        if op == "suggest" and "edit" in info["actions"]:
            return dict(items=rdl.proposals(store.read_standard(key)))
        if op in ("diagnose","preflight"):
            if data["generation"] != project.generation:
                raise Conflict(tr('Model changed. Validate again.'))
            if op == "preflight":
                from src.exchange.synapse import blockers, limitations
                from src.exchange.extended import project as extended_rows
                from src.exchange.contract import specification, EXTENDED, VERSION
                model, cat = store.read_standard(key), store.read_classes(key)
                version = data.get("schemaVersion", VERSION)
                specification(version)
                issues = blockers(model, cat, version)
                if not issues and version == EXTENDED:
                    issues = limitations(extended_rows(model, cat, model.profiles["Synapse"]["limit"]), cat)
                return dict(issues=issues)
            return validation.run(db, project, store.read_standard(key), store.read_classes(key),
                                  user, active, record=grants[key] != "reader")
        if op == "unitConversion":
            from src.server.conversion import preview
            return preview(data)
        if op == "relationships":
            from src.server.relationships import query
            if (data["generation"] != project.generation or data["revision"] != info["revision"]
                    or data.get("started", "") != (lock["started"] if active else "")):
                raise Conflict(tr("Project changed. Refresh before comparing."))
            return query(store.read_standard(key), store.read_classes(key), key,
                         info["revision"], status(events, project.generation)[0], data)
        if op in ("open", "inspect", "validate", "compare", "maturity", "nameTest"):
            model = store.read_standard(key)
            catalog = store.read_classes(key)
            if op in ("maturity", "nameTest"):
                if data["generation"] != project.generation:
                    raise Conflict(tr("Model changed. Validate again."))
                if op == "nameTest":
                    return naming.inspect(model, catalog, data["obj"], data["key"],
                                          json.loads(data["values"]), data.get("sample"))
                return registers.evaluate(model, data["obj"], data["value"], catalog)
            if op == "validate":
                if not model.profiles or not catalog.classes:
                    raise ValueError(tr('Add classes and an export profile.'))
                for destination in model.profiles:
                    check_profile(model, catalog, destination)
                return dict(ok=True)
            if op == "compare":
                return dict(changes=compare(model.rule_history[data["rule"]][int(data["index"])]["value"],
                                            model.snapshot(data["rule"])))
            if op == "inspect":
                rule = data.get("rule")
                if data.get("order"):
                    rule = model.save_rule(tr('Preview'), data["order"].split(","))
                elif not rule:
                    entries, _ = model.effective_masks(catalog, data["obj"])
                    if len(entries) > 1:
                        raise ValueError(tr('Select a mask to test.'))
                    rule = entries[0]["rule"] if entries else None
                mask = model.calculate(catalog, data["obj"], rule)
                return dict(expression=mask.expression, example=mask.example,
                            verdict=mask.inspect(data.get("sample", mask.example)))
            with db:
                db.execute("""INSERT INTO visits VALUES(?,?,1,?) ON CONFLICT(name,project)
                              DO UPDATE SET visits=visits+1,last=excluded.last""", (user,key,timestamp()))
            admin = assigned == "Administrator"
            history = trail(store, key, events)
            page_data, info["operations"] = versions.page(db, project, admin, history)
            info["versions"] = versions.details(self.office, project, user, grants[key], admin,
                                                lock, history, page_data)
            if grants[key] == "reviewer":
                info["versions"]["archives"] = []
            return dict(**info, reviewer=reviewer, code=project.code, description=project.description,
                validation=validation.previous(db,project,model,catalog,user if active else None), policy=policy.settings(model),
                validationHistory=validation.history(db, project, user),
                configurations=extensions.validate(model,catalog), naming=naming.assignments(model, catalog),
                registers=registers.index(model, {c.id:c.role for c in catalog.classes}),
                units=UNITS, kinds=labels(KINDS), states=labels(STATES), targets=targets(model, catalog), attributes={
                k: asdict(a) for k, a in model.attributes.items()},
                classes=[c.name + " · " + c.role for c in catalog.classes],
                model=json.loads(model.encode()), catalog=asdict(catalog),
                events=history)
        action = "edit" if op in ("preview", "plan", "apply") else op
        if action not in info["actions"]:
            raise Denied
        if data["generation"] != project.generation:
            raise Conflict(tr('Conflict. Project changed. Copy your edits and refresh.'))
        if not data["reason"].strip():
            raise ValueError(tr('Enter a reason.'))
        if op in ("plan", "apply"):
            return self.mutate(user, project, info, data, store)
        if op == "preview":
            old, new = store.read_standard(key), store.read_standard(key)
            change(new, data, user)
            catalog = store.read_classes(key)
            new.validate_classes(catalog)
            return dict(impact=impact(project, catalog, old, new))
        if op == "edit":
            def audit(db, generation):
                revision = info["revision"]
                if info["state"] == tr(TITLES["published"]):
                    revision = "R" + str(int(revision[1:]) + 1)
                record(db, generation, revision, user, data, changes)
            with store.edit_standard(project, audit=audit) as model:
                changes = change(model, data, user)
        else:
            if op == "review" and not reviewer:
                raise ValueError(tr('An administrator must assign a reviewer.'))
            transition(store, project, op, user, data["reason"])
        return dict(saved=True)

    def _submit_proposal(self, db, user, grants, admin, data):
        key = data.get("project")
        if key:
            if not admin and grants.get(key) != "editor":
                raise Denied
            if versions.retired(db, key):
                raise Denied
        elif not admin and "editor" not in grants.values():
            raise Denied

        purpose = data.get("purpose")
        raw_manifest = data.get("manifest")
        files = data.get("files")

        if isinstance(raw_manifest, (bytes, bytearray)) and isinstance(files, dict):
            if len(self._proposals) >= self.MAX_PROPOSALS:
                raise ValueError(tr("Proposal inbox limit reached."))
            result = self._proposal_inbox.accept(
                raw_manifest, files, project_id=key or "", training=bool(data.get("training", False))
            )
            receipt = dict(result["receipt"])
            if result["accepted"]:
                self._proposals.append(receipt)
            return receipt

        if purpose not in PROPOSAL_PURPOSES:
            raise ValueError(tr("Unsupported proposal purpose: {0}").format(repr(purpose)))

        if isinstance(raw_manifest, str):
            try:
                manifest = json.loads(raw_manifest)
            except json.JSONDecodeError as exc:
                raise ValueError(tr("Invalid proposal manifest JSON.")) from exc
        elif raw_manifest is None:
            manifest = {}
        elif isinstance(raw_manifest, dict):
            manifest = raw_manifest
        else:
            raise ValueError(tr("Invalid proposal manifest."))
        if not isinstance(manifest, dict):
            raise ValueError(tr("Invalid proposal manifest."))

        payload = {}
        if isinstance(files, str):
            try:
                files = json.loads(files)
            except json.JSONDecodeError as exc:
                raise ValueError(tr("Invalid proposal files JSON.")) from exc
        if isinstance(files, dict) and "data/payload.json" in files:
            raw_payload = files["data/payload.json"]
            if isinstance(raw_payload, (bytes, bytearray)):
                raw_payload = raw_payload.decode("utf-8")
            if isinstance(raw_payload, str):
                try:
                    parsed = json.loads(raw_payload)
                except json.JSONDecodeError as exc:
                    raise ValueError(tr("Invalid proposal payload JSON.")) from exc
                if isinstance(parsed, dict):
                    payload = parsed
            elif isinstance(raw_payload, dict):
                payload = raw_payload

        if len(self._proposals) >= self.MAX_PROPOSALS:
            raise ValueError(tr("Proposal inbox limit reached."))

        changes = data.get("changes")
        if changes is None:
            changes = payload.get("changes")
        if changes is None:
            changes = manifest.get("changes")
        change_count = data.get("changeCount")
        if change_count is None:
            change_count = len(changes) if isinstance(changes, (list, tuple)) else 0
        elif not isinstance(change_count, int) or isinstance(change_count, bool) or change_count < 0:
            raise ValueError(tr("Invalid proposal changeCount."))

        subject_id = data.get("subjectId") or payload.get("subjectId") or manifest.get("subjectId")
        actor_id = data.get("actorId") or payload.get("actorId") or manifest.get("actorId") or user

        receipt = {
            "receiptVersion": RECEIPT_VERSION,
            "status": "received_for_review",
            "purpose": purpose,
            "subjectId": subject_id,
            "actorId": actor_id,
            "changeCount": change_count,
        }
        if key:
            receipt["projectId"] = key
        self._proposals.append(receipt)
        return dict(receipt)

    def _list_proposals(self, grants, admin, data):
        key = data.get("project")
        if key:
            if not admin and key not in grants:
                raise Denied
            items = [dict(p) for p in self._proposals if p.get("projectId") == key]
        elif admin:
            items = [dict(p) for p in self._proposals]
        else:
            items = [dict(p) for p in self._proposals if not p.get("projectId") or p.get("projectId") in grants]
        return {"proposals": items, "count": len(items)}
