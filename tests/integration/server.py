"""Acceptance 45/46. Use the shipped CLI and only the restored server's HTTP files."""
from contextlib import contextmanager, closing
import hashlib
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from src.adapters.projects import ProjectStore
from src.exchange.files import save
from src.exchange.package import package
from tests.integration.exchange import ROOT, generate, read_csv, read_xlsx, indexed
from tests.integration.exe_06 import launch
from tests.integration.team import ROLES, browser
from tests.unit.test_server import request, edit

DESKTOP = ROOT / "artifacts/v1.0.0-rc.1/1ff4773af7/Soma-1.0.0-rc.1-win64.zip"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(original, replica):
    def contents(path):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            return db.execute("PRAGMA user_version").fetchone(), list(db.iterdump())
    assert contents(original) == contents(replica), replica


def check_desktop(root, source, key, expected, reopen=False):
    path = root / "Soma/.local/projects"
    store = ProjectStore(path)
    compare(source, store.path(key))
    if reopen:
        assert digest(DESKTOP) == "d885829de42463d5c6599fc949d85f936e93f341fb6d6744f8efaec30533e8ea"
        with ZipFile(DESKTOP) as archive:
            archive.extractall(root)
        launch(root / "Soma/Soma.exe", store.open(key).name + " — Soma", root)
        compare(source, store.path(key))
    for (dest, rev), data in expected.items():
        result = package(store, key, rev, dest)
        file = root / (dest + rev)
        assert indexed(read_csv(save(result, file, "CSV"))) == indexed(data)
        assert indexed(read_xlsx(save(result, file.with_suffix(".xlsx"), "XLSX"))) == indexed(data)
    print(root.name, "SQLite dump, R1/R2, 4 exports OK", flush=True)


class Installation:
    def __init__(self, root, folder, archive):
        self.root = root / folder
        self.env = dict(os.environ)
        if archive:
            assert digest(archive) == (archive.parent / "SHA256SUMS.txt").read_text().split()[0]
            with ZipFile(archive) as source:
                source.extractall(root / (folder + "-app"))
            app = root / (folder + "-app") / "SomaServer"
            if (app / "_internal/src/server/cfihos-2.0.0.sqlite").exists():
                from src.server.rdl import HASH
                assert digest(app / "_internal/src/server/cfihos-2.0.0.sqlite")==HASH
            assert (app / "README.md").read_bytes() == (ROOT / "docs/SERVER.md").read_bytes()
            version, commit = (app / "VERSION.txt").read_text().splitlines()
            assert version == "1.0.0-preview.21" and commit.startswith(archive.parent.name)
            self.cmd = [app / "SomaServer.exe", self.root]
            self.env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR")}
            self.env["PATH"] = os.environ["SYSTEMROOT"] + "/System32"
        else:
            self.cmd = [sys.executable, "-B", ROOT / "soma_server.py", self.root]
        for name in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
            self.env[name] = str(root)

    def cli(self, *args, fail=False):
        proc = subprocess.run([*self.cmd, *args], cwd=self.root.parent, env=self.env,
                              capture_output=True, timeout=40)
        assert bool(proc.returncode) == fail, (args[0], proc.stderr)
        return proc.stdout.decode("utf-8", "replace").strip()

    @contextmanager
    def running(self):
        with subprocess.Popen([*self.cmd, "serve", "--stdin"], cwd=self.root.parent,
                              env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            try:
                url = proc.stdout.readline().decode().strip()
                assert url.startswith("http://127.0.0.1:"), url
                self.cli("check", fail=True)
                yield int(url.split(":")[-1])
            finally:
                proc.communicate(input=b"stop\n", timeout=20)
                assert proc.returncode == 0


def receive(out, port, token, key, expected):
    out.mkdir()
    for rev, suffix in (("R1", ""), ("R2", ""), ("R1", "-repeat")):
        for dest in ("Synapse",):
            args = dict(project=key, revision=rev, destination=dest)
            inventory = request(port, token, "inventory", **args)["description"]
            data = expected[dest, rev]
            assert all(f"{k} · {len(v)}" in inventory for k, v in data.items())
            name = dest + "-" + rev + suffix
            for fmt in ("CSV", "XLSX"):
                conn = HTTPConnection("127.0.0.1", port, timeout=30)
                try:
                    conn.request("POST", "/api", json.dumps(dict(op="export", format=fmt, **args)),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + token})
                    response = conn.getresponse()
                    raw = response.read()
                    assert response.status == 200, raw[:200]
                finally:
                    conn.close()
                if fmt == "CSV":
                    with ZipFile(io.BytesIO(raw)) as archive:
                        assert sorted(archive.namelist()) == sorted(k + ".csv" for k in data)
                        archive.extractall(out / name)
                    rows = read_csv(out / name)
                else:
                    book = out / (name + ".xlsx")
                    book.write_bytes(raw)
                    rows = read_xlsx(book)
                assert indexed(rows) == indexed(data) and all(len(rows[k]) == len(data[k]) for k in data)
    print("6 HTTP exports match, including repeated R1", flush=True)


def run(archive=None):
    base = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Сервер-"))
    print(base, flush=True)
    store, project, expected = generate(base / "Исходник", ("Synapse",))
    key, other = project.id, store.create("Второй проект").id
    original = store.path(key)
    before = digest(original)
    primary = Installation(base, "Команда", archive)
    primary.cli("init")
    broken = base / original.name
    broken.write_bytes(original.read_bytes()[:300])
    primary.cli("import", broken, fail=True)
    assert not (primary.root / "projects" / original.name).exists()
    assert primary.cli("import", original) == key
    assert primary.cli("import", store.path(other)) == other
    primary.cli("import", original, fail=True)
    assert digest(original) == before
    on_server = primary.root / "projects" / original.name
    compare(original, on_server)
    keys = {user: primary.cli("issue", user) for user in (*ROLES, "oleg")}
    for name, role in ROLES.items():
        primary.cli("grant", key, name, role)
    primary.cli("grant", other, "oleg", "reviewer")
    primary.cli("grant", other, "bob", "editor")
    primary.cli("grant", key, "guest", "reviewer", fail=True)
    back = base / "Обратно"
    folder = back / "Soma/.local/projects"
    assert primary.cli("export", key, folder) == key
    primary.cli("export", key, folder, fail=True)
    check_desktop(back, original, key, expected, reopen=True)
    with primary.running() as port:
        receive(base / "Перенос", port, keys["guest"], key, expected)
        info = request(port, keys["alex"], "open", project=key)
        request(port, keys["alex"], "edit", **edit(info, "Код установки · проект"))
    if not archive:
        return
    copy = base / "Резерв.zip"
    sha = primary.cli("backup", copy)
    assert digest(copy) == sha
    secondary = Installation(base, "Возврат", archive)
    damaged = base / "Сбой.zip"
    damaged.write_bytes(copy.read_bytes()[:-10])
    secondary.cli("restore", damaged, sha, fail=True)
    assert not secondary.root.exists()
    secondary.cli("restore", copy, sha)
    secondary.cli("restore", copy, sha, fail=True)
    assert primary.cli("check") == secondary.cli("check")
    for relative in ("access.sqlite", "projects/" + original.name, "projects/" + store.path(other).name):
        compare(primary.root / relative, secondary.root / relative)
    with secondary.running() as port:
        request(port, "wrong", "list", 403)
        for op in ("open", "version", "export", "inventory", "edit", "review", "published"):
            request(port, keys["alex"], op, 403, project=other)
        info = request(port, keys["guest"], "open", project=key)
        for op in ("edit", "preview", "approved", "review", "returned", "published"):
            request(port, keys["guest"], op, 403, **edit(info, "Нет прав"))
        request(port, keys["guest"], "export", 422, project=key, revision="R3", destination="Synapse", format="CSV")
        browser(base, port, keys, key, "R3")
        downloads = base / "Браузер"
        with ZipFile(downloads / "Standard-R1-1.0.0.zip") as bundle:
            bundle.extractall(downloads / "CSV")
        assert indexed(read_csv(downloads / "CSV")) == indexed(expected["Synapse", "R1"])
        assert indexed(read_xlsx(downloads / "Standard-R1-1.0.0.xlsx")) == indexed(expected["Synapse", "R1"])
        receive(base / "Получатели", port, keys["guest"], key, expected)
    final = base / "С журналом"
    secondary.cli("export", key, final / "Soma/.local/projects")
    check_desktop(final, secondary.root / "projects" / original.name, key, expected, reopen=True)
    assert digest(original) == before
    from tests.integration.synapse import receive as verify_synapse
    for fmt in ("csv", "xlsx"):
        verify_synapse(base / "Получатели", expected, fmt)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
