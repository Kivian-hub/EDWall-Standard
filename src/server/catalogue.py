"""Access database for the server catalogue. No project data in shortcut names."""
from src.i18n import tr, labels
from uuid import uuid4

from src.adapters.projects import timestamp
from src.server import retries
from src.server.access import Denied

ROLES = ("Reader", "Author", "Creator", "Administrator")
SYSTEM = {"frequent": 'Frequently used', "loose": 'Unfiled',
          "personal": 'Personal', "public": 'Shared'}


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS capacities(name TEXT PRIMARY KEY REFERENCES users, role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS teams(id TEXT PRIMARY KEY, title TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS members(team TEXT REFERENCES teams ON DELETE CASCADE,
            name TEXT REFERENCES users, PRIMARY KEY(team,name));
        CREATE TABLE IF NOT EXISTS permissions(project TEXT, subject TEXT, capability TEXT,
            decision TEXT, author TEXT, changed TEXT, PRIMARY KEY(project,subject,capability));
        CREATE TABLE IF NOT EXISTS folders(id TEXT PRIMARY KEY, parent TEXT, title TEXT, owner TEXT,
            UNIQUE(parent,title,owner));
        CREATE TABLE IF NOT EXISTS place_permissions(folder TEXT, project TEXT, subject TEXT,
            capability TEXT, decision TEXT, author TEXT, changed TEXT,
            PRIMARY KEY(folder,project,subject,capability)) STRICT;
        CREATE TABLE IF NOT EXISTS shortcuts(folder TEXT, project TEXT, owner TEXT,
            PRIMARY KEY(folder,project,owner));
        CREATE TABLE IF NOT EXISTS validations(project TEXT, generation INTEGER, checksum TEXT,
            author TEXT, checked TEXT, PRIMARY KEY(project,generation,checksum)) STRICT;
        CREATE TABLE IF NOT EXISTS validation_runs(seq INTEGER PRIMARY KEY, project TEXT NOT NULL,
            generation INTEGER NOT NULL, checksum TEXT NOT NULL, author TEXT NOT NULL, checked TEXT NOT NULL,
            private INTEGER NOT NULL, counts TEXT NOT NULL, policy TEXT NOT NULL) STRICT;
        CREATE INDEX IF NOT EXISTS validation_project ON validation_runs(project,seq);
        CREATE TABLE IF NOT EXISTS visits(name TEXT, project TEXT, visits INTEGER, last TEXT,
            PRIMARY KEY(name,project));
        CREATE TABLE IF NOT EXISTS operations(seq INTEGER PRIMARY KEY, project TEXT, name TEXT,
            operation TEXT, changed TEXT, note TEXT);
        CREATE INDEX IF NOT EXISTS operation_order ON operations(project,seq);
        CREATE INDEX IF NOT EXISTS operation_time_order ON operations(project,changed,seq);
        CREATE TABLE IF NOT EXISTS work(project TEXT PRIMARY KEY, owner TEXT, base INTEGER,
            generation INTEGER, body BLOB, previous BLOB, started TEXT, saved TEXT);
        CREATE TABLE IF NOT EXISTS work_steps(seq INTEGER PRIMARY KEY,
            project TEXT NOT NULL REFERENCES work(project) ON DELETE CASCADE,
            direction TEXT NOT NULL, body BLOB NOT NULL) STRICT;
        CREATE INDEX IF NOT EXISTS steps_by_project ON work_steps(project,direction,seq);
        CREATE TABLE IF NOT EXISTS releases(project TEXT, version TEXT, revision TEXT,
            generation INTEGER, author TEXT, created TEXT, checksum TEXT,
            PRIMARY KEY(project,version), UNIQUE(project,revision)) STRICT;
        CREATE TABLE IF NOT EXISTS retired(project TEXT PRIMARY KEY, author TEXT,
            changed TEXT, note TEXT) STRICT;
        CREATE TABLE IF NOT EXISTS action_receipts(
            name TEXT NOT NULL, request_id TEXT NOT NULL, digest TEXT NOT NULL, reply TEXT NOT NULL,
            PRIMARY KEY(name, request_id)) STRICT;
        CREATE TABLE IF NOT EXISTS proposal_receipts(
            seq INTEGER PRIMARY KEY, project TEXT NOT NULL, identity TEXT NOT NULL, digest TEXT NOT NULL,
            submitted_by TEXT NOT NULL, received TEXT NOT NULL, receipt TEXT NOT NULL,
            UNIQUE(project, identity)) STRICT;
        CREATE TABLE IF NOT EXISTS proposal_reviews(
            submission INTEGER PRIMARY KEY REFERENCES proposal_receipts(seq), review TEXT NOT NULL) STRICT;
        CREATE TABLE IF NOT EXISTS archives(id TEXT PRIMARY KEY, project TEXT, owner TEXT,
            saved TEXT, label TEXT, body BLOB);
    """)


def log(db, key, user, op, note=""):
    db.execute("INSERT INTO operations VALUES(NULL,?,?,?,?,?)", (key, user, op, timestamp(), note))


def capacity(db, user):
    row = db.execute("SELECT role FROM capacities WHERE name=?", (user,)).fetchone()
    return row[0] if row else None


def role_for(assigned, grants):
    return assigned or ("Creator" if "editor" in grants.values() else "Reader")


def resolve(db, user, grants, assigned):
    role = role_for(assigned, grants)
    rules = {}
    for key, right, decision in db.execute("""
        SELECT project,capability,decision FROM permissions
        WHERE subject IN (?, 'Everyone') OR subject IN
        (SELECT '@'||team FROM members WHERE name=?)""", (user, user)):
        rules.setdefault(key, {}).setdefault(right, set()).add(decision)
    profiles = set()
    for key in set(grants) | set(rules):
        old = grants.get(key)
        if old == "reviewer":
            if "deny" in rules.get(key, {}).get("read", set()):
                grants.pop(key)
            continue
        def permitted(right, default):
            flags = rules.get(key, {}).get(right, set())
            return "deny" not in flags and (default or "allow" in flags)
        if not permitted("read", bool(old)):
            grants.pop(key, None)
            continue
        writer = role != "Reader" and permitted("write", old == "editor")
        grants[key] = "editor" if writer else "reader"
        if writer and permitted("profile", old == "editor" and assigned is None):
            profiles.add(key)
    return grants, profiles


def folders(db, user):
    return {k: dict(parent=p, title=t, owner=o) for k, p, t, o in db.execute(
        "SELECT * FROM folders WHERE owner IN ('',?) ORDER BY title", (user,))}


def shared(db):
    places = {"public": dict(title=tr("Shared"), parent="")}
    places.update({k: dict(parent=p, title=t) for k, p, t in db.execute(
        "SELECT id,parent,title FROM folders WHERE owner='' ORDER BY title")})
    links = list(db.execute("SELECT folder,project FROM shortcuts WHERE owner=''"))
    return places, links


def place_access(db, user):
    subjects = {user, "Everyone"} | {"@"+t for t, in db.execute(
        "SELECT team FROM members WHERE name=?", (user,))}
    grants, restricted = {}, set()
    for folder, key, subject, right, decision in db.execute(
            "SELECT folder,project,subject,capability,decision FROM place_permissions"):
        target = (folder, key, right)
        if decision == "allow":
            restricted.add(target)
        if subject in subjects:
            grants.setdefault(target, set()).add(decision)

    def permitted(folder, key="", right="browse", explicit=False):
        target = (folder, key, right)
        decisions = grants.get(target, set())
        return "deny" not in decisions and ("allow" in decisions or
                                            not explicit and target not in restricted)
    return permitted


def admin(db, user, data, office):
    if capacity(db, user) != "Administrator":
        raise Denied
    op = data["op"]
    users = [n for n, in db.execute("SELECT name FROM users ORDER BY name")]
    teams = dict(db.execute("SELECT id,title FROM teams ORDER BY title"))
    if op == "access":
        places, links = shared(db)
        return dict(places=places, links=links, placeRights=list(db.execute("SELECT * FROM place_permissions")),
                    users=users, teams=teams, members=list(db.execute("SELECT * FROM members")),
                    rights=list(db.execute("SELECT * FROM permissions")),
                    projects={p.id: p.name for p in office.store.catalog()[0]})
    attempt = retries.start(db, user, data)
    if attempt and attempt.previous:
        if op == "placePermission":
            places, links = shared(db)
            key = data["shortcut"]
            if data["folder"] not in places or key and (data["folder"], key) not in links:
                raise Denied
        return attempt.previous
    with db:
        if op == "team":
            name = data["title"].strip()
            if not name or len(name)>80 or name=="Everyone":
                raise ValueError(tr('Enter a group name up to 80 characters.'))
            if name in teams.values():
                raise ValueError(tr('A group with this name already exists. Check the group list.'))
            db.execute("INSERT INTO teams VALUES(?,?)", (uuid4().hex, name))
            log(db, "", user, op, name)
        elif op in ("permission", "placePermission"):
            place = op == "placePermission"
            subject, decision = data["subject"], data["decision"]
            right = data["placeRight" if place else "right"]
            valid = ("browse", "organise") if place else ("read", "write", "profile")
            if (subject not in users + ["Everyone"] + ["@" + t for t in teams]
                    or right not in valid or decision not in ("allow","deny","reset")):
                raise ValueError(tr('Check recipient and permission.'))
            if place:
                folder, key = data["folder"], data["shortcut"]
                places, links = shared(db)
                if folder not in places or key and (folder, key) not in links:
                    raise Denied
                db.execute("""DELETE FROM place_permissions WHERE folder=? AND project=?
                              AND subject=? AND capability=?""", (folder, key, subject, right))
                if decision != "reset":
                    db.execute("INSERT INTO place_permissions VALUES(?,?,?,?,?,?,?)",
                               (folder, key, subject, right, decision, user, timestamp()))
                log(db, key, user, op, " ".join((folder, subject, right, decision)))
                return retries.record(db, attempt, dict(saved=True))
            for key in set(data["projects"].split(",")):
                office.store.open(key)
                db.execute("DELETE FROM permissions WHERE project=? AND subject=? AND capability=?",
                           (key, subject, right))
                if decision != "reset":
                    db.execute("INSERT INTO permissions VALUES(?,?,?,?,?,?)",
                               (key, subject, right, decision, user, timestamp()))
                log(db, key, user, op, " ".join((subject, right, decision)))
        else:
            team = data["team"]
            if team not in teams:
                raise ValueError(tr('Select a group.'))
            if op == "removeTeam":
                db.execute("DELETE FROM members WHERE team=?", (team,))
                db.execute("DELETE FROM teams WHERE id=?", (team,))
                db.execute("DELETE FROM permissions WHERE subject=?", ("@"+team,))
                db.execute("DELETE FROM place_permissions WHERE subject=?", ("@"+team,))
            elif op == "join":
                if data["name"] not in users:
                    raise ValueError(tr('Select a user.'))
                db.execute("INSERT OR IGNORE INTO members VALUES(?,?)", (team, data["name"]))
            elif op == "leave":
                db.execute("DELETE FROM members WHERE team=? AND name=?", (team, data["name"]))
            else:
                raise Denied
            log(db, "", user, op, teams[team]+" "+data.get("name",""))
        return retries.record(db, attempt, dict(saved=True))


def catalogue(office, user, allowed, role, data):
    db, op = office.db, data["op"]
    tree = folders(db, user)
    permitted = place_access(db, user)
    visible = {"", "personal", "public"} | set(tree)
    visible = {k for k in visible if permitted(k) and permitted(tree.get(k, {}).get("parent", ""))}
    writable = set()
    if role in ROLES[2:]:
        for key in visible:
            parent = tree.get(key, {}).get("parent")
            if key == "":
                if "public" in visible and permitted("public", right="organise"):
                    writable.add(key)
            elif permitted(key, right="organise") and (not parent or permitted(parent, right="organise")):
                writable.add(key)
    if op == "catalogue":
        links, locked, movable = [], {}, []
        for f, k in db.execute("SELECT folder,project FROM shortcuts WHERE owner IN ('',?)", (user,)):
            if f not in visible or not permitted(f, k):
                continue
            if k in allowed:
                links.append((f,k))
                if f in writable and permitted(f, k, "organise"):
                    movable.append((f,k))
            elif permitted(f, k, explicit=True):
                locked[f] = locked.get(f, 0) + 1
        links.extend(("loose", k) for k in allowed - {k for _,k in links})
        frequent = [k for k, in db.execute("SELECT project FROM visits WHERE name=? ORDER BY visits DESC,last DESC",
                                         (user,)) if k in allowed][:8]
        system = {k:v for k,v in SYSTEM.items() if k != "public" or k in visible}
        return dict(system=labels(system), folders={k:v for k,v in tree.items() if k in visible},
                    writable=sorted(writable), movable=movable, locked=locked, links=links, frequent=frequent)
    folder = data["folder"]
    if folder not in writable:
        raise Denied
    owner = user if folder=="personal" else tree.get(folder,{}).get("owner","")
    with db:
        if op in ("folder", "renameFolder"):
            title = data["title"].strip()
            if op == "renameFolder" and folder not in tree:
                raise Denied
            if (op == "folder" and tree.get(folder,{}).get("parent")) or not title or len(title)>80:
                raise ValueError(tr('Only the root and one subfolder level are supported. Maximum name length 80 chars.'))
            parent = folder if op == "folder" else tree[folder]["parent"]
            attempt = retries.start(db, user, data)
            if attempt and attempt.previous:
                if attempt.previous["id"] not in visible:
                    raise Denied
                return attempt.previous
            if db.execute("""SELECT 1 FROM folders WHERE parent=? AND title=? AND owner=? AND id<>?""",
                          (parent, title, owner, folder)).fetchone():
                raise ValueError(tr("A folder with this name already exists."))
            if op == "renameFolder":
                db.execute("UPDATE folders SET title=? WHERE id=?", (title, folder))
                log(db, "", user, op, tree[folder]["title"]+" → "+title)
                return retries.record(db, attempt, dict(id=folder))
            folder_id = uuid4().hex
            db.execute("INSERT INTO folders VALUES(?,?,?,?)", (folder_id, folder, title, owner))
            log(db, "", user, op, title)
            return retries.record(db, attempt, dict(id=folder_id))
        if op == "removeFolder":
            if folder not in tree:
                raise Denied
            if db.execute("SELECT 1 FROM folders WHERE parent=? UNION SELECT 1 FROM shortcuts WHERE folder=?",
                          (folder,folder)).fetchone():
                raise ValueError(tr('Move shortcuts and subfolders first.'))
            db.execute("DELETE FROM place_permissions WHERE folder=?", (folder,))
            db.execute("DELETE FROM folders WHERE id=?", (folder,))
            log(db, "", user, op, tree[folder]["title"])
        else:
            key = data["project"]
            if key not in allowed or not folder or not permitted(folder,key) or not permitted(folder,key,"organise"):
                raise Denied
            if op == "link":
                attempt = retries.start(db, user, data)
                if attempt and attempt.previous:
                    return attempt.previous
            if op in ("unlink","move"):
                old = data["source"] if op=="move" else folder
                if old not in writable or not permitted(old,key) or not permitted(old,key,"organise"):
                    raise Denied
                if op == "move" and db.execute(
                        "SELECT 1 FROM shortcuts WHERE folder=? AND project=? AND owner=?",
                        (folder,key,owner)).fetchone():
                    raise ValueError(tr("This shortcut already exists."))
                if not db.execute("DELETE FROM shortcuts WHERE folder=? AND project=? AND owner IN ('',?)",
                                  (old,key,user)).rowcount:
                    raise ValueError(tr('Shortcut already moved.'))
                if op == "move":
                    if owner and db.execute("SELECT 1 FROM place_permissions WHERE folder=? AND project=?",
                                            (old,key)).fetchone():
                        raise ValueError(tr("Remove shortcut permissions before moving to a personal folder."))
                    db.execute("""DELETE FROM place_permissions WHERE folder=? AND project=?
                                  AND (subject, capability) IN (
                                      SELECT subject, capability FROM place_permissions
                                      WHERE folder=? AND project=?)""",
                               (folder, key, old, key))
                    db.execute("UPDATE place_permissions SET folder=? WHERE folder=? AND project=?",
                               (folder,old,key))
                else:
                    db.execute("DELETE FROM place_permissions WHERE folder=? AND project=?", (old,key))
            if op in ("link","move"):
                db.execute("INSERT OR IGNORE INTO shortcuts VALUES(?,?,?)", (folder,key,owner))
            log(db, key, user, op, folder)
            if op == "link":
                return retries.record(db, attempt, dict(saved=True))
    return dict(saved=True)
