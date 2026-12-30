"""Private checkouts. The committed project is replaced only on acceptance."""
from src.i18n import tr
from contextlib import contextmanager
import os
from tempfile import TemporaryDirectory
from uuid import uuid4

from src.adapters.projects import ProjectStore, connection, timestamp
from src.server import retries
from src.server.access import Denied
from src.server.catalogue import log


def listing(db, keys):
    """Fetch just the lock summary and archive flag for visible projects."""
    result = {}
    for offset in range(0, len(keys), 400):
        batch = keys[offset:offset + 400]
        values = ",".join("(?)" for _ in batch)
        rows = db.execute(f"""
            WITH requested(project) AS (VALUES {values})
            SELECT requested.project, w.project IS NOT NULL, w.owner, w.generation, r.project IS NOT NULL
            FROM requested
            LEFT JOIN work AS w USING(project)
            LEFT JOIN retired AS r USING(project)
        """, batch)
        for key, locked, owner, generation, retired in rows:
            lock = dict(owner=owner, generation=generation) if locked else None
            result[key] = lock, bool(retired)
    return result


def status(office, key):
    row = office.db.execute("""
        SELECT owner, base, generation, started, saved, previous IS NOT NULL,
               EXISTS(SELECT 1 FROM work_steps WHERE project=work.project AND direction='redo')
        FROM work WHERE project=?
    """, (key,)).fetchone()
    if not row:
        return None
    owner, base, generation, started, saved, undo, redo = row
    return dict(redo=bool(redo), owner=owner, base=base, generation=generation, started=started,
                saved=saved, undo=bool(undo))


@contextmanager
def copy(office, key, body):
    with TemporaryDirectory(dir=office.root) as folder:
        store = ProjectStore(folder)
        path = store.path(key)
        path.write_bytes(body)
        yield store


def push(db, key, direction, body):
    if body is not None:
        db.execute("INSERT INTO work_steps VALUES(NULL,?,?,?)", (key, direction, body))


def pop(db, key, direction):
    step = db.execute("""SELECT seq,body FROM work_steps WHERE project=? AND direction=?
                         ORDER BY seq DESC LIMIT 1""", (key, direction)).fetchone()
    if step:
        db.execute("DELETE FROM work_steps WHERE seq=?", (step[0],))
        return step[1]


def checkout(office, key, user, op, data, lock, administrator):
    db = office.db
    project = office.store.open(key)
    generation = data["generation"]
    if op == "take":
        if lock or generation != project.generation:
            raise ValueError(tr('Standard busy or changed. Refresh catalogue.'))
        now = timestamp()
        with db:
            db.execute("INSERT INTO work VALUES(?,?,?,?,?,NULL,?,?)",
                       (key,user,generation,generation,office.store.path(key).read_bytes(),now,now))
            log(db,key,user,op)
        return dict(saved=True)
    if not lock or (lock["owner"] != user and not (administrator and op=="recover")):
        raise Denied
    if generation != lock["generation"]:
        raise ValueError(tr('Change set changed. Refresh.'))
    note = data.get("reason","").strip()
    body, previous = db.execute("SELECT body,previous FROM work WHERE project=?", (key,)).fetchone()
    changed = project.generation != lock["base"]
    if changed and op not in ("accept", "discard", "recover"):
        raise ValueError(tr("Change set base changed. Complete check-in or save separately."))
    with db:
        if op == "saveWork":
            attempt = retries.start(db, user, data, checkout=lock["started"])
            if attempt and attempt.previous:
                return attempt.previous
            db.execute("UPDATE work SET saved=? WHERE project=?", (timestamp(),key))
            retries.record(db, attempt, dict(saved=True))
        elif op in ("undo", "redo"):
            if op == "undo":
                if not previous:
                    raise ValueError(tr('Nothing to undo.'))
                push(db, key, "redo", body)
                target, previous = previous, pop(db, key, "undo")
            else:
                target = pop(db, key, "redo")
                if not target:
                    raise ValueError(tr("Nothing to redo."))
                push(db, key, "undo", previous)
                previous = body
            with copy(office,key,target) as stage:
                with connection(stage.path(key)) as conn, conn:
                    # Avoid reusing the cancelled command's concurrency token.
                    conn.execute("UPDATE project SET generation=?, modified=?", (generation+1,timestamp()))
                db.execute("UPDATE work SET generation=?,body=?,previous=?,saved=? WHERE project=?",
                           (generation+1,stage.path(key).read_bytes(),previous,timestamp(),key))
        elif op in ("discard","recover","accept"):
            if op=="recover" and (not administrator or not note):
                raise ValueError(tr('Name the saved change set to unlock.'))
            if changed and office.store.path(key).read_bytes()==body:
                # Recovery after interruption between the file replacement and the DB commit.
                op = "accept"
            elif op=="accept" and generation!=lock["base"]:
                path = office.store.path(key)
                if changed:
                    raise ValueError(tr('Base changed. Save separately for comparison.'))
                with copy(office,key,body) as stage:
                    from src.server.composition import guard
                    stage.open(key)
                    guard(office, key, stage.read_standard(key))
                    stage.read_standard(key).validate_classes(stage.read_classes(key))
                    with stage.path(key).open("rb+") as stream:
                        os.fsync(stream.fileno())
                    os.replace(stage.path(key),path)
            if op!="discard" and (generation!=lock["base"] or op=="recover"):
                db.execute("INSERT INTO archives VALUES(?,?,?,?,?,?)",
                           (uuid4().hex,key,lock["owner"],timestamp(),note or "Accepted",body))
            db.execute("DELETE FROM work WHERE project=?", (key,))
        else:
            raise Denied
        log(db,key,user,op,note)
    return dict(saved=True)


@contextmanager
def session(office, key, user, active, op):
    if not active or op=="version":
        yield office.store
        return
    db = office.db
    body, = db.execute("SELECT body FROM work WHERE project=?", (key,)).fetchone()
    with copy(office,key,body) as stage:
        yield stage
        if op in ("apply","edit","composeSave"):
            with db:
                db.execute("DELETE FROM work_steps WHERE project=? AND direction='redo'", (key,))
                db.execute("""INSERT INTO work_steps(project,direction,body)
                              SELECT project,'undo',previous FROM work
                              WHERE project=? AND previous IS NOT NULL""", (key,))
                db.execute("UPDATE work SET previous=body,body=?,generation=?,saved=? WHERE project=?",
                           (stage.path(key).read_bytes(),stage.open(key).generation,timestamp(),key))
                log(db,key,user,op)
