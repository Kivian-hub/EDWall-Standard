"""Synthetic layer precedence and revert checks in the browser editor."""
from pathlib import Path
import tempfile

from src.server.access import exclusive
from src.server.launch import running
from src.demo import station
from tests.integration.team import ROOT, browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="layers-"))
    print(home, flush=True)
    projects = {}
    with exclusive(home) as office:
        token = office.issue("author")
        office.set_role("author", "Author")
        for locale in ("en", "ru"):
            key = station(office.store).id
            office.grant(key, "author", "editor")
            projects[locale] = key
    with running(home) as address:
        for locale, key in projects.items():
            folder = home / locale
            folder.mkdir()
            browser(folder, int(address[0].split(":")[-1]),
                    dict(author=token, id=key, locale=locale), key, "R1", "layers")
    print("Base, corporate, customer and project precedence, revert and effective values OK")
