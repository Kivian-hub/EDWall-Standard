"""Version-specific server checks. No change to project generation or approval status."""
from collections import Counter
from dataclasses import asdict
import json

from src.adapters.projects import timestamp
from src.model import policy
from src.model.profiles import digest


def signature(model, catalog):
    return digest([policy.VERSIONS, model.encode(), asdict(catalog), policy.settings(model)])


def previous(db, project, model, catalog, owner=None):
    checksum = signature(model,catalog)
    if owner:
        private = db.execute("""SELECT checked,counts FROM validation_runs WHERE project=? AND generation=?
                            AND author=? AND checksum=? AND private=1 ORDER BY seq DESC LIMIT 1""",
                            (project.id, project.generation, owner, checksum)).fetchone()
        if private:
            if json.loads(private[1]).get("error"):
                return None
            return dict(author=owner,time=private[0],generation=project.generation)
    row = db.execute("""SELECT author,checked FROM validations
                      WHERE project=? AND generation=? AND checksum=?""",
                     (project.id, project.generation, checksum)).fetchone()
    return dict(author=row[0],time=row[1],generation=project.generation) if row else None


def history(db, project, user):
    rows = db.execute("""SELECT generation,author,checked,private,counts,policy FROM validation_runs
                       WHERE project=? AND (private=0 OR author=?) ORDER BY seq DESC LIMIT 50""",
                      (project.id, user))
    return [dict(generation=g, author=a, time=t, private=bool(p), counts=json.loads(c), policy=json.loads(r))
            for g,a,t,p,c,r in rows]


def run(db, project, model, catalog, user, private=False, *, record=True):
    issues = policy.evaluate(model,catalog)
    if not record:
        return dict(issues=issues, stamp=previous(db, project, model, catalog),
                    validationHistory=history(db, project, user))
    counts = Counter(i["severity"] for i in issues)
    checked = timestamp()
    checksum = signature(model,catalog)
    stamp = None
    with db:
        db.execute("""INSERT INTO validation_runs(project,generation,checksum,author,checked,private,counts,policy)
                   VALUES(?,?,?,?,?,?,?,?)""",
                   (project.id, project.generation, checksum, user, checked, int(bool(private)),
                    json.dumps(counts), json.dumps(policy.settings(model))))
        if not counts["error"]:
            if not private:
                db.execute("INSERT OR REPLACE INTO validations VALUES(?,?,?,?,?)",
                           (project.id, project.generation, checksum, user, checked))
            stamp = dict(author=user, time=checked, generation=project.generation)
    return dict(issues=issues, stamp=stamp, validationHistory=history(db,project,user))
