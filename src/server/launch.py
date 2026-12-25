"""Run loopback editors with one-use tickets for demo and standalone Desktop sessions."""
from src.i18n import tr
from contextlib import contextmanager
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import time

from src.adapters.backup import transfer
from src.server.access import Denied, exclusive
from src.server.http import listen
from src.server.snapshot import check

ROLES = {"editor": 'Editor', "reviewer": 'Reviewer', "reader": 'Reader'}


def prepare_demo(root, seed):
    if root.exists():
        return
    with tempfile.TemporaryDirectory(dir=root.parent) as folder:
        stage = Path(folder) / "demo"
        stage.mkdir()
        with exclusive(stage) as office:
            key = transfer(seed, office.store).id
            for role in ROLES:
                office.issue(role)
                office.grant(key, role, role)
            (stage / "demo.id").write_text(key, encoding="ascii")
        stage.rename(root)


class LocalLogin:
    """Exchange a short-lived, single-use fragment for a key kept in page memory."""
    def __init__(self, service, office, roles=ROLES, project=None, opened=None):
        self.service = service
        self.tokens = {role: office.issue(role, rotate=True) for role in roles}
        self.project = project
        self.opened = opened
        self.single = project is not None or len(roles) == 1
        self.pending = {}

    def ticket(self, role):
        with self.service.lock:
            nonce = secrets.token_urlsafe(32)
            self.pending[role] = (nonce, time.monotonic() + 60)
            return nonce

    def _has_token(self, token):
        if not isinstance(token, str):
            return False
        matched = False
        for expected in self.tokens.values():
            matched |= secrets.compare_digest(expected, token)
        return matched

    def request(self, token, data):
        if data["op"] != "redeem":
            if self.single and not self._has_token(token):
                raise Denied
            result = self.service.request(token, data)
            if self.opened is not None and (
                (self.project is None and data["op"] == "list")
                or (data["op"] == "open" and data.get("project") == self.project)
            ):
                self.opened.set()
            return result
        with self.service.lock:
            for role, (nonce, deadline) in list(self.pending.items()):
                if isinstance(token, str) and secrets.compare_digest(nonce, token) and time.monotonic() < deadline:
                    del self.pending[role]
                    result = {"token": self.tokens[role]}
                    if self.project:
                        result["project"] = self.project
                    return result
            raise Denied

    def authorize_upload(self, token):
        if self.single and not self._has_token(token):
            raise Denied
        self.service.authorize_upload(token)


@contextmanager
def running(root, seed=None, default_language=lambda: "en"):
    if seed is not None:
        prepare_demo(root, seed)
    if not (root / "access.sqlite").is_file() or not (root / "projects").is_dir():
        raise ValueError(tr('Select the installation folder for EDWall-Standard Server containing access.sqlite.'))
    try:
        with exclusive(root) as office:
            keys = check(office)
            if seed is not None:
                if (not (root / "demo.id").is_file() or
                        (root / "demo.id").read_text(encoding="ascii") not in keys or
                        set(office.db.execute("SELECT project,name,role FROM grants")) !=
                        {(key, r, r) for key in keys for r in ROLES}):
                    raise ValueError(tr('Training project changed. Automatic login disabled.'))
                office.teaching = True
            with listen(office, default_language) as server:
                address = f"http://127.0.0.1:{server.server_port}"
                if seed is not None:
                    server.service = LocalLogin(server.service, office)

                def link(role):
                    if seed is None:
                        return address
                    return address + "/#open=" + server.service.ticket(role)

                worker = threading.Thread(target=server.serve_forever, args=(0.1,))
                worker.start()
                try:
                    yield address, link
                finally:
                    server.shutdown()
                    worker.join()
    except sqlite3.OperationalError as exc:
        if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
            raise ValueError(tr('Server already running. Open the editor from its window.')) from exc
        raise


@contextmanager
def desktop_session(store, language, project=None, reader=False, *, opened=None):
    """Serve only the local Desktop store. No Server credentials or demo access."""
    home = store.folder.parent
    root = home / "standard-editor"
    if (home / "access.sqlite").exists() or root.resolve() != root:
        raise ValueError(tr("Choose a separate Desktop workspace."))
    root.mkdir(exist_ok=True)
    role = "viewer" if reader else "desktop"
    with exclusive(root) as office:
        office.store = store
        keys = {p.id for p in store.catalog()[0]}
        if project and project not in keys:
            raise ValueError(tr("Project changed. Refresh before comparing."))
        if not office.db.execute("SELECT 1 FROM users WHERE name=?", (role,)).fetchone():
            office.issue(role)
        office.set_role(role, "Reader" if reader else "Creator")
        with office.db as db:
            db.execute("DELETE FROM grants WHERE name=?", (role,))
            db.executemany("INSERT INTO grants VALUES(?,?,?)",
                           [(key,role,"reader" if reader else "editor") for key in keys])
        office.desktop = True
        with listen(office, language) as server:
            login = LocalLogin(server.service, office, [role], project, opened)
            server.service = login
            thread = threading.Thread(target=server.serve_forever, args=(0.1,))
            thread.start()
            try:
                address = f"http://127.0.0.1:{server.server_port}"
                yield address + "/#open=" + login.ticket(role)
            finally:
                server.shutdown()
                thread.join()
