"""Run the server in the launcher process. Auto sign-in is exclusive to the isolated demo."""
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


class DemoLogin:
    """Exchange a short-lived, single-use fragment for a key kept in page memory."""
    def __init__(self, service, office):
        self.service = service
        self.tokens = {role: office.issue(role, rotate=True) for role in ROLES}
        self.pending = {}

    def ticket(self, role):
        with self.service.lock:
            nonce = secrets.token_urlsafe(32)
            self.pending[role] = (nonce, time.monotonic() + 60)
            return nonce

    def request(self, token, data):
        if data["op"] != "redeem":
            return self.service.request(token, data)
        with self.service.lock:
            for role, (nonce, deadline) in list(self.pending.items()):
                if nonce == token and time.monotonic() < deadline:
                    del self.pending[role]
                    return {"token": self.tokens[role]}
            raise Denied


@contextmanager
def running(root, seed=None, default_language=lambda: "en"):
    if seed is not None:
        prepare_demo(root, seed)
    if not (root / "access.sqlite").is_file() or not (root / "projects").is_dir():
        raise ValueError(tr('Select the installation folder for Soma Server containing access.sqlite.'))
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
                    server.service = DemoLogin(server.service, office)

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
