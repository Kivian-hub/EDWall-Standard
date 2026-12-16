"""Exercise each physical format on a separate disposable Synapse 2 copy."""
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from zipfile import ZipFile
import tempfile

from src.adapters.projects import ProjectStore
from src.exchange.contract import EXTENDED, ALL_TABLES
from src.exchange.files import save
from src.exchange.package import package
from tests.integration.rejections import damage, CASES
from tests.unit.test_extended import plant
from tests.unit.test_publication import publish
from tools.synapse_lab import LAB, copy_receiver, environment, manifest


def generate(out, large=False, limited=False):
    store = ProjectStore(out / "projects")
    p = plant(store, large, limited=limited)
    def export(rev, suffix=""):
        data = package(store, p.id, rev, "Synapse", EXTENDED)
        name = "Synapse-" + rev + suffix
        save(data, out / name, "CSV")
        save(data, out / (name + ".xlsx"), "XLSX")
        return data
    first = export("R1")
    if large:
        assert len(first["Classes"]) == 2009
        assert len(first["Attributes"]) == 1705
        assert len(first["ClassTemplates"]) == 408 and len(first["TemplateParts"]) == 816
        print("Synthetic volume", sum(map(len,first.values())), "rows", flush=True)
    with store.edit_standard(p) as m:
        key = next(k for k, a in m.attributes.items() if a.code == "UNIT")
        m.save_attribute(replace(m.attributes[key], length="5", example="01140"), key)
        m.definitions["template/Alternate"]["RegularExpression"] = "ALT-[0-9]{4}"
    publish(store, store.open(p.id))
    second = export("R2")
    assert export("R1", "-repeat") == first
    return store, p, {"R1":first,"R2":second}


def indexed(data):
    return {name: {tuple(row[k] for k in ALL_TABLES[name]["primary"]):row for row in rows}
            for name, rows in data.items()}


def receive(out, expected, fmt, site=None):
    active = json.loads(manifest(os.environ.get("SOMA_LAB_SLOT", "active")).read_text(encoding="utf8"))
    run = out / ("portal-" + fmt)
    copy_receiver(LAB / active["build"] / "portal", run)
    cases = dict(CASES, position=("TemplateParts","position","79"), changed=("ClassTemplates","expression","^.*$"),
                 role=("Classes","role","UNKNOWN"), purpose=("ClassTemplates","purpose","UNKNOWN"))
    list(damage(out, "Synapse", ".xlsx" if fmt == "xlsx" else "", cases, revision="R2" if "R2" in expected else "R1"))
    env = environment(run)
    env["SOMA_BROWSER"] = os.environ.get("SOMA_BROWSER", str(
        Path(os.environ["LOCALAPPDATA"]) / "ms-playwright" / "chromium_headless_shell-1255"
        / "chrome-headless-shell-win64" / "chrome-headless-shell.exe"))
    env["SOMA_LAB_SHA"] = active["sha256"]
    if any(t["limitation"] for t in expected["R1"]["ClassTemplates"]):
        env["SOMA_LAB_LIMITED"] = "1"
    if site:
        env["SOMA_SITE_PREFIX"] = site
        if "R2" in expected:
            env["SOMA_SITE_ROWS"] = str(sum(map(len,expected["R2"].values())))
    env["SOMA_LAB_COUNT"] = str(sum(map(len,expected["R1"].values())))
    cmd = ["node", "--permission", "--allow-fs-read=*", f"--allow-fs-write={run}",
           "--allow-worker", "--allow-child-process", str(Path(__file__).with_name("synapse.mjs")), fmt]
    if len(expected["R1"]["Classes"]) > 2000:
        env["SOMA_LAB_LARGE"] = "1"
    subprocess.run(cmd, cwd=run, env=env, check=True, timeout=360)
    path, = (run / "projects").glob("*/tags.sqlite")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT * FROM tag_geometry").fetchall() == [("0000000000000000000017","1140-UP-001")]
        assert db.execute("SELECT count(*) FROM tags").fetchone() == (23 if site else 11,)
        rows = db.execute("SELECT revision,content FROM soma_packages ORDER BY rowid").fetchall()
        assert [r[0] for r in rows] == list(expected)
        for rev, raw in rows:
            assert indexed(json.loads(raw)) == indexed(expected[rev])
        assert db.execute("SELECT count(*) FROM soma_history").fetchone() == (len(expected),)
        print(fmt, list(expected), "revisions identical, geometry and facts unchanged",flush=True)


def restored(out, archive):
    from tests.integration.server import Installation, digest, compare
    from tests.integration.team import browser
    from src.exchange.reader import read_package

    seed = out / "seed"
    seed.mkdir()
    store, p, expected = generate(seed)
    app = Installation(out, "primary", archive)
    app.cli("init")
    assert app.cli("import", store.path(p.id)) == p.id
    token = app.cli("issue", "guest")
    app.cli("grant", p.id, "guest", "reader")
    backup = out / "backup.zip"
    checksum = app.cli("backup", backup)
    assert digest(backup) == checksum
    target = Installation(out, "restored", archive)
    target.cli("restore", backup, checksum)
    assert app.cli("check") == target.cli("check")
    with target.running() as port:
        browser(out, port, dict(guest=token,id=p.id), p.id, "R2", "extended")
    for rev in ("R1","R2","R1-repeat"):
        name = "Synapse-" + rev
        for ext in (".zip", ".xlsx"):
            (out / "Браузер" / (name + ext)).rename(out / (name + ext))
        with ZipFile(out / (name + ".zip")) as z:
            assert set(z.namelist()) == {k + ".csv" for k in ALL_TABLES}
            z.extractall(out / name)
        for path in (out / name, out / (name + ".xlsx")):
            assert read_package(path) == expected[rev[:2]]
    back = out / "returned"
    assert target.cli("export", p.id, back) == p.id
    compare(store.path(p.id), back / store.path(p.id).name)
    print("Restored browser downloads and returned project verified", flush=True)
    return expected


if __name__ == "__main__":
    out = Path(tempfile.mkdtemp(dir=LAB, prefix="qa-"))
    print(out, flush=True)
    args = sys.argv[1:]
    if args and args[0] == "--large":
        args.pop(0)
        _, _, expected = generate(out, large=True)
    elif args and args[0] == "--limited":
        args.pop(0)
        _, _, expected = generate(out, limited=True)
        assert any(t["limitation"] == "dialect" for t in expected["R1"]["ClassTemplates"])
    elif args and args[0].endswith(".zip"):
        expected = restored(out, Path(args.pop(0)).resolve())
    else:
        _, _, expected = generate(out)
    for fmt in args or ["csv","xlsx"]:
        receive(out, expected, fmt)
