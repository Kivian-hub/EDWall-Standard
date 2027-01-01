"""One-use local installer for new, isolated training offices with no grant decisions."""
import re
import secrets
import sqlite3
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import parse_qsl

from src.i18n import tr, using_language
from src.server.local_window import window, words
from src.server.access import exclusive
from src.server.range_control import OFFICERS, PROFILE, SEATS, account, provision


def install(root, source, pins):
    if root.exists() or root.is_symlink():
        raise FileExistsError(tr("Choose a new office folder."))
    if set(pins) != {"NPS", "KOT"} or not all(re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()):
        raise ValueError(tr("Check both source digests."))
    tokens, references = {}, {}
    with TemporaryDirectory(dir=root.parent, prefix=".rdl-") as tmp:
        stage = Path(tmp) / "office"
        stage.mkdir(mode=0o700)
        with exclusive(stage) as office:
            for project in ("NPS", "KOT"):
                for seat in {**OFFICERS, **SEATS}:
                    name = account(project, seat)
                    tokens[name] = office.issue(name)
                result = provision(office.db, project, source / project, pins[project])
                references.update(result["assignments"])
        if root.exists() or root.is_symlink():
            raise FileExistsError(tr("Choose a new office folder."))
        stage.rename(root)
    return tokens, references


def rotate(root, name):
    """Replace a revoked training key. Reinstatement still requires two online decisions."""
    with exclusive(root) as office:
        row = office.db.execute("""SELECT id FROM assignments
            WHERE account=? AND revoked=1 AND json_extract(spec,'$.profile')=?""", (name, PROFILE)).fetchone()
        if not row:
            raise ValueError(tr("Select a withdrawn training account."))
        token = office.issue(name, rotate=True)
    return {name: token}, {name: row[0]}


def _label(message):
    with using_language("ru"):
        return words(message, tr(message))


class Installer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def valid(self):
        return self.path == self.server.route and self.headers.get("Host") == self.server.host

    def html(self, content, status=200):
        page = '<main><h1>EDWall Standard</h1>' + content + '</main>'
        data, policy = window("Standard", page, "#2358cf", "#90b6ff")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "strict-origin")
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.valid():
            return self.html("", 404)
        if self.server.source is None:
            self.html(f'<h2>{_label("Replace a withdrawn key")}</h2>'
                      f'<form method="post" autocomplete="off"><label>{_label("Account")}'
                      ' <input name="account" maxlength="40" required></label> '
                      f'<button>{_label("Replace key")}</button></form>')
            return
        fields = "".join(f'<p><label>{code} · SHA-256 <input name="{code}" size="68" '
                         'pattern="[0-9a-f]{64}" required></label></p>' for code in ("NPS", "KOT"))
        self.html(f'<h2>{_label("New training office")}</h2><p>{escape(str(self.server.source))}</p>'
                  f'<p>{_label("Verify both manifests. The owner and administrator grant access separately.")}</p>'
                  f'<form method="post" autocomplete="off">{fields}<button>{_label("Create profiles")}</button></form>')

    def do_POST(self):
        if (not self.valid() or self.headers.get("Origin") != "http://" + self.server.host
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"):
            return self.html("", 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512:
                return self.html("", 413)
            pins = dict(parse_qsl(self.rfile.read(size).decode("ascii"), strict_parsing=True, max_num_fields=2))
            if self.server.source is None:
                if set(pins) != {"account"}:
                    return self.html("", 400)
                accounts, grants = rotate(self.server.root, pins["account"])
            else:
                accounts, grants = install(self.server.root, self.server.source, pins)
        except (ValueError, OSError, sqlite3.Error):
            if self.server.source is None:
                return self.html(_label("Check the account and withdrawal status."), 400)
            return self.html(_label("Setup failed. Verify the folder and both manifest digests."), 400)
        self.server.done = True
        rows = "".join(f"<tr><th>{escape(user)}</th><td>{escape(token)}</td><td>{escape(grants.get(user, ''))}</td></tr>"
                       for user, token in accounts.items())
        self.html(f'<h2>{_label("Private sign-in keys")}</h2><p>{_label("Give each key only to its holder. Close this window.")}</p>'
                  f'<table>{rows}</table>')


def launch(root, source):
    if source is None:
        if not (root / "access.sqlite").is_file():
            raise ValueError(tr("Server installation not found."))
    elif root.exists() or not source.is_dir():
        raise ValueError(tr("Choose a new office folder."))
    with HTTPServer(("127.0.0.1", 0), Installer) as server:
        server.root, server.source = root, source
        server.host = "127.0.0.1:" + str(server.server_port)
        server.route = "/" + secrets.token_urlsafe(32)
        server.timeout, server.done = 2, False
        print("http://" + server.host + server.route, flush=True)
        until = monotonic() + 600
        while not server.done and monotonic() < until:
            server.handle_request()
        if not server.done:
            raise ValueError(tr("Setup timed out."))
