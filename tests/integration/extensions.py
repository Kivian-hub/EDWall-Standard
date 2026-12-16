"""Synthetic reference data checks across server restarts."""
from pathlib import Path
import tempfile
import sys

from src.server.access import exclusive
from src.server.launch import running
from tests.integration.team import ROOT, browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="extensions-"))
    print(home, flush=True)
    keys = {}
    with exclusive(home) as office:
        project = office.store.create("Synthetic")
        with office.store.edit_standard(project, include_classes=True) as (model, writer):
            from tests.unit.test_extensions import seed, next_schema
            from src.adapters.classes import catalog
            owner = writer.create("tag","P","Pump").id
            seed(model,catalog(writer._db),owner)
            model.definitions["layout/Items"]["Rows"] = "20"
            next_schema(model)
        key = project.id
        for role in ("Author", "Reader"):
            name = role.lower()
            keys[name] = office.issue(name)
            office.set_role(name, role)
            office.grant(key, name, "editor" if role == "Author" else "reader")
    if sys.argv[1:] == ["--desktop"]:
        from tests.integration.desktop_full import exercise
        exercise(home, office.store.path(key), "extensions")
        sys.exit()
    app = None
    if len(sys.argv)>1:
        from tests.integration.server import Installation
        app = Installation(home, "packaged", Path(sys.argv[1]).resolve())
        app.cli("init")
        assert app.cli("import", office.store.path(key)) == key
        for name in keys:
            keys[name] = app.cli("issue", name)
            app.cli("role", name, name.title())
            app.cli("grant", key, name, "editor" if name == "author" else "reader")
    for name in keys:
        folder = home / name
        folder.mkdir()
        with (app.running() if app else running(home)) as address:
            browser(folder, address if app else int(address[0].split(":")[-1]), dict(keys,id=key,role=name),key,"R1","extensions")
