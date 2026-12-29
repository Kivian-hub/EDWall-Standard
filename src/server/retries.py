"""Durable acknowledgements for explicit retries within one installation and user."""
from dataclasses import dataclass
from hashlib import sha256
import json
import re

from src.adapters.projects import ProjectError
from src.i18n import tr


class Conflict(ProjectError):
    pass


@dataclass(frozen=True)
class Attempt:
    user: str
    key: str
    digest: str
    previous: dict | None


def invalid_key():
    return ValueError(tr("Check the request identifier and try again."))


def start(db, user, data, *, checkout=None):
    """Call only after checking current permissions. Omission always means a new action."""
    if "operationId" not in data:
        return None
    key = data["operationId"]
    if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}", key):
        raise invalid_key()
    body = {k: v for k, v in data.items() if k not in ("operationId", "cancelId")}
    encoded = json.dumps([body, checkout], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = sha256(encoded.encode()).hexdigest()
    row = db.execute("SELECT digest,reply FROM action_receipts WHERE name=? AND request_id=?",
                     (user, key)).fetchone()
    if row and row[0] != digest:
        raise Conflict(tr("This request was already used for a different action. Check the result and start again."))
    return Attempt(user, key, digest, json.loads(row[1]) if row else None)


def record(db, attempt, reply):
    """Persist only a small acknowledgement inside the transaction that made the change."""
    if attempt is not None:
        db.execute("INSERT INTO action_receipts VALUES(?,?,?,?)",
                   (attempt.user, attempt.key, attempt.digest, json.dumps(reply, ensure_ascii=False)))
    return reply

