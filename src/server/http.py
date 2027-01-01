"""Private loopback editors and a separate TLS listener for the Windows service."""
from src.i18n import tr, select_language, language
from http.cookies import SimpleCookie, CookieError
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import sqlite3
import ssl
import ipaddress
import socket

from src.adapters.projects import ProjectError
from src.server import retries
from src.server.access import Denied
from src.server.service import Conflict, Service
from src.server.cancel import Cancellations, Cancelled, scope
from src.support import server as support

LOG = logging.getLogger(__name__)
FILE_OPERATIONS = frozenset(("matrixReport", "viewFile", "compareFiles", "copyFile",
                             "convertFile", "projectRules", "ismPreview", "ismApply"))

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/studio.js": ("studio.js", "text/javascript"), "/forms.js": ("forms.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


for asset in ('atlas-tokens.css', 'atlas.css', 'atlas-print.css'):
    ASSETS["/" + asset] = (asset, "text/css")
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
        if (status >= 400 and self.command == "POST" and self.path in ("/api", "/files")
                and self.valid() and not self.cancelled):
            number = support.record(self.server.support_root, self.operation, status)
            if number:
                value = {"error": value["error"] + "\n" + support.reference(number)}
        if mime == "application/json":
            value = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(value)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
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
        path, separator, query = self.path.partition("?")
        if not self.valid() or path not in ASSETS:
            return self.reply(404, {})
        name, mime = ASSETS[path]
        preferences = {}
        if separator:
            allowed = {"lang": ("en", "ru")}
            if path == "/":
                allowed.update(ui=("atlas", "eims", "studio"), theme=("light", "dark", "auto"))
            elif mime != "text/javascript":
                return self.reply(404, {})
            for field in query.split("&"):
                key, _, value = field.partition("=")
                if key in preferences or value not in allowed.get(key, ()):
                    return self.reply(404, {})
                preferences[key] = value
            if "lang" in preferences:
                select_language(preferences["lang"])
        # Resolve fixed placeholders before any project content reaches the client.
        source = (Path(__file__).parent / name).read_text("utf-8")
        if path == "/" and "lang" in preferences:
            source = source.replace('.js"></script>', '.js?lang=' + language() + '"></script>')
        source = source.replace("[[language]]", language())
        source = re.sub(r"\[\[t:([^\]]+)\]\]", lambda m: tr(m[1]), source)
        self.reply(200, source.encode(), mime + "; charset=utf-8")

    def read_body(self, size, seconds):
        deadline = time.monotonic() + seconds
        body = bytearray()
        while len(body) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            self.connection.settimeout(min(10, remaining))
            part = self.rfile.read1(min(65536, size - len(body)))
            if not part:
                raise EOFError
            body.extend(part)
        self.connection.settimeout(10)
        return body

    def do_POST(self):
        self.operation = "file" if self.path == "/files" else "request"
        self.cancelled = False
        self.choose_language()
        try:
            sizes = self.headers.get_all("Content-Length", [])
            if (len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,10}", sizes[0])
                    or self.headers.get("Transfer-Encoding") is not None):
                return self.reply(400, {"error": tr('Check request fields.')})
            size = int(sizes[0])
            auth = self.headers.get("Authorization", "")
            if not self.valid() or self.path not in ("/api", "/files") or not auth.startswith("Bearer "):
                # Windows can reset a TLS connection with unread data before the 403 is delivered.
                if 0 < size <= 196608:
                    self.read_body(size, 2)
                return self.reply(403, {"error": tr('Request rejected.')})
            files = self.path == "/files"
            limit = 64*1024**2 if files else 196608
            if not 0 < size <= limit or self.headers.get_content_type() != "application/json":
                return self.reply(400, {"error": tr('Expected JSON to {0} KiB.').format(limit // 1024)})
            token = auth[7:]
            if files:
                self.server.service.authorize_upload(token)
            data = json.loads(self.read_body(size, 30 if files else 10).decode("utf-8"))
            if not isinstance(data, dict):
                raise TypeError
            for key, value in data.items():
                if type(value) is not (int if key == "generation" else str):
                    raise TypeError
                if isinstance(value, str):
                    if "\0" in value:
                        raise TypeError
                    if not value.isascii():
                        value.encode("utf-8")
            if files != (data.get("op") in FILE_OPERATIONS):
                raise TypeError
            keys = self.headers.get_all("Idempotency-Key", [])
            if keys:
                if len(keys) != 1 or data.get("operationId", keys[0]) != keys[0]:
                    raise retries.invalid_key()
                data["operationId"] = keys[0]
            self.operation = data["op"]
            if data["op"] == "cancel":
                self.server.cancellations.cancel(token, data.get("cancelId", ""))
                result = {"cancelled": True}
            elif data["op"] == "switchLanguage":
                self.server.service.request(token, {"op": "list"})
                result = {"ticket": self.server.tickets.issue(token)}
            elif data["op"] == "resume":
                result = {"token": self.server.tickets.consume(token)}
            else:
                key = data.get("cancelId")
                event = self.server.cancellations.begin(token, key) if key else None
                try:
                    with scope(event):
                        if data["op"] in ("standard", "authorize", "activate", "withdraw", "projectRules"):
                            # Serialize final disclosure with withdrawal, including the response write.
                            with self.server.service.lock:
                                result = self.server.service.request(token, data)
                                return self.reply(200, result)
                        result = self.server.service.request(token, data)
                finally:
                    self.server.cancellations.end(key)
        except Denied:
            message = tr('Access denied. Check your key and permissions.')
            recovery = tr('If a reply was lost, check the change log before retrying. If the model is unavailable, ask an administrator to confirm the result.')
            return self.reply(403, {"error": message + ' ' + recovery})
        except Cancelled:
            self.cancelled = True
            return self.reply(409, {"error": tr("Operation cancelled.")})
        except Conflict as exc:
            return self.reply(409, {"error": str(exc)})
        except TimeoutError:
            return self.reply(408, {"error": tr('Request rejected.')})
        except (KeyError, IndexError, TypeError, UnicodeError, RecursionError, EOFError, json.JSONDecodeError):
            return self.reply(400, {"error": tr('Check request fields.')})
        except (ValueError, ProjectError) as exc:
            return self.reply(422, {"error": str(exc)})
        except sqlite3.IntegrityError:
            return self.reply(422, {"error": tr('Duplicate code or broken model references.')})
        except (OSError, sqlite3.Error):
            LOG.error("Server request failed in the storage layer")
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
            if len(self.pending) >= 1024:
                del self.pending[next(iter(self.pending))]
            key = secrets.token_urlsafe(32)
            self.pending[key] = (token, now + 20)
            return key

    def consume(self, ticket):
        with self.lock:
            token, deadline = self.pending.pop(ticket, (None, 0))
            if deadline <= time.monotonic():
                raise Denied
            return token


class BoundedServer(ThreadingHTTPServer):
    def server_close(self):
        peer = getattr(self,"hub",None)
        if peer:
            peer.close()
        super().server_close()

    # A browser can request the editor's styles and scripts concurrently.
    request_queue_size = 48

    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(48)
        super().__init__(address, handler)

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
            super().process_request_thread(request, client)
        finally:
            self.slots.release()


class LanServer(BoundedServer):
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
        server = BoundedServer(("127.0.0.1", 0), Handler)
        server.scheme = "http"
        names = ["127.0.0.1"]
    else:
        server = LanServer(*lan)
        server.scheme = "https"
        names = ["127.0.0.1", "localhost", str(server.interface.ip), socket.gethostname().lower()]
    server.hosts = {name + ":" + str(server.server_port) for name in names}
    server.daemon_threads = False
    server.default_language = default_language
    server.support_root = None if getattr(office, "desktop", False) else office.root
    server.tickets = LanguageTickets()
    server.service = Service(office)
    server.cancellations = Cancellations()
    from src.server import extras
    extras.recover_jobs(office)
    if not getattr(office,"desktop",False):
        from src.server.hub_client import connect
        server.hub = connect("Standard")
        if server.hub:
            server.hub.start(server.service.hub_publication(server.hub))
    return server
