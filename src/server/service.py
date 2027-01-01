"""Project scoped operations. All callers pass through dispatch under one lock."""
from src.i18n import tr, labels
from dataclasses import asdict, replace
import json
from hashlib import sha256
from threading import RLock

from src.adapters.projects import ProjectError, connection, timestamp
from src.adapters.revisions import ACTIONS, TITLES, events_for, status, transition
from src.model import registers, naming, extensions
from src.model.impact import impact
from src.server import retries
from src.server.retries import Conflict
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


def publication_rules(tables):
    """Project a validated publication into the compact Hub format."""
    attributes = {row["id"]: row["name"] for row in tables["Attributes"]}
    return {
        "publication": tables["Manifest"][0]["package_id"],
        "classes": [{key: row[key] for key in ("id", "code", "name")} for row in tables["Classes"]],
        "masks": [dict(classId=row["class_id"], expression=row["expression"],
                       case_sensitive=row["case_sensitive"])
                  for row in tables["ClassRules"] if not row.get("limitation") and row.get("expression")],
        "required": [dict(classId=row["class_id"], id=row["attribute_id"],
                          name=attributes.get(row["attribute_id"], row["attribute_id"]), stage=row["stage_id"])
                     for row in tables["Requirements"] if row["state"] == "required"],
    }


def allowed(role, state):
    if role == "reviewer":
        return [s for s in ACTIONS[state] if s in ("returned", "approved")]
    if role == "editor":
        steps = [s for s in ACTIONS[state] if s in ("review", "published")]
        return steps if state in ("review", "approved") else ["edit", *steps]
    return []


def describe(store, key, role, user=None):
    project = store.open(key)
    events = events_for(store, project)
    state, rev = status(events, project.generation)
    if role == "reviewer" and state not in ("review", "approved"):
        raise Denied
    # A role change cannot turn the submitter into their own approver.
    actions = allowed(role, state)
    if role == "reviewer" and state == "review" and events[-1].author == user:
        actions.remove("approved")
    return project, events, dict(id=key, role=role, name=project.name, generation=project.generation,
                                state=tr(TITLES[state]), revision=rev, actions=actions)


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

    def __init__(self, office, *, run_jobs_inline=False):
        self.office = office
        self.lock = RLock()
        self.run_jobs_inline = run_jobs_inline
        self.project_peer = None
        self.link_rules = None

    def link_sources(self, key):
        peer = self.project_peer
        if not peer or peer.config["standard"] != key:
            return None
        sources = {"connection":dict(peer.status(),project=peer.config["project"])}
        for module in ("3D","Audit","Handover"):
            item = peer.received(module)
            if item:
                sources[module] = item
        if self.link_rules:
            sources["Standard"] = dict(data=self.link_rules)
        return sources

    def hub_publication(self, peer):
        """Publish only immutable revisions of the administrator-selected project."""
        from base64 import b64encode
        from src.exchange.contract import EDWALL, EDWALL_PROFILE
        self.project_peer = peer
        from src.exchange.package import package
        from src.server.download import encode
        key = peer.config["standard"]
        previous = None

        def send():
            nonlocal previous
            with self.lock:
                if versions.retired(self.office.db,key):
                    return
                project = self.office.store.open(key)
                events = events_for(self.office.store,project)
                last = next((e for e in reversed(events) if e.state == "published"),None)
                if not last or previous == (last.generation,last.revision):
                    return
                stamp = json.dumps([key,last.generation,last.revision])
                tables = package(self.office.store, key, last.revision, EDWALL_PROFILE, EDWALL)
                rules = publication_rules(tables)
                self.link_rules = dict(revision=last.revision,rules=rules)
                if peer.queued_revision() == stamp:
                    previous = (last.generation,last.revision)
                    return
                # The package above is already validated and immutable. Export those
                # exact rows instead of reopening and assembling the publication.
                raw = encode(self.office, tables, "XLSX")
                peer.queue(dict(revision=last.revision,rules=rules,workbook=b64encode(raw).decode(),
                                sha256=sha256(raw).hexdigest()),stamp)
                previous = (last.generation,last.revision)
        return send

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

    def _decisions(self, store, key, user, events, item):
        if getattr(self.office, "desktop", False) or getattr(self.office, "teaching", False):
            return
        if not {"approved", "published"}.intersection(item["actions"]):
            return
        participants = {row["author"] for row in trail(store, key, events)
                        if row["revision"] == item["revision"] and row["state"] in ("edit", "review", "approved")}
        if user in participants:
            item["actions"] = [a for a in item["actions"] if a not in ("approved", "published")]

    def _projects(self, user, grants, assigned):
        store, db = self.office.store, self.office.db
        projects = []
        for key, role in grants.items():
            try:
                project, events, item = describe(store, key, role, user)
                self._decisions(store, key, user, events, item)
            except Denied:
                continue
            item["sample"] = (project.code == "DEMO-01" and
                              project.name == "North Sea Separator Unit" and
                              project.description == "Synthetic offshore processing unit standard")
            projects.append(item)

        states = work.listing(db, [item["id"] for item in projects])
        for item in projects:
            lock, retired = states[item["id"]]
            if lock:
                owns = lock["owner"] == user and grants[item["id"]] == "editor"
                if owns:
                    item["generation"] = lock["generation"]
                item["actions"] = ["edit"] if owns else []
            elif assigned and "edit" in item["actions"]:
                item["actions"].remove("edit")
            if retired:
                item["actions"] = []
                item["retired"] = True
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

    def _create(self, user, grants, request, **options):
        db = self.office.db
        attempt = retries.start(db, user, request)
        if attempt and attempt.previous:
            key = attempt.previous["id"]
            if grants.get(key) != "editor" or versions.retired(db, key):
                raise Denied
            self.office.store.open(key)
            return attempt.previous
        return editor.create(self.office, user, request, attempt=attempt, **options)

    def _import_definitions(self, user, grants, data, readable, create):
        """Preview or apply a definition set inside the caller's locked request."""
        store, db, op = self.office.store, self.office.db, data["op"]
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
                    from shutil import copyfile
                    from src.adapters.projects import ProjectStore
                    with TemporaryDirectory(dir=self.office.root) as folder:
                        trial = ProjectStore(folder)
                        if mode == "new":
                            item = trial.create("Preview")
                        else:
                            copyfile(stage.path(key), trial.path(key))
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
                return self._create(user, grants, data, definitions=tables, source=source)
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

    def _uploaded_package(self, user, grants, data, readable, create):
        op = data["op"]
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
                raise ValueError(tr("Select a package in basic format or EDWall-3D format."))
            return encode(self.office, rows, data["format"])
        return self._create(user, grants, data, package=rows)

    def request(self, token, data):
        with self.lock:
            user, grants = self.office.identify(token)
            store = self.office.store
            op = data["op"]
            db = self.office.db
            from src.server import authority
            principal = authority.identify(db, user)
            if principal:
                # Named recipients never fall through to whole-project APIs or Everyone.
                return authority.dispatch(db, user, principal, data, self.office.root)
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
            if op == "proposalReview":
                return self._review_proposal(db, user, grants, data)
            if op == "proposalsList":
                return self._list_proposals(grants, admin, data)
            readable = create or bool({"editor","reader"}.intersection(grants.values()))
            if op == "list":
                projects = self._projects(user, grants, assigned)
                return dict(user=user, projects=projects, create=create, capacity=role_name,
                            reference=rdl.REFERENCE if readable and rdl.LIBRARY.is_file() else None,
                            teaching=getattr(self.office, "teaching", False))
            if op == "projectRules":
                if not create:
                    raise Denied
                from src.exchange.rule_report import upload
                return upload(self.office.root, data)
            if op in ("ismPreview", "ismApply"):
                return self._import_definitions(user, grants, data, readable, create)
            if op in ("viewFile", "copyFile", "convertFile"):
                return self._uploaded_package(user, grants, data, readable, create)
            if op == "demo":
                if not readable or not create:
                    raise Denied
                return self._create(user, grants, data, sample=True)
            if op in ("create", "library", "card"):
                if not readable or (op == "create" and not create):
                    raise Denied
                if op == "create" and data.get("edition") and grants.get(data.get("project")) != "editor":
                    raise Denied
                if op == "create" and data.get("edition") and versions.retired(db, data["project"]):
                    raise Denied
                return self._create(user, grants, data) if op == "create" else rdl.browse(data)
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
                        return self._create(user, grants, data, composed=merged)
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

    @staticmethod
    def _check_model(project, model, catalog, data):
        op = data["op"]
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

    def project_request(self, store, user, grants, key, data, lock, active, profile, assigned):
        db, op = self.office.db, data["op"]
        project, events, info = describe(store, key, grants[key], user)
        self._decisions(store, key, user, events, info)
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
        if op in ("matrixReport", "requirementPreview"):
            if grants[key] == "reviewer":
                raise Denied
            if project.generation != data["generation"] or (lock["started"] if active else "") != data.get("started",""):
                raise Conflict(tr("Project changed. Refresh before comparing."))
            if op == "requirementPreview":
                from src.model.requirement_preview import preview
                return preview(store.read_standard(key), store.read_classes(key),
                               data["attr"], data["stage"], data["sample"])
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
            if op != "open":
                return self._check_model(project, model, catalog, data)
            # A repeated open must still return current data, without counting a second visit.
            visit = retries.start(db, user, data)
            if not visit or not visit.previous:
                with db:
                    db.execute("""INSERT INTO visits VALUES(?,?,1,?) ON CONFLICT(name,project)
                                  DO UPDATE SET visits=visits+1,last=excluded.last""", (user,key,timestamp()))
                    retries.record(db, visit, dict(counted=True))
            admin = assigned == "Administrator"
            history = trail(store, key, events)
            page_data, info["operations"] = versions.page(db, project, admin, history)
            info["versions"] = versions.details(self.office, project, user, grants[key], admin,
                                                lock, history, page_data)
            if grants[key] == "reviewer":
                info["versions"]["archives"] = []
            return dict(**info, linkSources=self.link_sources(key), reviewer=reviewer, code=project.code, description=project.description,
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
        # Older clients omitted the project. Resolve only an unambiguous editor grant.
        if not key:
            choices = [project for project, role in grants.items() if role == "editor"]
            if not choices and not admin:
                raise Denied
            if len(choices) != 1:
                raise ValueError(tr("Select one project for this proposal."))
            key = choices[0]
        if (not admin and grants.get(key) != "editor") or versions.retired(db, key):
            raise Denied

        purpose = data.get("purpose")
        raw_manifest = data.get("manifest")
        files = data.get("files")
        if isinstance(raw_manifest, (bytes, bytearray)) and isinstance(files, dict):
            # Validate all bytes on every attempt. A failed commit must leave no in-memory receipt.
            receipt = ProposalInbox().accept(raw_manifest, files, project_id=key,
                                             training=bool(data.get("training", False)))["receipt"]
            identity = ["wire", receipt["packageId"], receipt["revision"]]
            return self._record_proposal(db, key, user, identity, receipt["manifestSha256"], receipt)

        invalid = tr("Check the proposal details and the number of changes.")

        def as_json(value):
            try:
                return json.loads(value)
            except (json.JSONDecodeError, RecursionError, UnicodeError) as error:
                raise ValueError(invalid) from error

        if purpose not in PROPOSAL_PURPOSES:
            raise ValueError(invalid)
        if isinstance(raw_manifest, str):
            manifest = as_json(raw_manifest)
        else:
            manifest = {} if raw_manifest is None else raw_manifest
        if isinstance(files, str):
            files = as_json(files)
        if files is None:
            files = {}
        if not isinstance(manifest, dict) or not isinstance(files, dict):
            raise ValueError(invalid)
        payload = files.get("data/payload.json", {})
        if isinstance(payload, (str, bytes, bytearray)):
            payload = as_json(payload)
        if not isinstance(payload, dict):
            raise ValueError(invalid)

        def field(name, fallback=None):
            values = [part[name] for part in (data, payload, manifest) if name in part]
            if any(value != values[0] for value in values):
                raise ValueError(invalid)
            return values[0] if values else fallback

        if field("projectId", key) != key or field("purpose") != purpose:
            raise ValueError(tr("Select one project for this proposal."))
        changes = field("changes")
        if changes is not None and not isinstance(changes, (list, tuple)):
            raise ValueError(invalid)
        count = field("changeCount", len(changes or []))
        if type(count) is not int or count < 0 or (changes is not None and count != len(changes)):
            raise ValueError(invalid)
        subject, actor = field("subjectId"), field("actorId", user)
        package, revision = field("packageId"), field("revision")
        operation = field("operationId")
        for value in (subject, actor, package, revision, operation):
            if value is not None and (not isinstance(value, str) or not value.strip() or "\0" in value):
                raise ValueError(invalid)
        receipt = dict(receiptVersion=RECEIPT_VERSION, status="received_for_review", purpose=purpose,
                       subjectId=subject, actorId=actor, changeCount=count, projectId=key)
        for name, value in (("packageId", package), ("revision", revision), ("operationId", operation)):
            if value is not None:
                receipt[name] = value

        # Preserve the whole request's meaning, including fields not repeated in the summary.
        # A cancellation handle belongs to the connection and can change on a retry.
        body = {k: v for k, v in data.items() if k not in ("cancelId", "manifest", "files")}
        content = dict(body, project=key, manifest=manifest, files={**files, "data/payload.json": payload})
        try:
            normalized = json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError, RecursionError) as error:
            raise ValueError(invalid) from error
        digest = sha256(normalized.encode()).hexdigest()
        if package:
            identity = ["summary", package, revision]
        elif operation:
            identity = ["operation", operation]
        else:
            identity = ["request", user, digest]
        return self._record_proposal(db, key, user, identity, digest, receipt)

    def _record_proposal(self, db, key, user, identity, digest, receipt):
        identity = json.dumps(identity, separators=(",", ":"))
        with db:
            previous = db.execute("SELECT digest, receipt FROM proposal_receipts WHERE project=? AND identity=?",
                                  (key, identity)).fetchone()
            if previous:
                if previous[0] != digest:
                    raise Conflict(tr("This proposal was already received with different contents. Check the original or submit a new revision."))
                return json.loads(previous[1])
            if db.execute("SELECT count(*) FROM proposal_receipts").fetchone()[0] >= self.MAX_PROPOSALS:
                raise ValueError(tr("Proposal inbox limit reached."))
            db.execute("INSERT INTO proposal_receipts VALUES(NULL,?,?,?,?,?,?)",
                       (key, identity, digest, user, timestamp(), json.dumps(receipt)))
            note = " · ".join(value for value in (receipt.get("packageId"), receipt.get("revision"),
                                                 receipt.get("subjectId")) if value)
            catalogue.log(db, key, user, "proposalSubmit", note)
        return receipt

    def _review_proposal(self, db, user, grants, data):
        """Record a recommendation on one receipt. Only a separate publication can change a rule."""
        key = data["project"]
        if grants.get(key) != "reviewer" or versions.retired(db, key):
            raise Denied
        project, events, item = describe(self.office.store, key, "reviewer", user)
        self._decisions(self.office.store, key, user, events, item)
        if "approved" not in item["actions"] or data["generation"] != project.generation:
            raise Denied
        package, revision = data["packageId"], data["revision"]
        outcome, reason = data["decision"], data["reason"].strip()
        if not package or not revision or not reason or outcome not in ("recommend", "return"):
            raise ValueError(tr("Check the proposal details and the number of changes."))
        with db:
            matches = list(db.execute("""SELECT seq, submitted_by, digest FROM proposal_receipts
                WHERE project=? AND identity IN (?,?)""", (key, *(
                    json.dumps([kind, package, revision], separators=(",", ":")) for kind in ("summary", "wire")))))
            if len(matches) != 1 or user == matches[0][1]:
                raise Denied
            seq, submitter, digest = matches[0]
            decision = dict(actor=user, submittedBy=submitter, decision=outcome, reason=reason,
                            standardRevision=item["revision"], generation=project.generation,
                            submissionSha256=digest)
            prior = db.execute("SELECT review FROM proposal_reviews WHERE submission=?", (seq,)).fetchone()
            if prior:
                if decision != json.loads(prior[0]):
                    raise Conflict(tr("This proposal was already received with different contents. Check the original or submit a new revision."))
                return decision
            db.execute("INSERT INTO proposal_reviews VALUES(?,?)", (seq, json.dumps(decision)))
            catalogue.log(db, key, user, "proposalReview", " · ".join((package, revision, outcome, reason)))
        return decision

    def _list_proposals(self, grants, admin, data):
        key = data.get("project")
        if key and not admin and key not in grants:
            raise Denied
        rows = self.office.db.execute("""SELECT project, receipt, review FROM proposal_receipts
                                      LEFT JOIN proposal_reviews ON submission=seq ORDER BY seq""")
        items = []
        for project, raw, review in rows:
            if (not key or project == key) and (admin or project in grants):
                receipt = json.loads(raw)
                if review:
                    receipt["review"] = json.loads(review)
                items.append(receipt)
        return {"proposals": items, "count": len(items)}
