"""Restore an offline server to a new local profile, including a private checkout."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from zipfile import ZipFile

from src.adapters.revisions import publication
from src.demo import sample_plant, publish
from src.exchange.contract import EDWALL, EDWALL_PROFILE
from src.exchange.package import package
from src.exchange.reader import read_package
from src.server.access import Denied, exclusive
from src.server.service import Service
from tests.unit.test_server import edit


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(office):
    tables = {}
    for name, in office.db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        rows = sorted(map(repr, office.db.execute('SELECT * FROM "' + name.replace('"', '""') + '"')))
        tables[name] = dict(count=len(rows), sha256=sha(json.dumps(rows).encode()))
    projects = {p.id: sha(office.store.path(p.id).read_bytes()) for p in office.store.catalog()[0]}
    return dict(tables=tables, projects=projects)


def run(output, language, executable=None):
    output.mkdir()
    source, target = output / "first", output / "second"
    source.mkdir()
    checks = []

    def cli(root, action, *args, fail=False):
        entry = [executable] if executable else [sys.executable, "-B", "soma_server.py"]
        cmd = [*entry, "--language", language, str(root), action, *map(str, args)]
        start = time.monotonic()
        process = subprocess.run(cmd, capture_output=True, encoding="utf8", timeout=60)
        checks.append(dict(cmd=cmd, exit=process.returncode, seconds=time.monotonic() - start,
                           stdout=process.stdout, stderr=process.stderr))
        print(json.dumps(checks[-1], ensure_ascii=False), flush=True)
        assert process.returncode == int(fail)
        if fail:
            assert process.stderr.strip()
            for text in (str(output), "Traceback", ".sqlite", "WinError", "OperationalError"):
                assert text not in process.stderr, text
        return process.stdout.strip()

    def request(who, op, **fields):
        return service.request(tokens[who], dict({"project": key, "op": op}, **fields))

    def refused(who, op, **fields):
        try:
            request(who, op, **fields)
        except Denied:
            return
        raise AssertionError((who, op))

    with exclusive(source) as office:
        assert office.db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        office.db.execute("PRAGMA wal_autocheckpoint=0")
        key = sample_plant(office.store).id
        other = office.store.create("Unrelated model", "002")
        roles = {"author": "Author", "reader": "Reader", "admin": "Administrator", "review": "Author"}
        tokens = {name: office.issue(name) for name in roles}
        for name, role in roles.items():
            office.set_role(name, role)
            office.grant(key, name, "reviewer" if name == "review" else "editor")
        office.grant(other.id, "admin", "reader")
        with office.store.edit_standard(office.store.open(key)) as model:
            cell = next(k for k, v in model.requirements.items() if v["state"] == "required")
            model.decide(cell, "required", "Verify supplier record", evidence="certificate")
        project = publish(office.store, office.store.open(key))
        expected = package(office.store, key, "R3", EDWALL_PROFILE, EDWALL)
        stamp = publication(office.store, key, "R3").checksum
        service = Service(office)
        request("author", "attach", name="Pump", content="Расход · 120")
        request("author", "jobStart", kind="totals")
        until = time.monotonic() + 10
        while time.monotonic() < until:
            answer = request("author", "jobs")["items"][0]
            if answer["state"] == "done":
                break
            time.sleep(.02)
        assert answer["state"] == "done" and answer["result"] == request("reader", "totals")
        request("author", "take", generation=project.generation)
        request("author", "edit", **edit(request("author", "open"), "Private area"))
        current = request("author", "open")
        request("author", "saveWork", generation=current["generation"])
        original = request("reader", "open")
        assert original["model"] != current["model"]
        assert (source / "access.sqlite-wal").stat().st_size > 0
        before = inventory(office)
    assert not list(source.rglob("*-wal")), "Stop the old server before archiving"
    checked = cli(source, "check")
    archive = output / "server.zip"
    digest = cli(source, "backup", archive)
    assert digest == sha(archive.read_bytes())
    with ZipFile(archive) as saved:
        assert saved.testzip() is None
        names = ["access.sqlite"] + ["projects/" + k + ".soma.sqlite" for k in before["projects"]]
        assert sorted(saved.namelist()) == sorted(names)
        files = {name: saved.read(name) for name in names}
    corrupt = output / "damaged.zip"
    corrupt.write_bytes(archive.read_bytes()[:-1])
    cli(target, "restore", corrupt, digest, fail=True)
    assert not target.exists()
    project_file = "projects/" + key + ".soma.sqlite"
    damaged = output / "changed.sqlite"
    damaged.write_bytes(files[project_file])
    with closing(sqlite3.connect(damaged)) as db, db:
        db.execute("UPDATE project SET id=?", ("0" * 32,))
    for label, changed in (
        ("no-rights", {k: v for k, v in files.items() if k != "access.sqlite"}),
        ("damaged-rights", files | {"access.sqlite": b"Unreadable permissions database" * 4}),
        ("no-project", {k: v for k, v in files.items() if k != project_file}),
        ("unexpected", files | {"extra.txt": b"unexpected"}),
        ("changed", files | {project_file: damaged.read_bytes()}),
    ):
        trial = output / (label + ".zip")
        with ZipFile(trial, "x") as z:
            for name, content in changed.items():
                z.writestr(name, content)
        cli(target, "restore", trial, sha(trial.read_bytes()), fail=True)
        assert not target.exists()
    cli(target, "restore", damaged, sha(damaged.read_bytes()), fail=True)
    assert not target.exists()
    cli(target, "restore", archive, digest)
    cli(target, "restore", archive, digest, fail=True)
    assert cli(target, "check") == checked
    with exclusive(target) as office:
        assert before == inventory(office)
        assert publication(office.store, key, "R3").checksum == stamp
        service = Service(office)
        assert request("author", "open")["model"] == current["model"]
        assert request("reader", "open")["model"] == original["model"]
        assert request("reader", "jobs")["items"] == [answer]
        item, = request("reader", "attachments")["items"]
        attachment = request("reader", "attachment", id=item["id"])
        assert sha(attachment["content"].encode()) == item["sha256"] == sha("Расход · 120".encode())
        args = dict(destination=EDWALL_PROFILE, schemaVersion=EDWALL, revision="R3")
        book = output / "restored.xlsx"
        book.write_bytes(request("reader", "export", format="XLSX", **args))
        assert read_package(book) == expected
        refused("reader", "open", project=other.id)
        refused("review", "export", format="CSV", **args)
        refused("reader", "attach", name="Rejected", content="Rejected")
        office.set_role("author", "Reader")
        assert request("author", "open")["model"] == original["model"]
        refused("author", "accept", generation=current["generation"])
        office.set_role("author", "Author")
        assert request("author", "open")["model"] == current["model"]
        request("author", "accept", generation=current["generation"])
        assert request("reader", "open")["model"] == current["model"]
        office.grant(key, "reader", "none")
        for op in ("open", "attachment", "jobs", "inventory", "export"):
            refused("reader", op, id=item["id"], format="XLSX", **args)
        replacement = office.issue("author", rotate=True)
        refused("author", "open")
        tokens["author"] = replacement
        assert request("author", "open")["model"] == current["model"]
    with exclusive(source) as office:
        assert inventory(office) == before
    result = dict(language=language, original=before, commands=checks, archive=digest,
                  revision=stamp, lastResult=sha(json.dumps(answer, sort_keys=True).encode()),
                  restored=True, changedSource=False)
    (output / "verified.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print("Restored", len(before["projects"]), "projects and", len(before["tables"]), "tables",
          "including private work, jobs, attachments, grants and published evidence", flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), *sys.argv[2:])
