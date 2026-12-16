"""Private checkouts. The committed project is replaced only on acceptance."""
from src.i18n import tr
from contextlib import contextmanager
import os
from tempfile import TemporaryDirectory
from uuid import uuid4

from src.adapters.projects import ProjectStore, connection, timestamp
from src.server.access import Denied
from src.server.catalogue import log


def status(office, key):
    db = office.db
    row = db.execute("""SELECT owner,base,generation,started,saved,previous IS NOT NULL
                        FROM work WHERE project=?""", (key,)).fetchone()
    if not row:
        return None
    owner, base, generation, started, saved, undo = row
    return dict(owner=owner, base=base, generation=generation, started=started,
                saved=saved, undo=bool(undo))


@contextmanager
def copy(office, key, body):
    with TemporaryDirectory(dir=office.root) as folder:
        store = ProjectStore(folder)
        path = store.path(key)
        path.write_bytes(body)
        yield store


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
    with db:
        if op == "saveWork":
            db.execute("UPDATE work SET saved=? WHERE project=?", (timestamp(),key))
        elif op == "undo":
            if not previous:
                raise ValueError(tr('Nothing to undo.'))
            with copy(office,key,previous) as stage:
                with connection(stage.path(key)) as conn, conn:
                    # Avoid reusing the cancelled command's concurrency token.
                    conn.execute("UPDATE project SET generation=?, modified=?", (generation+1,timestamp()))
                db.execute("UPDATE work SET generation=?,body=?,previous=NULL,saved=? WHERE project=?",
                           (generation+1,stage.path(key).read_bytes(),timestamp(),key))
        elif op in ("discard","recover","accept"):
            if op=="recover" and (not administrator or not note):
                raise ValueError(tr('Name the saved change set to unlock.'))
            if project.generation!=lock["base"] and office.store.path(key).read_bytes()==body:
                # Recovery after interruption between the file replacement and the DB commit.
                op = "accept"
            if op=="accept" and generation!=lock["base"]:
                path = office.store.path(key)
                if project.generation!=lock["base"] and path.read_bytes()!=body:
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
                           (uuid4().hex,key,lock["owner"],timestamp(),note or "Принято",body))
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
                db.execute("UPDATE work SET previous=body,body=?,generation=?,saved=? WHERE project=?",
                           (stage.path(key).read_bytes(),stage.open(key).generation,timestamp(),key))
                log(db,key,user,op)
