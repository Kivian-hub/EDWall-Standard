"""Use the same browser preference after a real restart with a different port."""
from pathlib import Path
import sys
import tempfile

from tests.integration.server import Installation
from tests.integration.team import browser, ROOT
from tests.fixtures.publication import station
from src.adapters.projects import ProjectStore
from tests.unit.test_publication import publish


def check(archive=None):
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="languages-"))
    print(home, flush=True)
    store = ProjectStore(home / "fixture")
    project = publish(store, station(store))
    app = Installation(home, "server", archive)
    app.cli("init")
    app.cli("import", store.path(project.id))
    token = app.cli("issue", "editor")
    app.cli("grant", project.id, "editor", "editor")
    previous = None
    for code in ("en", "ru"):
        with app.running() as port:
            assert previous != port
            previous = port
            keys = dict(editor=token, id=project.id, locale=code, legacy=bool(archive and "preview.9-" in archive.name))
            browser(home, port, keys, project.id, "R1", "languages")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
