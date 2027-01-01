"""Standard publication register. An assignment is indivisible and belongs to one revision."""
import json
import re

from src.exchange import issued
from src.server import training, range_control
from src.server.register_store import STEPS, encode, history, now, record_for, require

DIMENSIONS = ("project", "organization", "contract", "discipline", "module", "package",
              "revision", "object_type", "object_id")
READ = {"card", "link", "search", "suggest", "count", "filter", "attachment",
        "export", "background", "snapshot", "history", "share", "save", "cache", "issue_range"}
READ.update(training.ACTIONS)
READ.update(range_control.ACTIONS)
ROLES = {f"R{i:02}" for i in range(1, 18)}


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS principals(
            name TEXT PRIMARY KEY REFERENCES users, projects TEXT NOT NULL, roles TEXT NOT NULL, epoch INTEGER NOT NULL) STRICT;
        CREATE TABLE IF NOT EXISTS standards(
            id TEXT PRIMARY KEY, scope TEXT UNIQUE NOT NULL, status TEXT NOT NULL,
            payload TEXT NOT NULL, version INTEGER NOT NULL) STRICT;
        CREATE TABLE IF NOT EXISTS assignments(
            id TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES principals,
            spec TEXT NOT NULL, owner TEXT, operator TEXT, revoked INTEGER NOT NULL DEFAULT 0) STRICT;
        CREATE INDEX IF NOT EXISTS account_rules ON assignments(account, revoked);
        CREATE TABLE IF NOT EXISTS decisions(
            seq INTEGER PRIMARY KEY, object TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
            before TEXT NOT NULL, after TEXT NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL) STRICT;
        CREATE TABLE IF NOT EXISTS personal(
            account TEXT NOT NULL, title TEXT NOT NULL, query TEXT NOT NULL, PRIMARY KEY(account,title)) STRICT;
        CREATE TABLE IF NOT EXISTS deliveries(
            account TEXT NOT NULL, object TEXT NOT NULL, sender TEXT NOT NULL, fields TEXT NOT NULL,
            at TEXT NOT NULL, epoch INTEGER NOT NULL, PRIMARY KEY(account,object,sender)) STRICT;
        CREATE TABLE IF NOT EXISTS technical(
            seq INTEGER PRIMARY KEY, actor TEXT NOT NULL, operation TEXT NOT NULL, at TEXT NOT NULL) STRICT;
    """)
    db.executescript(training.SCHEMA)
    db.executescript(range_control.SCHEMA)


def identify(db, user):
    row = db.execute("SELECT roles,epoch FROM principals WHERE name=?", (user,)).fetchone()
    return (set(json.loads(row[0])), row[1]) if row else None


def configure(db, config):
    """Offline bootstrap. No implicit activation, including for the two policy officers."""
    with db:
        for name, roles in config.get("principals", {}).items():
            require(roles and set(roles) <= ROLES and ("R17" not in roles or len(roles) == 1))
            require(not db.execute("SELECT 1 FROM grants WHERE name=?", (name,)).fetchone())
            projects = config["projects"][name]
            require(isinstance(projects, list) and projects and all(projects))
            db.execute("INSERT INTO principals VALUES(?,?,?,1)", (name, encode(projects), encode(roles)))
        for record in config.get("records", []):
            scope = record["scope"]
            require(set(scope) == set(DIMENSIONS) and scope["object_type"] == "standard")
            require(all(isinstance(v, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]{0,95}", v)
                        for v in scope.values()))
            if "trainingCase" in record:
                require(record["id"])
                payload, raw = training.prepare(record)
                db.execute("INSERT INTO standards VALUES(?,?,'draft',?,1)",
                           (record["id"], encode(scope), encode(payload)))
                db.execute("INSERT INTO training_cases VALUES(?,?,?,?)",
                           (record["id"], record["trainingCase"]["kind"], raw, payload["source"]))
                continue
            payload = record["fields"]
            require(record["id"] and isinstance(payload, dict) and payload and
                    re.fullmatch("[a-f0-9]{64}", record["source"]))
            require(not {"source", "history", "trainingRecord"}.intersection(payload))
            if "E02" in payload:
                policy = issued.validate(payload["E02"])
                latest = max(policy["versions"], key=lambda v: v["effective"])
                require(policy["projectId"] == scope["project"] and latest["revision"] == scope["revision"]
                        and issued.digest(issued.encode(policy)) == record["source"])
            payload = dict(payload, source=record["source"])
            db.execute("INSERT INTO standards VALUES(?,?,'draft',?,1)",
                       (record["id"], encode(scope), encode(payload)))
        for spec in config.get("assignments", []):
            require("profile" not in spec and not set(spec["actions"]).intersection(range_control.ACTIONS))
            require(not db.execute("SELECT 1 FROM rdl_records WHERE id=?", (spec["record"],)).fetchone())
            require(not range_control.is_member(db, spec["account"]))
            principal = identify(db, spec["account"])
            require(principal)
            roles, _ = principal
            role = spec["role"]
            scope = spec["scope"]
            key = spec["record"]
            obj, _, fields, _ = record_for(db, key)
            require(role in roles and role != "R17" and scope == dict(obj, status=scope["status"]))
            require(scope["status"] in {"draft", "review", "reviewed", "approved", "published", "returned"})
            require(assigned_project(db, spec["account"], obj["project"]))
            require(isinstance(spec["fields"], list) and len(set(spec["fields"])) == len(spec["fields"]))
            require(spec["fields"] and set(spec["fields"]) <= (set(fields) - {"trainingRecord"}) | {"history"})
            require(spec["actions"] and all(a in READ or (a in STEPS and role in STEPS[a][2]
                    and scope["status"] == STEPS[a][0]) for a in spec["actions"]))
            if role not in {"R02", "R05", "R06", "R07", "R16"}:
                require(scope["status"] == "published")
            training.grant(db, spec)
            if "issue_range" in spec["actions"]:
                require(role == "R07" and scope["status"] == "published" and "E02" in spec["fields"])
            if "share" in spec["actions"]:
                require(role == "R05" and scope["status"] == "published")
            db.execute("INSERT INTO assignments(id,account,spec) VALUES(?,?,?)",
                       (spec["id"], spec["account"], encode(spec)))
        db.execute("INSERT INTO technical(actor,operation,at) VALUES('offline','configure',?)", (now(),))


def assigned_project(db, user, project):
    row = db.execute("SELECT projects FROM principals WHERE name=?", (user,)).fetchone()
    return row and project in json.loads(row[0])


def administer(db, user, roles, request):
    op, key = request["op"], request["assignment"]
    row = db.execute("SELECT account,owner,operator,spec,revoked FROM assignments WHERE id=?",
                     (key,)).fetchone()
    require(row and user != row[0])
    target, owner, operator, raw, revoked = row
    spec = json.loads(raw)
    project = spec["scope"]["project"]
    require(assigned_project(db, user, project))
    scoped = spec.get("profile") == range_control.PROFILE
    if scoped:
        require(user == range_control.account(project, "owner" if op == "authorize" else "r17"))
        require(("R05" if op == "authorize" else "R17") in roles)
    if revoked:
        require(scoped)
        range_control.renew(db, key, user, op)
    elif op == "authorize":
        require("R05" in roles and not owner)
        db.execute("UPDATE assignments SET owner=? WHERE id=?", (user, key))
    elif op == "activate":
        require("R17" in roles and owner and owner != user and not operator)
        db.execute("UPDATE assignments SET operator=? WHERE id=?", (user, key))
    else:
        require("R17" in roles and operator)
        db.execute("UPDATE assignments SET revoked=1 WHERE id=?", (key,))
    if op == "withdraw":
        db.execute("DELETE FROM personal WHERE account=?", (target,))
        db.execute("DELETE FROM deliveries WHERE account=? OR sender=?", (target, target))
    db.execute("UPDATE principals SET epoch=epoch+1 WHERE name=?", (target,))
    if scoped:
        range_control.access_event(db, key, user, op)
        if op == "withdraw":
            db.execute("UPDATE principals SET epoch=epoch+1 WHERE name IN (?,?)",
                       (range_control.account(project, "owner"), range_control.account(project, "r17")))
    db.execute("INSERT INTO technical(actor,operation,at) VALUES(?,?,?)", (user, op, now()))
    return {"saved": True}


def permitted(db, user, action, include_ranges=True):
    if include_ranges:
        yield from range_control.permitted(db, user, action)
    for raw, in db.execute("""SELECT spec FROM assignments WHERE account=? AND revoked=0
            AND owner IS NOT NULL AND operator IS NOT NULL ORDER BY id""", (user,)):
        spec = json.loads(raw)
        if action not in spec["actions"]:
            continue
        key = spec["record"]
        obj, status, payload, version = record_for(db, key)
        if spec["scope"] != dict(obj, status=status):
            continue
        yield spec, dict(id=key, status=status, version=version, revision=obj["revision"]), payload


def dispatch(db, user, principal, data, root=None):
    roles, epoch = principal
    op = data["op"]
    if op == "list":
        register = dict(epoch=epoch, roles=sorted(roles))
        projects = range_control.authorships(db, user)
        if projects:
            register["ranges"] = projects
        return dict(user=user, projects=[], create=False, capacity="Reader", reference=None,
                    teaching=False, register=register)
    require(data.get("generation") == epoch)
    with db:
        if op in ("authorize", "activate", "withdraw"):
            return administer(db, user, roles, data)
        if op == "projectRules" or (op == "standard" and data.get("action") == "calculate_ranges"):
            return range_control.calculate(db, root, user, data)
        require(op == "standard")
        action = data["action"]
        scope_filter = {k: data[k] for k in (*DIMENSIONS, "status") if k in data}
        if scope_filter:
            require(action in READ or action in STEPS)
        if action == "technical":
            require("R17" in roles)
            return dict(events=list(db.execute("SELECT actor,operation,at FROM technical ORDER BY seq")))
        if action == "inbox":
            visible = []
            for key, sender, fields, sent, delivery_epoch in db.execute(
                    "SELECT object,sender,fields,at,epoch FROM deliveries WHERE account=?", (user,)):
                if delivery_epoch != epoch:
                    continue
                for spec, item, payload in permitted(db, user, "card"):
                    names = json.loads(fields)
                    if spec["record"] == key and set(names) <= set(spec["fields"]):
                        visible.append(dict(**item, sender=sender, sent=sent,
                                            fields={k:payload[k] for k in names}))
                        break
            return dict(rows=visible, count=len(visible))
        if action == "views":
            return dict(titles=[r[0] for r in db.execute(
                "SELECT title FROM personal WHERE account=? ORDER BY title", (user,))])
        query = data.get("query", "")
        key = data.get("record", "")
        if action == "reopen":
            saved = db.execute("SELECT query FROM personal WHERE account=? AND title=?",
                               (user, data["title"])).fetchone()
            require(saved)
            key, query = json.loads(saved[0])
            action = "search"
        require(action in READ or action in STEPS)
        field = data.get("field")
        rows = {}
        for spec, item, payload in permitted(db, user, action):
            if any(spec["scope"][k] != v for k, v in scope_filter.items()):
                continue
            if key and key != item["id"]:
                continue
            if action == "history" and "history" not in spec["fields"]:
                continue
            if field and field not in spec["fields"]:
                continue
            if spec.get("profile") == range_control.PROFILE and action not in range_control.VIEWS | {"share"}:
                response = range_control.handle(db, root, user, data, spec, item, payload)
                if response is not None:
                    return response
            if action in training.ACTIONS:
                return training.issue(db, user, data, spec, item, payload, now)
            if action in STEPS:
                training.transition(db, spec, item, payload, action)
                old, new, _ = STEPS[action]
                reason = data["reason"].strip()
                require(key and reason and old == item["status"] and data["version"] == str(item["version"]))
                require(all(e["actor"] != user for e in history(db, key) if e["action"] not in training.ACTIONS))
                db.execute("INSERT INTO decisions VALUES(NULL,?,?,?,?,?,?,?)",
                           (key, user, action, old, new, reason, now()))
                db.execute("UPDATE standards SET version=version+1,status=? WHERE id=?", (new, key))
                return dict(saved=True, status=new)
            if action == "issue_range":
                require(key and not field and item["status"] == "published")
                policy = issued.validate(payload["E02"])
                body = issued.encode(policy)
                require(issued.digest(body) == payload["source"])
                db.execute("INSERT INTO decisions VALUES(NULL,?,?,?,?,?,?,?)",
                           (key, user, action, item["status"], item["status"], payload["source"], now()))
                return dict(document=body.decode(), sha256=payload["source"], recipient=policy["recipient"])
            fields = {k: payload[k] for k in spec["fields"] if k in payload and k != "E02"
                      and (not field or field == k) and (k != "attachment" or action == "attachment")}
            if action == "attachment":
                require("attachment" in fields)
            if action == "history" and field in (None, "history"):
                fields["history"] = history(db, item["id"])
            if action == "share":
                require(fields)
                recipients = json.loads(data["recipients"])
                require(key and isinstance(recipients, list) and recipients and user not in recipients
                        and all(isinstance(u, str) and u for u in recipients)
                        and len(recipients) == len(set(recipients)))
                if spec.get("profile") == range_control.PROFILE:
                    require(set(fields) == {"title"} and set(recipients) <= {
                        range_control.account(spec["scope"]["project"], seat) for seat in ("r01", "r02")})
                for target in recipients:
                    require(any(other["record"] == key and set(fields) <= set(other["fields"])
                                for other, _, _ in permitted(db, target, "card")))
                for target in recipients:
                    db.execute("INSERT OR REPLACE INTO deliveries VALUES(?,?,?,?,?,?)",
                               (target, key, user, encode(list(fields)), now(), identify(db, target)[1]))
                db.execute("INSERT INTO decisions VALUES(NULL,?,?,?,?,?,?,?)",
                           (key, user, action, item["status"], item["status"], encode(recipients), now()))
                return dict(saved=True)
            item["fields"] = fields
            if query.casefold() in encode(item).casefold():
                rows.setdefault(item["id"], item)
        require((not key or key in rows) and action not in STEPS
                and action not in training.ACTIONS and action not in range_control.ACTIONS
                and action not in ("share", "issue_range"))
        if action == "save":
            title = data["title"].strip()
            require(title and rows and not scope_filter and not field)
            db.execute("INSERT OR REPLACE INTO personal VALUES(?,?,?)", (user, title, encode([key, query])))
            return dict(saved=True)
        if action == "search":
            for name in (*STEPS, *training.ACTIONS, *range_control.ACTIONS, "card", "export", "share", "attachment", "history", "save", "issue_range"):
                for spec, _, _ in permitted(db, user, name, include_ranges=False):
                    if spec["record"] in rows:
                        row = rows[spec["record"]]
                        if name not in row.setdefault("actions", []):
                            row["actions"].append(name)
        if action in ("history", "card", "link", "attachment", "export", "snapshot", "background", "cache"):
            require(rows)
        if action == "count":
            return {"count": len(rows)}
        return dict(epoch=epoch, rows=list(rows.values()), count=len(rows), query=query)
