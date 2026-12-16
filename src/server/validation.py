"""Version-specific server checks. No change to project generation or approval status."""
from dataclasses import asdict

from src.adapters.projects import timestamp
from src.model import policy
from src.model.profiles import digest


def signature(model, catalog):
    return digest([1, model.encode(), asdict(catalog), policy.settings(model)])


def previous(db, project, model, catalog):
    row = db.execute("""SELECT author,checked FROM validations
                      WHERE project=? AND generation=? AND checksum=?""",
                     (project.id, project.generation, signature(model,catalog))).fetchone()
    return dict(author=row[0],time=row[1],generation=project.generation) if row else None


def run(db, project, model, catalog, user):
    issues = policy.evaluate(model,catalog)
    stamp = None
    if not any(i["severity"]=="error" for i in issues):
        with db:
            db.execute("INSERT OR REPLACE INTO validations VALUES(?,?,?,?,?)",
                       (project.id,project.generation,signature(model,catalog),user,timestamp()))
        stamp = previous(db,project,model,catalog)
    return dict(issues=issues, stamp=stamp)
