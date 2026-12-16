"""Browser exercises run against source or the restored server distribution."""
import json
import os
import subprocess
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from src.server.access import exclusive
from src.server.http import listen
from tests.fixtures.publication import station
from tests.unit.test_server import request

ROOT = Path(__file__).resolve().parents[2]
ROLES = dict(alex="editor", bob="editor", guest="reader", ira="reviewer")


def browser(root, port, keys, key, revision, script="team"):
    run = root / ("browser-" + keys["locale"] if script == "languages" else "Браузер")
    run.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("NODE_")}
    for name in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
        env[name] = str(run)
    env["NODE_DISABLE_COMPILE_CACHE"] = "1"
    env["SOMA_BROWSER"] = str(Path(os.environ.get("SOMA_QA_BROWSER_DIR", os.environ["LOCALAPPDATA"])) / "ms-playwright"
                              / "chromium_headless_shell-1255/chrome-headless-shell-win64/chrome-headless-shell.exe")
    cmd = ["node", "--permission", "--allow-fs-read=*", f"--allow-fs-write={run}",
           "--allow-child-process", "--allow-worker", str(Path(__file__).with_name(script + ".mjs"))]
    payload = dict(url="http://127.0.0.1:" + str(port), keys=keys, revision=revision)
    subprocess.run(cmd, input=json.dumps(payload).encode(), cwd=run, env=env, check=True, timeout=145)
    if script != "team":
        return
    events = request(port, keys["guest"], "open", project=key)["events"][-7:]
    assert [(e["author"], e["state"]) for e in events] == [
        ("alex", "edit"), ("alex", "review"), ("ira", "returned"), ("bob", "edit"),
        ("bob", "review"), ("ira", "approved"), ("bob", "published")]
    for e in events:
        assert datetime.fromisoformat(e["time"]).tzinfo and e["reason"] and e["revision"] == revision
    assert events[0]["changes"]["after"] == events[3]["changes"]["before"]


if __name__ == "__main__":
    root = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Команда-"))
    print(root, flush=True)
    with exclusive(root) as office:
        key, other = [station(office.store).id for _ in range(2)]
        keys = {user: office.issue(user) for user in (*ROLES, "oleg")}
        for name, role in ROLES.items():
            office.grant(key, name, role)
        office.grant(other, "oleg", "reviewer")
        with listen(office) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                browser(root, server.server_port, keys, key, "R1")
            finally:
                server.shutdown()
