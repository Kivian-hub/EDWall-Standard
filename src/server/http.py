"""Private loopback editors and a separate TLS listener for the Windows service."""
from src.i18n import tr, select_language, language
from http.cookies import SimpleCookie, CookieError
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import ssl
import ipaddress
import socket

from src.adapters.projects import ProjectError
from src.server.access import Denied
from src.server.service import Conflict, Service

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/studio.js": ("studio.js", "text/javascript"), "/forms.js": ("forms.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


for asset in ("registers.js", "dependencies.js", "relationships.js", "discovery.js", "management.js", "search.js"):
    ASSETS["/" + asset] = (asset, "text/javascript")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def valid(self):
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        if len(hosts) != 1 or hosts[0].lower() not in self.server.hosts:
            return False
        expected = self.server.scheme + "://" + hosts[0].lower()
        return not origins or len(origins) == 1 and origins[0].lower() == expected

    def reply(self, status, value, mime="application/json"):
        if mime == "application/json":
            value = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(value)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'; object-src 'none'")
        try:
            self.end_headers()
            self.wfile.write(value)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A navigation can close the old page while its version check is in flight.
            self.close_connection = True

    def choose_language(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            cookie.clear()
        code = cookie["soma_ui"].value if "soma_ui" in cookie else self.server.default_language()
        select_language(self.headers.get("X-Soma-Language", code))

    def do_GET(self):
        self.choose_language()
        if not self.valid() or self.path not in ASSETS:
            return self.reply(404, {})
        name, mime = ASSETS[self.path]
        # Resolve fixed placeholders before any project content reaches the client.
        source = (Path(__file__).parent / name).read_text("utf-8")
        source = source.replace("[[language]]", language())
        source = re.sub(r"\[\[t:([^\]]+)\]\]", lambda m: tr(m[1]), source)
        self.reply(200, source.encode(), mime + "; charset=utf-8")

    def do_POST(self):
        self.choose_language()
        try:
            size = int(self.headers.get("Content-Length", "0"))
            auth = self.headers.get("Authorization", "")
            if not self.valid() or self.path not in ("/api", "/files") or not auth.startswith("Bearer "):
                # Windows can reset a TLS connection with unread data before the 403 is delivered.
                if 0 < size <= 196608:
                    self.rfile.read(size)
                return self.reply(403, {"error": tr('Request rejected.')})
            limit = 64*1024**2 if self.path == "/files" else 196608
            if not 0 < size <= limit or self.headers.get_content_type() != "application/json":
                return self.reply(400, {"error": tr('Expected JSON to {0} KiB.').format(limit // 1024)})
            data = json.loads(self.rfile.read(size).decode())
            if not isinstance(data, dict) or any(
                    type(v) is not (int if k == "generation" else str) or
                    (isinstance(v, str) and ("\0" in v or any(0xd800 <= ord(c) <= 0xdfff for c in v)))
                    for k, v in data.items()):
                raise TypeError
            if (self.path == "/files") != (data.get("op") in ("matrixReport", "viewFile", "compareFiles", "copyFile", "convertFile", "ismPreview", "ismApply")):
                raise TypeError
            if data["op"] == "switchLanguage":
                self.server.service.request(auth[7:], {"op": "list"})
                result = {"ticket": self.server.tickets.issue(auth[7:])}
            elif data["op"] == "resume":
                result = {"token": self.server.tickets.consume(auth[7:])}
            else:
                result = self.server.service.request(auth[7:], data)
        except Denied:
            return self.reply(403, {"error": tr('Access denied. Check your key and permissions.')})
        except Conflict as exc:
            return self.reply(409, {"error": str(exc)})
        except (KeyError, IndexError, TypeError, UnicodeError, RecursionError, json.JSONDecodeError):
            return self.reply(400, {"error": tr('Check request fields.')})
        except (ValueError, ProjectError) as exc:
            return self.reply(422, {"error": str(exc)})
        except sqlite3.IntegrityError:
            return self.reply(422, {"error": tr('Duplicate code or broken model references.')})
        except (OSError, sqlite3.Error):
            return self.reply(500, {"error": tr('Storage error.')})
        if isinstance(result, bytes):
            return self.reply(200, result, "application/octet-stream")
        self.reply(200, result)


class LanguageTickets:
    """Bridge a page reload without putting a personal key in browser storage."""
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}

    def issue(self, token):
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[1] > now}
            key = secrets.token_urlsafe(32)
            self.pending[key] = (token, now + 20)
            return key

    def consume(self, ticket):
        with self.lock:
            token, deadline = self.pending.pop(ticket, (None, 0))
            if deadline <= time.monotonic():
                raise Denied
            return token


class LanServer(ThreadingHTTPServer):
    """Accept only same-subnet IPv4 clients or this host. Handshake on a worker."""
    allow_reuse_address = False

    def __init__(self, address, port, certificate, key):
        self.interface = ipaddress.IPv4Interface(address)
        net = self.interface.network
        private = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        if not (1024 <= port <= 65535 and net.prefixlen <= 30
                and self.interface.ip not in (net.network_address, net.broadcast_address)
                and any(net.subnet_of(ipaddress.IPv4Network(n)) for n in private)):
            raise ValueError(tr("Select a private IPv4 subnet and a port between 1024 and 65535."))
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(certificate, key)
        self.slots = threading.BoundedSemaphore(48)
        super().__init__(("0.0.0.0", port), Handler)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def verify_request(self, request, client):
        local = request.getsockname()[0]
        return ((local == "127.0.0.1" and client[0] == local)
                or (local == str(self.interface.ip) and
                    ipaddress.IPv4Address(client[0]) in self.interface.network))

    def process_request(self, request, client):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client):
        try:
            request.settimeout(10)
            with self.context.wrap_socket(request, server_side=True) as secure:
                self.finish_request(secure, client)
                secure.settimeout(1)
                secure.unwrap().close()
        except OSError:
            pass
        finally:
            request.close()
            self.slots.release()


def listen(office, default_language=lambda: "en", *, lan=None):
    if lan is None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.scheme = "http"
        names = ["127.0.0.1"]
    else:
        server = LanServer(*lan)
        server.scheme = "https"
        names = ["127.0.0.1", "localhost", str(server.interface.ip), socket.gethostname().lower()]
    server.hosts = {name + ":" + str(server.server_port) for name in names}
    server.daemon_threads = False
    server.default_language = default_language
    server.tickets = LanguageTickets()
    server.service = Service(office)
    return server
