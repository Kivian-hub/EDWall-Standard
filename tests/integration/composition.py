"""Exercise the same composition after closing and reopening the local server."""
from pathlib import Path
import tempfile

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
    for role in ("author","reader"):
        folder = home / role
        folder.mkdir()
        with running(home) as (address, link):
            browser(folder,int(address.split(":")[-1]),dict(keys,id=key,role=role),key,"R1","composition")
    assert before == [f.read_bytes() for f in sources]
