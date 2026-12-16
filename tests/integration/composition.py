"""Exercise the same composition after closing and reopening the local server."""
from pathlib import Path
import tempfile
import sys

from src.server.access import exclusive
from src.server.launch import running
from src.server.editor import create
from tests.fixtures.publication import station
from tests.unit.test_publication import publish
from tests.integration.team import ROOT, browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="composition-"))
    print(home,flush=True)
    with exclusive(home) as office:
        base = publish(office.store, station(office.store)).id
        from src.exchange.files import save
        from src.exchange.package import package
        data = package(office.store,base,"R1","SQL")
        csv = save(data,home/"csv","CSV")
        excel = save(data,home/"test.xlsx","XLSX")
        sources = [excel,*csv.glob("*.csv")]
        before = [f.read_bytes() for f in sources]
        keys = dict(base=base, excel=str(excel),csv=[str(f) for f in sources[1:]])
        keys["author"] = office.issue("author")
        key = create(office, "author", dict(name="Synthetic site",code=""))["id"]
        for role in ("Author","Reader"):
            name = role.lower()
            if name not in keys:
                keys[name] = office.issue(name)
            office.set_role(name,role)
            office.grant(base,name,"reader")
            office.grant(key,name,"editor")
    app = None
    desktop = sys.argv[1:] == ["--desktop"]
    if desktop:
        from tests.integration.desktop_full import exercise
        exercise(home, office.store.path(key), "composition", office.store.path(base),
                 {k:keys[k] for k in ("base","excel","csv")})
        home = home / "Desktop"
    elif len(sys.argv)>1:
        from tests.integration.server import Installation
        app = Installation(home,"packaged",Path(sys.argv[1]).resolve())
        app.cli("init")
        for project in (base,key):
            assert app.cli("import",office.store.path(project)) == project
        for role in ("Author","Reader"):
            name = role.lower()
            keys[name] = app.cli("issue",name)
            app.cli("role",name,role)
            app.cli("grant",base,name,"reader")
            app.cli("grant",key,name,"editor")
    for role in (() if desktop else ("author","reader")):
        folder = home / role
        folder.mkdir()
        with (app.running() if app else running(home)) as address:
            port = address if app else int(address[0].split(":")[-1])
            browser(folder,port,dict(keys,id=key,role=role),key,"R1","composition")
    assert before == [f.read_bytes() for f in sources]
    import csv
    import json
    with next((home/"author").rglob("changes.csv")).open(encoding="utf8",newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows and all(row["source"] == base and row["project"] == key for row in rows)
    assert any(json.loads(r["result"]).get("code")=="FLOW" for r in rows
               if json.loads(r["path"])[0]=="attributes")
