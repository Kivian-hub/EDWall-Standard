"""Run the same automated tasks on an isolated two-edition fixture."""
import tempfile
from pathlib import Path

from src.server.launch import running
from tests.integration.exchange import generate, ROOT
from tests.integration.team import browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="ISM-"))
    print(home, flush=True)
    store, p, _ = generate(home / "exchange")
    with running(home / "server", store.path(p.id)) as (address, link):
        browser(home, int(address.split(":")[-1]), {"url": link("editor"),
                "reader": link("reader"), "id": p.id}, p.id, "R2", "ism")
