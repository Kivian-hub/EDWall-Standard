"""Bounded local records for rejected Server requests, independent of the project store."""
from contextlib import closing
from datetime import datetime, timezone
import logging
import re
import secrets
import sqlite3
import time

from src.i18n import language
from src.support.ru import LABELS
from src.version import VERSION


LOG = logging.getLogger(__name__)
LIMIT = 1000
NUMBER = re.compile(r"[0-9]{6}-[0-9]{6}-[0-9]{6}")
REASONS = {
    400: "Invalid request", 403: "Access denied", 408: "Request timed out",
    409: "Changes conflict", 422: "Validation failed", 500: "Storage unavailable",
}
# These fixed keys are the only request values eligible for storage.
ACTIONS = {
    "request": "Check request", "file": "Receive file",
    "list": "List projects", "open": "Open project", "version": "Check project version",
    "switchLanguage": "Change language", "redeem": "Sign in", "resume": "Resume session",
    "demo": "Create sample", "preview": "Preview changes", "edit": "Save changes",
    "totals": "Count records", "attachments": "List attachments", "attachment": "Read attachment",
    "attach": "Add attachment", "detach": "Remove attachment", "jobs": "List background jobs",
    "jobStart": "Start background job", "cancel": "Cancel operation",
    "viewFile": "Open export", "convertFile": "Convert export", "copyFile": "Copy export",
    "compareFiles": "Compare exports", "ismPreview": "Preview import", "ismApply": "Apply import",
    "export": "Export publication", "inventory": "List export contents",
    "diagnose": "Review validation", "validate": "Validate project", "preflight": "Check export",
    "favourites": "Manage favourites", "selectionReport": "Export favourites",
    "card": "Open library record", "library": "Browse library", "suggest": "Review suggestions",
    "compare": "Compare rules", "access": "Review access", "permission": "Change permissions",
    "placePermission": "Change folder permissions", "team": "Create group", "join": "Add member",
    "leave": "Remove member", "removeTeam": "Remove group", "catalogue": "Browse catalogue",
    "move": "Move shortcut", "link": "Create shortcut", "unlink": "Remove shortcut",
    "folder": "Create folder", "renameFolder": "Rename folder", "removeFolder": "Remove folder",
    "archive": "Open saved work", "composition": "Review composition",
    "composePreview": "Preview composition", "composeSave": "Apply composition",
    "composeCopy": "Copy composition", "historyPage": "Read history",
    "retireStandard": "Retire standard", "tagRelease": "Label publication",
    "maturity": "Change maturity", "nameTest": "Check name", "unitConversion": "Convert units",
    "relationships": "Review relationships", "editions": "Compare publications",
    "inspect": "Inspect rule", "matrixReport": "Export matrix",
    "requirementPreview": "Check sample", "review": "Request review", "approved": "Approve revision",
    "returned": "Return revision", "published": "Publish revision", "take": "Check out",
    "saveWork": "Save draft", "accept": "Check in", "undo": "Undo change", "redo": "Redo change",
    "discard": "Discard draft", "recover": "Recover draft", "create": "Create project",
    "plan": "Preview project changes", "apply": "Apply project changes",
    "proposalSubmit": "Submit proposal", "proposalsList": "List proposals",
}


def label(text):
    return LABELS[text] if language() == "ru" else text


def record(root, operation, status):
    """Return a reference only after commit. Failure must preserve the original response."""
    if root is None or status not in REASONS:
        return None
    path = root / "support.sqlite"
    if operation not in ACTIONS:
        operation = "request"
    number = "-".join(f"{secrets.randbelow(1_000_000):06}" for _ in range(3))
    try:
        if path.is_symlink():
            return None
        with closing(sqlite3.connect(path, timeout=0.5)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts(
                number TEXT PRIMARY KEY, created INTEGER NOT NULL, version TEXT NOT NULL,
                operation TEXT NOT NULL, status INTEGER NOT NULL) STRICT""")
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?)",
                       (number, int(time.time()), VERSION, operation, status))
            db.execute("""DELETE FROM receipts WHERE rowid <= (
                SELECT rowid FROM receipts ORDER BY rowid DESC LIMIT 1 OFFSET ?)""", (LIMIT,))
    except (OSError, sqlite3.Error):
        LOG.warning("Cannot save a local support reference")
        return None
    return number


def reference(number):
    return label("Reference number") + " · " + number


def lookup(root, number):
    """Operator-only lookup. Never open or create a project or print arbitrary stored text."""
    path = root / "support.sqlite"
    missing = label("No matching reference. Check the number and server folder.")
    if not NUMBER.fullmatch(number) or path.is_symlink() or not path.is_file():
        raise ValueError(missing)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        row = db.execute("SELECT created,version,operation,status FROM receipts WHERE number=?",
                         (number,)).fetchone()
    if row is None:
        raise ValueError(missing)
    created, version, operation, status = row
    if (not isinstance(created, int) or not 0 <= created <= 253402300799
            or not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4}){2}(?:-rc\.[0-9]{1,4})?", version)
            or operation not in ACTIONS or status not in REASONS):
        raise ValueError(missing)
    date = datetime.fromtimestamp(created, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return "\n".join(("EDWall-Standard Server " + version, reference(number),
                      label("Time") + " · " + date, label("Action") + " · " + label(ACTIONS[operation]),
                      label("Reason") + " · " + label(REASONS[status])))
