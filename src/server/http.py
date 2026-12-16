"""Loopback only. No file serving except for the fixed client assets."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3

from src.adapters.projects import ProjectError
from src.server.access import Denied
from src.server.service import Conflict, Service

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/studio.js": ("studio.js", "text/javascript"), "/forms.js": ("forms.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


for asset in ("dependencies.js", "discovery.js", "management.js", "search.js"):
    ASSETS["/" + asset] = (asset, "text/javascript")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def valid(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        return self.headers.get_all("Host") == [host] and self.headers.get(
            "Origin", "http://" + host) == "http://" + host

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
        self.end_headers()
        self.wfile.write(value)

    def do_GET(self):
        if not self.valid() or self.path not in ASSETS:
            return self.reply(404, {})
        name, mime = ASSETS[self.path]
        self.reply(200, (Path(__file__).parent / name).read_bytes(), mime + "; charset=utf-8")

    def do_POST(self):
        if not self.valid() or self.path not in ("/api", "/files"):
            return self.reply(403, {"error": "Запрос отклонён."})
        try:
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                raise Denied
            size = int(self.headers.get("Content-Length", "0"))
            limit = 64*1024**2 if self.path == "/files" else 196608
            if not 0 < size <= limit or self.headers.get_content_type() != "application/json":
                return self.reply(400, {"error": f"Ожидается JSON до {limit//1024} КиБ."})
            data = json.loads(self.rfile.read(size).decode())
            if not isinstance(data, dict) or any(
                    type(v) is not (int if k == "generation" else str) or
                    (isinstance(v, str) and ("\0" in v or any(0xd800 <= ord(c) <= 0xdfff for c in v)))
                    for k, v in data.items()):
                raise TypeError
            if (self.path == "/files") != (data.get("op") in ("viewFile", "copyFile", "ismPreview", "ismApply")):
                raise TypeError
            result = self.server.service.request(auth[7:], data)
        except Denied:
            return self.reply(403, {"error": "Нет доступа. Проверьте ключ и права."})
        except Conflict as exc:
            return self.reply(409, {"error": str(exc)})
        except (KeyError, IndexError, TypeError, UnicodeError, RecursionError, json.JSONDecodeError):
            return self.reply(400, {"error": "Проверьте поля запроса."})
        except (ValueError, ProjectError) as exc:
            return self.reply(422, {"error": str(exc)})
        except sqlite3.IntegrityError:
            return self.reply(422, {"error": "Повтор кода или нарушение связей модели."})
        except (OSError, sqlite3.Error):
            return self.reply(500, {"error": "Ошибка хранилища."})
        if isinstance(result, bytes):
            return self.reply(200, result, "application/octet-stream")
        self.reply(200, result)


def listen(office):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = False
    server.service = Service(office)
    return server
