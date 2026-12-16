"""Real Synapse Desktop snapshot. Only the three public demo assets are copied from data."""
from contextlib import closing
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from tests.integration.exchange import ROOT, Path, generate, indexed

BASE = ROOT / ".local/synapse-lab/base"


def receive(out, expected, fmt):
    from tests.integration.rejections import damage
    list(damage(out, "Synapse", ".xlsx" if fmt == "xlsx" else ""))
    run = out / ("portal-" + fmt)
    run.mkdir()
    for folder in ("db", "dist", "public", "src"):
        shutil.copytree(BASE / folder, run / folder)
    for source in [*BASE.glob("*.mjs"), BASE / "package.json", BASE / "soma-schema.json"]:
        shutil.copyfile(source, run / source.name)
    for relative in ("launcher/portal.ico", "data/tags.csv", "data/scan-properties.json", "data/plant-room.ifc"):
        (run / relative).parent.mkdir(exist_ok=True)
        shutil.copyfile(BASE / relative, run / relative)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PORTAL_", "NODE_"))}
    for key in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
        env[key] = str(run)
    env["NODE_DISABLE_COMPILE_CACHE"] = "1"
    env["SOMA_BROWSER"] = os.environ.get("SOMA_BROWSER", str(
        Path(os.environ["LOCALAPPDATA"]) / "ms-playwright" / "chromium_headless_shell-1255"
        / "chrome-headless-shell-win64" / "chrome-headless-shell.exe"))
    cmd = ["node", "--permission", "--allow-fs-read=*", f"--allow-fs-write={run}",
           "--allow-worker", "--allow-child-process", str(Path(__file__).with_suffix(".mjs")), fmt]
    subprocess.run(cmd, cwd=run, env=env, check=True, timeout=140)
    path, = (run / "projects").glob("*/tags.sqlite")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT * FROM tag_geometry").fetchall() == [
            ("0000000000000000000017", "1140-UP-001")]
        assert db.execute("SELECT count(*) FROM tags").fetchone() == (4,)
        rows = db.execute("SELECT revision,content FROM soma_packages ORDER BY rowid").fetchall()
        assert [r[0] for r in rows] == ["R1", "R2"]
        for rev, raw in rows:
            assert indexed(json.loads(raw)) == indexed(expected["Synapse", rev])
        assert db.execute("SELECT count(*) FROM soma_history").fetchone() == (2,)
        print(fmt, "both editions identical to publications, geometry unchanged")


if __name__ == "__main__":
    out = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Synapse-"))
    print(out, flush=True)
    _, _, expected = generate(out, ("Synapse",))
    for fmt in sys.argv[1:] or ["csv", "xlsx"]:
        receive(out, expected, fmt)
