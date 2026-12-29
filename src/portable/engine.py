"""The Standard service in one browser worker and its private virtual filesystem."""

import base64
from binascii import Error as BinaryError
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from src.adapters.backup import verify
from src.adapters.projects import ProjectError
from src.adapters.revisions import events_for, status as revision_status
from src.i18n import tr, using_language
from src.portable.desktop_history import import_history
from src.server.access import Denied, exclusive
from src.server.service import Conflict, Service, allowed


PROJECT_FILE = re.compile(r"([0-9a-f]{32})\.soma\.sqlite")
SIDECAR = ".tectum-portable.sqlite"
IDENTITIES = {"portable": "Creator", "portable-reviewer": "Reader"}


def decode_files(files):
    if not isinstance(files, list):
        raise ValueError(tr("Select a local folder or file."))
    decoded = {}
    for file in files:
        name = file["name"]
        if (name != SIDECAR and not PROJECT_FILE.fullmatch(name)) or name in decoded:
            raise ValueError(tr("Invalid project ID."))
        body = base64.b64decode(file["bytes"], validate=True)
        if not body.startswith(b"SQLite format 3\x00"):
            raise ValueError(tr("Project database integrity failure."))
        decoded[name] = body
    return decoded


def envelope(status, body, **fields):
    return json.dumps(dict(status=status, body=body, **fields), ensure_ascii=False)


def install_virtual_project(source, target):
    # The worker's virtual filesystem has one writer and no hard links.
    if target.exists():
        raise FileExistsError(target)
    source.rename(target)


class Workspace:
    """Open and close a private Office without running an HTTP listener."""

    def __init__(self, files):
        self.lifecycle = ExitStack()
        try:
            self.root = Path(self.lifecycle.enter_context(TemporaryDirectory(prefix="standard-portable-")))
            self.access = self.root / "access.sqlite"
            if SIDECAR in files:
                self.access.write_bytes(files[SIDECAR])
                with closing(sqlite3.connect(self.access.as_uri() + "?mode=ro", uri=True)) as db:
                    db.execute("PRAGMA trusted_schema=OFF")
                    if (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                            or db.execute("PRAGMA foreign_key_check").fetchone()
                            or not {name for name, in db.execute("SELECT name FROM users")} <= IDENTITIES.keys()):
                        raise ValueError(tr("Project database integrity failure."))
            self.office = self.lifecycle.enter_context(exclusive(self.root))
            self.office.db.execute("PRAGMA trusted_schema=OFF")
            with self.office.db as db:
                # The folder is authoritative. A moved model can return with its history.
                db.execute("DELETE FROM grants")
                db.execute("""CREATE TABLE IF NOT EXISTS portable_bases(
                    project TEXT PRIMARY KEY REFERENCES work(project) ON DELETE CASCADE,
                    digest BLOB NOT NULL) STRICT""")
            self.office.desktop = True
            self.office.install_project = install_virtual_project
            self.service = Service(self.office)
            self.tokens = {}
            for name, role in IDENTITIES.items():
                existing = self.office.db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone()
                self.tokens[name] = self.office.issue(name, rotate=bool(existing))
                self.office.set_role(name, role)
            self.projects = {}
            for name, body in files.items():
                match = PROJECT_FILE.fullmatch(name)
                if match:
                    key = match[1]
                    self.office.store.path(key).write_bytes(body)
                    verify(self.office.store, key)
                    self.add_grants(key)
                    self.projects[name] = sha256(body).digest()
                    self.remember_legacy_base(key, self.projects[name])
            # Reopening rotates the internal identities only in memory. The browser
            # must not rewrite an otherwise unchanged project folder on open.
            self.last_access = sha256(self.access.read_bytes()).digest()
        except sqlite3.DatabaseError as exc:
            self.lifecycle.close()
            raise ProjectError(tr("Project database integrity failure.")) from exc
        except BaseException:
            self.lifecycle.close()
            raise

    def close(self):
        self.lifecycle.close()

    def add_grants(self, key):
        self.office.grant(key, "portable", "editor")
        self.office.grant(key, "portable-reviewer", "reviewer")

    def remember_legacy_base(self, key, digest):
        # Legacy checkout workspaces saved the base in the oldest undo step or previous.
        with self.office.db as db:
            row = db.execute("""SELECT COALESCE(
                (SELECT body FROM work_steps WHERE project=? AND direction='undo' ORDER BY seq LIMIT 1),
                previous,body), base, generation, previous IS NULL
                FROM work WHERE project=? AND NOT EXISTS(
                    SELECT 1 FROM portable_bases WHERE project=?)""", (key, key, key)).fetchone()
            if row:
                original, base, generation, no_previous = row
                # A full undo rewrote the working generation and timestamp.
                if not no_previous or generation == base:
                    digest = sha256(original).digest()
                db.execute("INSERT INTO portable_bases VALUES(?,?)", (key, digest))

    def request(self, data):
        if not isinstance(data, dict) or any(
                type(value) is not (int if key == "generation" else str)
                or (isinstance(value, str) and ("\0" in value or any(
                    0xd800 <= ord(c) <= 0xdfff for c in value)))
                for key, value in data.items()):
            raise TypeError("Invalid request fields.")
        op = data["op"]
        if op in ("totals", "attachments", "attachment", "attach", "detach", "jobs", "jobStart"):
            raise ValueError(tr("Collaboration features are available in Server only."))
        if op == "accept":
            key = data["project"]
            saved = self.office.db.execute(
                "SELECT digest FROM portable_bases WHERE project=?", (key,)).fetchone()
            if saved and saved[0] != self.projects.get(f"{key}.soma.sqlite"):
                raise Conflict(tr("Checkout base changed. Restore the original model copy before check-in."))
        # One operator performs both steps explicitly in Portable. Preserve the
        # standard's workflow and reviewer/author audit identities.
        identity = "portable-reviewer" if op in ("approved", "returned") else "portable"
        result = self.service.request(self.tokens[identity], data)
        if op == "take":
            key = data["project"]
            with self.office.db as db:
                db.execute("INSERT INTO portable_bases VALUES(?,?)",
                           (key, self.projects[f"{key}.soma.sqlite"]))
        for path in self.office.store.folder.glob("*.soma.sqlite"):
            if path.name not in self.projects:
                self.add_grants(PROJECT_FILE.fullmatch(path.name)[1])
        if op == "open" and not result.get("reference") and result.get("role") == "editor":
            item = self.office.store.open(result["id"])
            state, _ = revision_status(events_for(self.office.store, item), item.generation)
            result["actions"].extend(action for action in allowed("reviewer", state)
                                     if action not in result["actions"])
        return result

    def changes(self):
        changed = []
        for path in sorted(self.office.store.folder.glob("*.soma.sqlite")):
            body = path.read_bytes()
            digest = sha256(body).digest()
            if self.projects.get(path.name) != digest:
                changed.append(dict(name=path.name, bytes=base64.b64encode(body).decode("ascii")))
                self.projects[path.name] = digest
        body = self.access.read_bytes()
        digest = sha256(body).digest()
        if digest != self.last_access:
            changed.append(dict(name=SIDECAR, bytes=base64.b64encode(body).decode("ascii")))
            self.last_access = digest
        return changed


_workspace = None


def dispatch(message_json):
    """Send plain JSON across the worker boundary, with base64 for files."""
    try:
        message = json.loads(message_json)
        with using_language(message.get("language", "en")):
            try:
                return command(message)
            except Denied:
                return envelope(403, dict(error=tr("Access denied. Check your key and permissions.")))
            except Conflict as exc:
                return envelope(409, dict(error=str(exc)))
            except (KeyError, IndexError, TypeError, UnicodeError, BinaryError, json.JSONDecodeError):
                return envelope(400, dict(error=tr("Check request fields.")))
            except (ValueError, ProjectError) as exc:
                return envelope(422, dict(error=str(exc)))
            except sqlite3.IntegrityError:
                return envelope(422, dict(error=tr("Duplicate code or broken model references.")))
            except (OSError, sqlite3.Error):
                return envelope(500, dict(error=tr("Storage error.")))
    except (ValueError, AttributeError, TypeError):
        return envelope(400, dict(error=tr("Check request fields.")))


def command(message):
    global _workspace
    mode = message["command"]
    if mode == "readSource":
        # The link viewer never opens an editor, creates a user or acquires a grant.
        from src.portable.source import read_source
        return envelope(200, read_source(message))
    if mode == "close":
        if _workspace is not None:
            _workspace.close()
            _workspace = None
        return envelope(200, {})
    if mode == "open":
        files = message.get("files")
        if files is None:
            files = [dict(name=message["name"], bytes=message["database"])]
        retry = Workspace(decode_files(files))
        try:
            result = retry.request(dict(op="list"))
        except BaseException:
            retry.close()
            raise
        if _workspace is not None:
            _workspace.close()
        _workspace = retry
        result["project"] = next((item["id"] for item in result["projects"]), None)
        return envelope(200, result)
    if mode == "new" and _workspace is None:
        _workspace = Workspace({})
    if _workspace is None:
        raise ValueError(tr("Select a local folder or file."))
    if mode == "importDesktopHistory":
        database = base64.b64decode(message["database"], validate=True)
        project_ids = (name.removesuffix(".soma.sqlite") for name in _workspace.projects)
        result = import_history(_workspace.office, project_ids, database)
        return envelope(200, result, files=_workspace.changes())
    if mode == "new":
        data = dict(op="create", name=message["name"], code=message.get("code", ""),
                    description=message.get("description", ""))
    elif mode == "api":
        data = message["data"]
    else:
        raise ValueError(tr("Check request fields."))
    result = _workspace.request(data)
    extra = {}
    if isinstance(result, bytes):
        result = base64.b64encode(result).decode("ascii")
        extra["binary"] = True
    changed = _workspace.changes()
    if changed:
        extra["files"] = changed
    return envelope(200, result, **extra)
