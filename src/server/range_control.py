"""Named, project-bound RDL calculations and publication in the Standard register."""
import base64
import json
from pathlib import Path

from src.exchange import issued, range_review, rule_report
from src.exchange.e22 import _is_link_or_reparse, _read_bounded_file
from src.exchange.range_review import fingerprint
from src.server.access import Denied
from src.server import register_store as auth

SCHEMA = """
    CREATE TABLE IF NOT EXISTS rdl_inputs(
        project TEXT PRIMARY KEY, pins TEXT NOT NULL, files TEXT NOT NULL) STRICT;
    CREATE TABLE IF NOT EXISTS rdl_records(
        id TEXT PRIMARY KEY REFERENCES standards, project TEXT NOT NULL REFERENCES rdl_inputs,
        kind TEXT NOT NULL, digest TEXT NOT NULL, UNIQUE(project,kind)) STRICT;
    CREATE TABLE IF NOT EXISTS rdl_events(
        seq INTEGER PRIMARY KEY, object TEXT NOT NULL REFERENCES rdl_records, version INTEGER NOT NULL,
        actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL, at TEXT NOT NULL,
        UNIQUE(object,version,actor,action)) STRICT;
    CREATE TABLE IF NOT EXISTS rdl_access(
        seq INTEGER PRIMARY KEY, assignment TEXT NOT NULL REFERENCES assignments, actor TEXT NOT NULL,
        action TEXT NOT NULL, epoch INTEGER NOT NULL, through_event INTEGER NOT NULL, at TEXT NOT NULL) STRICT;
    CREATE INDEX IF NOT EXISTS rdl_access_history ON rdl_access(assignment,action,seq);
    INSERT INTO rdl_access(assignment,actor,action,epoch,through_event,at)
        SELECT a.id,coalesce(a.operator,'offline'),'withdraw',p.epoch,
            (SELECT coalesce(max(seq),0) FROM rdl_events),datetime('now')
        FROM assignments AS a JOIN principals AS p ON p.name=a.account
        WHERE a.revoked=1 AND json_extract(a.spec,'$.profile')='project-rdl'
            AND NOT EXISTS(SELECT 1 FROM rdl_access AS r WHERE r.assignment=a.id);
"""
SEATS = dict(r07="R07", r06="R06", r05="R05", publisher="R07", r01="R01", r02="R02")
OFFICERS = dict(owner="R05", r17="R17")
FILES = ("01_RDL/EDWall-RDL-1.1.xlsx", "02_PBS/PBS.xlsx", "11_Roles/Control/Control.xlsx",
         "03_Input/CSV/Tags.csv")
PROFILE = "project-rdl"
ACTIONS = ("check_ranges", "receive_return", "propose_fix", "range_trace")
VIEWS = {"card", "search", "link", "export", "suggest", "count", "save", "history", "snapshot",
         "filter", "background", "cache"}
ISSUABLE = {"Base", "CR-02"}


def access_event(db, assignment, actor, operation):
    db.execute("""INSERT INTO rdl_access
                  SELECT NULL,a.id,?,?,p.epoch,(SELECT coalesce(max(seq),0) FROM rdl_events),?
                  FROM assignments AS a JOIN principals AS p ON p.name=a.account WHERE a.id=?""",
               (actor, operation, auth.now(), assignment))


def rotated(db, user):
    """Only a key replaced after withdrawal can represent a new login."""
    for key, in db.execute("""SELECT id FROM assignments WHERE account=? AND revoked=1
                              AND json_extract(spec,'$.profile')=?""", (user, PROFILE)):
        access_event(db, key, "offline", "rotate")


def renew(db, key, actor, operation):
    actions = dict(db.execute("""SELECT action,max(seq) FROM rdl_access
                                  WHERE assignment=? GROUP BY action""", (key,)))
    withdrawn = actions["withdraw"]
    accepted = actions.get("authorize", 0) > withdrawn
    if operation == "authorize":
        auth.require(not accepted)
        db.execute("UPDATE assignments SET owner=?,operator=NULL WHERE id=?", (actor, key))
    else:
        auth.require(operation == "activate" and accepted and actions.get("rotate", 0) > withdrawn)
        db.execute("UPDATE assignments SET operator=?,revoked=0 WHERE id=?", (actor, key))


def issue_available(db, key, assignment):
    # An old issue remains in the audit trail. A replacement grant cannot reproduce its bytes.
    return not db.execute("""SELECT 1 FROM rdl_events e JOIN rdl_access a ON e.seq<=a.through_event
                             WHERE e.object=? AND e.action='issue_range'
                             AND a.assignment=? AND a.action='withdraw'""", (key, assignment)).fetchone()


def is_member(db, user):
    project, _, seat = user.partition("-")
    return seat in {**SEATS, **OFFICERS} and db.execute(
        "SELECT 1 FROM rdl_inputs WHERE lower(project)=?", (project,)).fetchone()


def account(project, seat):
    return project.lower() + "-" + seat


def provision(db, project, folder, digest):
    """Offline registration binds originals and seats only. It grants no business access."""
    check = issued.check
    check(project in {"NPS", "KOT"} and folder.name == project, "Invalid project")
    raw = _read_bounded_file(folder / "SHA256SUMS.txt", 4 << 20)
    check(issued.digest(raw) == digest, "Incorrect source manifest")
    entries = [row.split("  ", 1) for row in raw.decode("utf-8-sig").splitlines() if row]
    pins, files = {}, []
    for rel in FILES:
        path = folder / rel
        check(not any(_is_link_or_reparse(p) for p in path.parents if p.is_relative_to(folder)),
              "Invalid source directory")
        data = _read_bounded_file(path, 10 << 20)
        pins[path.name] = issued.digest(data)
        check([row[0] for row in entries if row[1:] == [rel]] == [pins[path.name]], "Source mismatch")
        files.append(dict(name=path.name, data=base64.b64encode(data).decode()))
    with db:
        existing = db.execute("SELECT pins,files FROM rdl_inputs WHERE project=?", (project,)).fetchone()
        if existing:
            check(existing == (auth.encode(pins), auth.encode(files)), "Source mismatch")
            ids = {account(project, seat): f"{project}-RDL-{seat}" for seat in SEATS}
            return dict(project=project, pins=pins, assignments=ids, existing=True)
        db.execute("INSERT INTO rdl_inputs VALUES(?,?,?)", (project, auth.encode(pins), auth.encode(files)))
        assignments = {}
        for seat, role in {**SEATS, **OFFICERS}.items():
            user = account(project, seat)
            check(db.execute("SELECT 1 FROM users WHERE name=?", (user,)).fetchone()
                  and not db.execute("SELECT 1 FROM grants WHERE name=?", (user,)).fetchone()
                  and not db.execute("SELECT 1 FROM capacities WHERE name=?", (user,)).fetchone(),
                  "Use a new named account for each assignment")
            db.execute("INSERT INTO principals VALUES(?,?,?,1)", (user, auth.encode([project]), auth.encode([role])))
            if seat in SEATS:
                key = f"{project}-RDL-{seat}"
                spec = dict(profile=PROFILE, seat=seat, account=user, role=role, actions=[],
                            scope=dict(project=project, organization="EPC", contract=project+"-RDL",
                                       discipline="VA", package="Control", object_type="standard"))
                db.execute("INSERT INTO assignments(id,account,spec) VALUES(?,?,?)", (key, user, auth.encode(spec)))
                assignments[user] = key
        db.execute("INSERT INTO technical(actor,operation,at) VALUES('offline',?,?)",
                   ("register-ranges " + project, auth.now()))
        return dict(project=project, pins=pins, assignments=assignments)


def grants(db, user):
    for raw, in db.execute("""SELECT spec FROM assignments WHERE account=? AND revoked=0
                              AND operator IS NOT NULL AND owner IS NOT NULL""", (user,)):
        spec = json.loads(raw)
        if spec.get("profile") == PROFILE:
            yield spec


def authorships(db, user):
    return [g["scope"]["project"] for g in grants(db, user) if g["seat"] == "r07"]


def originals(db, project, submitted=None):
    pins, files = db.execute("SELECT pins,files FROM rdl_inputs WHERE project=?", (project,)).fetchone()
    try:
        items = json.loads(submitted if submitted is not None else files)
        auth.require(type(items) is list and len(items) == len(FILES)
                     and all(isinstance(i, dict) and set(i) == {"name", "data"} for i in items))
        actual = {i["name"]: issued.digest(base64.b64decode(i["data"], validate=True)) for i in items}
        auth.require(actual == json.loads(pins))
    except (ValueError, TypeError) as exc:
        raise Denied from exc
    return dict(project=project, revision="1.1", files=files)


def create(db, user, project, kind, candidate, **extra):
    key = project + "-" + kind
    scope = dict(project=project, organization="EPC", contract=project+"-RDL", discipline="VA",
                 package="Control", object_type="standard", object_id=key,
                 module="M01" if kind in ("Base", "CR-01", "CR-02") else "ALL",
                 revision="1.1" if kind in ("Base", "CR-01") else "1.1a")
    payload = dict(candidate, **extra, author=user, created=auth.now(),
                   source=fingerprint(candidate.get("E02", candidate)))
    db.execute("INSERT INTO standards VALUES(?,?,'draft',?,1)", (key, auth.encode(scope), auth.encode(payload)))
    db.execute("INSERT INTO rdl_records VALUES(?,?,?,?)", (key, project, kind, fingerprint(payload)))
    return key


def calculate(db, root, user, request):
    project = request["project"]
    upload = request["op"] == "projectRules"
    keys = {"op", "generation", "project"} | ({"files", "revision"} if upload else {"action"})
    auth.require(set(request) == keys and request.get("revision", "1.1") == "1.1"
                 and project in authorships(db, user))
    result = rule_report.upload(root, originals(db, project, request.get("files")))
    data = result.pop("data")
    records = range_review.analyse(data)
    auth.require(data["E02"]["projectId"] == project)
    for kind in ("Base", "CR-01", "CR-03", "CR-04"):
        if not db.execute("SELECT 1 FROM rdl_records WHERE project=? AND kind=?", (project, kind)).fetchone():
            create(db, user, project, kind, records[kind])
    # Workbook and print report describe the input scenario. Never expose a releasable document here.
    return dict(**result, simulation=True, dashboard=range_review.dashboard(data, records),
                data={k: data[k] for k in ("results", "impact", "mapping", "collisions", "leading")},
                baseline=range_review.assessment(data, records, "Base"))


def event(db, key, action):
    row = db.execute("SELECT detail FROM rdl_events WHERE object=? AND action=? ORDER BY seq DESC LIMIT 1",
                     (key, action)).fetchone()
    return json.loads(row[0]) if row else None


def record_event(db, item, actor, action, detail):
    db.execute("INSERT INTO rdl_events VALUES(NULL,?,?,?,?,?,?)",
               (item["id"], item["version"], actor, action, auth.encode(detail), auth.now()))


def available(db, seat, status, kind, key, project):
    """No right crosses a revision, state, role or project boundary."""
    actions = set()
    if seat == "r07":
        if status == "draft":
            if kind != "CR-01" or auth.record_for(db, project + "-Base")[1] == "published":
                actions.add("prepare")
        if status == "returned" and not event(db, key, "propose_fix"):
            actions.add("propose_fix" if event(db, key, "receive_return") else "receive_return")
        if status == "published" and kind in ISSUABLE and issue_available(db, key, project + "-RDL-r07"):
            actions.add("issue_range")
    elif seat == "r06" and status != "draft":
        if status == "review":
            actions.add("check_ranges")
            if event(db, key, "check_ranges"):
                if kind in ISSUABLE:
                    actions.add("review")
                elif kind == "CR-01":
                    actions.add("return")
    elif seat == "r05" and kind == "CR-01" and status == "returned":
        return VIEWS | {"range_trace"}
    elif seat == "r05" and kind in ISSUABLE and status in ("reviewed", "approved", "published"):
        if status == "reviewed":
            actions.add("check_ranges")
            check = event(db, key, "check_ranges")
            if check and check["actor"] == account(project, "r05"):
                actions.add("approve")
        if status == "published" and event(db, key, "issue_range"):
            actions.add("share")
    elif seat == "publisher" and kind in ISSUABLE and status in ("approved", "published"):
        if status == "approved":
            actions.add("publish_approved")
    elif seat in ("r01", "r02") and status == "published":
        return VIEWS - {"history"}
    else:
        return set()
    return actions | VIEWS | {"range_trace"}


def permitted(db, user, action):
    for grant in grants(db, user):
        scope, seat = grant["scope"], grant["seat"]
        project = scope["project"]
        for key, kind, digest in db.execute(
                "SELECT id,kind,digest FROM rdl_records WHERE project=? ORDER BY id", (project,)):
            obj, status, payload, version = auth.record_for(db, key)
            actions = available(db, seat, status, kind, key, project)
            if action not in actions:
                continue
            auth.require(all(obj[k] == v for k, v in scope.items()) and fingerprint(payload) == digest)
            fields = set(payload) - {"E02"} | {"history"}
            if seat in ("r01", "r02"):
                fields &= {"title", "source", "rule", "effective", "decision"}
            if action == "share":
                fields = {"title"}
            if action in ("search", "suggest", "count", "save"):
                fields &= {"title", "source", "effective", "decisionDate", "count", "author", "created"}
            spec = dict(grant, scope=dict(obj, status=status), record=key, fields=sorted(fields))
            item = dict(id=key, status=status, version=version, revision=obj["revision"], rangeKind=kind)
            if action == "search":
                item["actions"] = [a for a in (*auth.STEPS, *ACTIONS, "issue_range", "share", "card", "history", "export")
                                   if a in actions]
            receipt = event(db, key, "receive_return") if seat == "r07" and status == "returned" else None
            if receipt:
                item["receipt"] = receipt["sha256"]
            yield spec, item, payload


def recheck(db, root, project, item, payload):
    data = rule_report.from_files(root, originals(db, project))
    records = range_review.analyse(data)
    kind = item["rangeKind"]
    expected = records[kind]
    auth.require(data["E02"]["projectId"] == project and
                 fingerprint({k: payload[k] for k in expected}) == fingerprint(expected))
    report = range_review.assessment(data, records, kind)
    if kind == "CR-02":
        parent = payload["parent"]
        complaint = event(db, project + "-CR-01", "return")
        receipt = event(db, project + "-CR-01", "receive_return")
        auth.require(parent == complaint and receipt["sha256"] == fingerprint(complaint)
                     and receipt["actor"] == payload["author"] and payload["reply"].strip()
                     and complaint["collisions"] == report["collisions"]
                     and not report["overlapsWithReplacement"])
        report.update(parent=parent, reply=payload["reply"])
    return report


def handle(db, root, user, data, spec, item, payload):
    key, action = item["id"], data["action"]
    project = spec["scope"]["project"]
    status, version = item["status"], item["version"]
    kind = item["rangeKind"]
    args = {"op", "generation", "action", "record", "version", "source"}
    if action in auth.STEPS or action == "propose_fix":
        args.add("reason")
        reason = data.get("reason", "").strip()
        auth.require(0 < len(reason) <= 2048)
    if action == "approve":
        args.add("decisionDate")
        auth.require(data.get("decisionDate") == payload["decisionDate"])
    if action == "propose_fix":
        args.add("receipt")
        auth.require(data.get("receipt") == item["receipt"])
    auth.require(set(data) - set(spec["scope"]) == args and data["record"] == key
                 and data["version"] == str(version) and data["source"] == payload["source"])
    if action == "range_trace":
        return dict(events=[dict(version=v, actor=a, action=op, detail=json.loads(raw), at=t)
                            for v, a, op, raw, t in db.execute(
                                "SELECT version,actor,action,detail,at FROM rdl_events WHERE object=? ORDER BY seq",
                                (key,))], history=auth.history(db, key), record=key)
    if action == "issue_range":
        body = issued.encode(issued.validate(payload["E02"]))
        auth.require(status == "published" and issued.digest(body) == payload["source"]
                     and payload["E02"]["projectId"] == project)
        if not event(db, key, action):
            record_event(db, item, user, action, dict(sha256=payload["source"], recipient="Audit"))
            db.execute("INSERT INTO decisions VALUES(NULL,?,?,?,?,?,?,?)",
                       (key, user, action, status, status, payload["source"], auth.now()))
        return dict(document=body.decode(), sha256=payload["source"], recipient="Audit")
    if action == "check_ranges":
        report = recheck(db, root, project, item, payload)
        check = dict(actor=user, version=version, source=payload["source"], report=report,
                     sha256=fingerprint(report))
        previous = event(db, key, action)
        if not previous or previous["actor"] != user:
            record_event(db, item, user, action, check)
        else:
            auth.require(previous["sha256"] == check["sha256"] and previous["version"] == version)
        return check
    if action == "receive_return":
        complaint = event(db, key, "return")
        auth.require(complaint and complaint["source"] == payload["source"] and complaint["author"] == user)
        receipt = dict(actor=user, sha256=fingerprint(complaint))
        record_event(db, item, user, action, receipt)
        return dict(receipt=receipt, complaint=complaint)
    if action == "propose_fix":
        parent = event(db, key, "return")
        auth.require(fingerprint(parent) == data["receipt"] and parent["author"] == user)
        records = range_review.analyse(rule_report.from_files(root, originals(db, project)))
        auth.require(fingerprint(records[kind]) == payload["source"])
        child = create(db, user, project, "CR-02", records["CR-02"], parent=parent, reply=reason)
        record_event(db, item, user, action, dict(record=child, receipt=data["receipt"], reply=reason))
        return dict(saved=True, record=child, status="draft")
    context = dict(source=payload["source"], revision=item["revision"])
    if action in ("review", "return", "approve"):
        check = event(db, key, "check_ranges")
        auth.require(check and check["actor"] == user and check["version"] == version
                     and check["source"] == payload["source"] and check["sha256"] == fingerprint(check["report"]))
        context.update(checked=check["sha256"])
        if action == "return":
            context.update(record=key, version=version, reviewer=user, author=payload["author"],
                           at=auth.now(), reason=reason, collisions=check["report"]["collisions"])
        if action == "approve":
            context.update(decisionDate=payload["decisionDate"], effective=payload["effective"],
                           decision=payload["decision"])
    record_event(db, item, user, action, context)
    return None  # The existing register performs and journals the state transition atomically.
