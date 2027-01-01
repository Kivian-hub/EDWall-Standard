"""Named, read-limited technical issues and contract reviews in the local training register."""
import json
from src.exchange import epc
from src.exchange.recheck import grounds
from src.server.access import Denied

ACTIONS = {"inspect_return": ("R02", "E24"), "answer_e24": ("R07", "E24"), "issue_technical": ("R07", "DEV-04"),
           "compare_contract": ("R16", "DEV-04")}
SCHEMA = """
    CREATE TABLE IF NOT EXISTS training_cases(
        record TEXT PRIMARY KEY REFERENCES standards, kind TEXT NOT NULL,
        content TEXT NOT NULL, source TEXT NOT NULL) STRICT;
    CREATE TABLE IF NOT EXISTS training_issues(
        record TEXT NOT NULL REFERENCES training_cases, actor TEXT NOT NULL, action TEXT NOT NULL,
        version INTEGER NOT NULL, source TEXT NOT NULL, issued TEXT NOT NULL, checksum TEXT NOT NULL,
        PRIMARY KEY(record,actor,action,version)) STRICT;
"""


def check(value):
    if not value:
        raise Denied


def prepare(record):
    spec, scope = record["trainingCase"], record["scope"]
    code = scope["project"]
    check(set(spec) == {"kind", "root", "projectId", "pins"} and spec["kind"] in ("E24", "DEV-04"))
    files = epc.load(spec["root"], code, spec["pins"])
    proof, requirements, technical = epc.compile_case(files, spec["projectId"], code)
    expected = dict(project=code, organization="EPC", module=technical["module"],
                    discipline=technical["discipline"], object_type="standard")
    if spec["kind"] == "E24":
        expected.update(contract=requirements["design"]["contract"], package=proof["ds"],
                        revision=proof["edition"], object_id=proof["objectId"])
        content = dict(proof=proof)
        title = f"E24 · {proof['request']['packageId']} · {proof['tag']}"
    else:
        expected.update(contract=technical["contract"], package=technical["package"],
                        revision=technical["revision"], object_id=technical["line"])
        content = dict(requirements=requirements, technical=technical)
        title = f"DEV-04 · {technical['contract']} · {technical['line']} · {proof['tag']}"
    check(scope == expected and set(record) == {"id", "scope", "trainingCase"})
    content.update(scope=scope, kind=spec["kind"], record=record["id"], title=title, pins=spec["pins"])
    raw = epc.encode(content)
    return dict(title=title, source=epc.digest(raw), trainingRecord=spec["kind"]), raw.decode()


def grant(db, spec):
    row = db.execute("SELECT kind FROM training_cases WHERE record=?", (spec["record"],)).fetchone()
    actions = set(spec["actions"])
    if not row:
        check(not actions.intersection(ACTIONS))
        return
    role = spec["role"]
    check(role in {"R05", "R07", "R16", "R02"} and "share" not in actions)
    if actions.intersection({"review", "return"}):
        check(role == ("R16" if row[0] == "DEV-04" else "R02"))
    for action in actions.intersection(ACTIONS):
        expected, kind = ACTIONS[action]
        check(role == expected and row[0] == kind and "source" in spec["fields"])
        status = spec["scope"]["status"]
        check(status == "published" or (action == "compare_contract" and status == "review")
              or (action == "inspect_return" and status == "review"))
        if action == "answer_e24":
            check(spec["account"].upper() == spec["scope"]["project"] + "-R07")


def read_case(db, key, scope, payload):
    row = db.execute("SELECT kind,content,source FROM training_cases WHERE record=?", (key,)).fetchone()
    if not row:
        check("trainingRecord" not in payload)
        return None
    kind, raw, source = row
    check(kind == payload["trainingRecord"] and source == payload["source"] == epc.digest(raw.encode()))
    content = json.loads(raw)
    check(content["record"] == key and content["kind"] == kind and content["title"] == payload["title"]
          and all(scope[k] == v for k, v in content["scope"].items()))
    return content


def issue(db, user, data, spec, item, payload, now):
    key, action = item["id"], data["action"]
    check(set(data) == {"op", "action", "record", "generation", "source", "version"})
    check(data["record"] == key and data["version"] == str(item["version"])
          and data["source"] == payload["source"])
    grant(db, spec)
    case = read_case(db, key, spec["scope"], payload)
    check(case)
    identity = key, user, action, item["version"]
    prior = db.execute("""SELECT source,issued,checksum FROM training_issues
                          WHERE record=? AND actor=? AND action=? AND version=?""", identity).fetchone()
    at = prior[1] if prior else now()
    if action == "answer_e24":
        doc = grounds(case["proof"], user.upper(), at)
    elif action == "inspect_return":
        doc = case["proof"]
    elif action == "compare_contract":
        doc = case["requirements"]
    else:
        doc = case["technical"]
    raw = epc.encode(doc)
    checksum = epc.digest(raw)
    if prior:
        check(prior[0] == data["source"] and prior[2] == checksum)
    else:
        db.execute("INSERT INTO training_issues VALUES(?,?,?,?,?,?,?)",
                   (*identity, data["source"], at, checksum))
        db.execute("INSERT INTO decisions VALUES(NULL,?,?,?,?,?,?,?)",
                   (key, user, action, item["status"], item["status"], checksum, at))
    response = dict(document=raw.decode(), sha256=checksum, issued=at, duplicate=bool(prior))
    if action == "compare_contract":
        technical = case["technical"]
        check(epc.digest(epc.encode(technical)) == doc["technicalSha256"])
        response["comparison"] = {k: technical[k] for k in
                                  ("change", "model", "slot", "proposals", "unit", "approval", "replyDue")}
    return response


def transition(db, spec, item, payload, action):
    case = read_case(db, item["id"], spec["scope"], payload)
    if not case:
        return
    grant(db, spec)
    if action == "review":
        previous, field = (("compare_contract", "requirements") if case["kind"] == "DEV-04"
                           else ("inspect_return", "proof"))
        check(db.execute("""SELECT 1 FROM training_issues WHERE record=? AND actor=?
                         AND action=? AND version=? AND source=? AND checksum=?""",
                         (item["id"], spec["account"], previous, item["version"], payload["source"],
                          epc.digest(epc.encode(case[field])))).fetchone())
