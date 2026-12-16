"""Run the same automated tasks on an isolated two-edition fixture."""
import sys
import tempfile
from pathlib import Path

from src.server.launch import running
from tests.integration.exchange import generate, ROOT
from tests.integration.team import browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="ISM-"))
    print(home, flush=True)
    from tests.unit.test_queue import example
    import base64
    for item in example():
        (home/item["name"]).write_bytes(base64.b64decode(item["data"]))
    store, p, _ = generate(home / "exchange")
    if len(sys.argv) > 1:
        from tests.integration.server import Installation
        app = Installation(home, "server", Path(sys.argv[1]).resolve())
        app.cli("init")
        assert app.cli("import", store.path(p.id)) == p.id
        keys = {"id": p.id}
        for role in ("editor", "reader"):
            keys[role] = app.cli("issue", role)
            app.cli("grant", p.id, role, role)
        with app.running() as port:
            browser(home, port, keys, p.id, "R2", "ism")
    else:
        with running(home / "server", store.path(p.id)) as (address, link):
            browser(home, int(address.split(":")[-1]), {"url": link("editor"),
                    "reader": link("reader"), "id": p.id}, p.id, "R2", "ism")
