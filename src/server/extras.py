"""Project totals, text attachments and calculation history.

These records live in the local office database, separate from the published
model. Portable keeps it in the project folder and Server includes it in backups.
"""
from hashlib import sha256 as _sha256
import json
import secrets
import threading

from src.adapters.projects import timestamp
from src.server import retries
from src.i18n import tr


JOB_KINDS = ("totals",)
ATTACHMENT_NAME_LIMIT = 120
ATTACHMENT_BYTES_LIMIT = 40000
ATTACHMENT_COUNT_LIMIT = 200
ATTACHMENT_TOTAL_BYTES_LIMIT = 4 * 1024 * 1024
MAX_ACTIVE_JOBS = 8
_JOB_SLOTS = threading.BoundedSemaphore(MAX_ACTIVE_JOBS)


def totals(office, key):
    project = office.store.open(key)
    model = office.store.read_standard(key)
    catalog = office.store.read_classes(key)
    counts = {
        "classes": len(catalog.classes),
        "attributes": len(model.attributes),
        "requirements": len(model.requirements),
        "documents": len(model.documents),
        "rules": len(model.rules),
        "profiles": len(model.profiles),
        "definitions": len(model.definitions),
    }
    return dict(project=key, generation=project.generation, counts=counts,
                total=sum(counts.values()))


def list_attachments(office, key):
    rows = office.db.execute(
        "SELECT id,name,size,sha256,author,created FROM attachments "
        "WHERE project=? ORDER BY created,id", (key,)).fetchall()
    return dict(items=[dict(id=r[0], name=r[1], size=r[2], sha256=r[3],
                            author=r[4], created=r[5]) for r in rows])


def read_attachment(office, key, ident):
    row = office.db.execute(
        "SELECT id,name,size,sha256,author,created,content FROM attachments "
        "WHERE project=? AND id=?", (key, ident)).fetchone()
    if row is None:
        raise ValueError(tr("Unknown attachment."))
    return dict(id=row[0], name=row[1], size=row[2], sha256=row[3], author=row[4],
                created=row[5], content=row[6])


def add_attachment(office, key, user, data):
    name = (data.get("name") or "").strip()
    content = data.get("content") or ""
    if not name or len(name) > ATTACHMENT_NAME_LIMIT:
        raise ValueError(tr("Enter an attachment name up to 120 characters."))
    raw = content.encode("utf-8")
    if len(raw) > ATTACHMENT_BYTES_LIMIT:
        raise ValueError(tr("The attachment is too large."))
    attempt = retries.start(office.db, user, data)
    if attempt and attempt.previous:
        if not office.db.execute("SELECT 1 FROM attachments WHERE project=? AND id=?",
                                 (key, attempt.previous["id"])).fetchone():
            raise retries.Conflict(tr("The attachment is no longer available. Refresh the list."))
        return attempt.previous
    ident = secrets.token_hex(12)
    created = timestamp()
    digest = _sha256(raw).hexdigest()
    with office.db:
        count, used = office.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(size), 0) FROM attachments WHERE project=?",
            (key,)).fetchone()
        if count >= ATTACHMENT_COUNT_LIMIT or used + len(raw) > ATTACHMENT_TOTAL_BYTES_LIMIT:
            raise ValueError(tr("The project attachment limit has been reached."))
        office.db.execute(
            "INSERT INTO attachments(id,project,name,size,sha256,content,author,created) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (ident, key, name, len(raw), digest, content, user, created))
        result = dict(id=ident, name=name, size=len(raw), sha256=digest, author=user, created=created)
        return retries.record(office.db, attempt, result)


def remove_attachment(office, key, ident):
    with office.db:
        changed = office.db.execute(
            "DELETE FROM attachments WHERE project=? AND id=?", (key, ident)).rowcount
    if not changed:
        raise ValueError(tr("Unknown attachment."))
    return dict(deleted=True)


def _one_job(row):
    return dict(id=row[0], project=row[1], kind=row[2], state=row[3], author=row[4],
                created=row[5], finished=row[6],
                result=json.loads(row[7]) if row[7] else None, error=row[8])


def list_jobs(office, key):
    rows = office.db.execute(
        "SELECT id,project,kind,state,author,created,finished,result,error "
        "FROM jobs WHERE project=? ORDER BY created DESC, id DESC LIMIT 100",
        (key,)).fetchall()
    return dict(items=[_one_job(row) for row in rows])


def _saved_job(office, key, ident):
    row = office.db.execute(
        "SELECT id,project,kind,state,author,created,finished,result,error "
        "FROM jobs WHERE project=? AND id=?", (key, ident)).fetchone()
    if row is None:
        raise ValueError(tr("Unknown background job."))
    return _one_job(row)


def _run_job(service, token, key, ident):
    # Recheck the same permissions as an interactive totals request.
    with service.lock:
        office = service.office
        try:
            with office.db:
                office.db.execute("UPDATE jobs SET state='running' WHERE id=?", (ident,))
            result = service.request(token, dict(op="totals", project=key))
            with office.db:
                office.db.execute(
                    "UPDATE jobs SET state='done', finished=?, result=? WHERE id=?",
                    (timestamp(), json.dumps(result, ensure_ascii=False), ident))
        except Exception as exc:  # recorded for the polling client
            with office.db:
                office.db.execute(
                    "UPDATE jobs SET state='error', finished=?, error=? WHERE id=?",
                    (timestamp(), str(exc)[:1000], ident))


def _thread_job(service, token, key, ident):
    try:
        _run_job(service, token, key, ident)
    finally:
        _JOB_SLOTS.release()


def start_job(service, token, key, user, data):
    kind = data.get("kind") or ""
    if kind not in JOB_KINDS:
        raise ValueError(tr("Unknown background job."))
    attempt = retries.start(service.office.db, user, data)
    if attempt and attempt.previous:
        if service.run_jobs_inline:
            return _saved_job(service.office, key, attempt.previous["id"])
        return attempt.previous
    if not service.run_jobs_inline and not _JOB_SLOTS.acquire(blocking=False):
        raise ValueError(tr("Too many background jobs are running."))
    ident = secrets.token_hex(12)
    created = timestamp()
    try:
        with service.office.db:
            service.office.db.execute(
                "INSERT INTO jobs(id,project,kind,state,author,created) VALUES(?,?,?,?,?,?)",
                (ident, key, kind, "queued", user, created))
            job = dict(id=ident, project=key, kind=kind, state="queued", author=user,
                       created=created, finished=None, result=None, error=None)
            retries.record(service.office.db, attempt, job)
        if service.run_jobs_inline:
            _run_job(service, token, key, ident)
            return _saved_job(service.office, key, ident)
        threading.Thread(target=_thread_job, args=(service, token, key, ident),
                         daemon=True, name="standard-job-" + ident).start()
    except Exception:
        if not service.run_jobs_inline:
            _JOB_SLOTS.release()
        raise
    return job


def recover_jobs(office):
    with office.db:
        office.db.execute(
            "UPDATE jobs SET state='error', finished=?, error=? "
            "WHERE state IN ('queued','running')",
            (timestamp(), tr("Server restarted before the job completed.")))
