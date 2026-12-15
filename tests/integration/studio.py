"""Isolated browser + reopened SQLite checks on the local Extended library."""
import tempfile
from pathlib import Path
from src.adapters.projects import ProjectStore
from src.adapters.revisions import transition
from src.exchange.package import package
from src.server.launch import running
from src.server.rdl import LIBRARY, HASH
from tests.fixtures.publication import station
from tests.integration.team import browser, ROOT
from tests.integration.server import digest
from tests.unit.test_publication import publish


def check():
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Студия-"))
    print(home, flush=True)
    seed = ProjectStore(home / "seed")
    p = publish(seed, station(seed))
    with running(home / "server", seed.path(p.id)) as (address, link):
        browser(home, int(address.split(":")[-1]), {"url": link("editor")}, p.id, "R1", "studio")
    store = ProjectStore(home / "server/projects")
    projects, errors = store.catalog()
    assert not errors
    models = {p.name:p for p in projects}
    full = models["Полная библиотека"]
    catalog = store.read_classes(full.id)
    model = store.read_standard(full.id)
    assert (len(catalog.classes),len(catalog.parents),len(catalog.installations)) == (2009,1678,911)
    assert (len(model.attributes),len(model.requirements)) == (1388,8725)
    with running(home / "server", seed.path(p.id)):
        print("All projects reopened in demo server")
    pump = models["Станция CFIHOS"]
    m = store.read_standard(pump.id)
    cat = store.read_classes(pump.id)
    pumps = [c for c in cat.classes if c.code=="CFIHOS-30000521"]
    assert sorted(c.role for c in pumps) == ["equipment","tag"]
    assert len(m.requirements)>=397 and len(m.layers)>260
    assert len(cat.installations)>0
    for state in ("review","approved","published"):
        pump = transition(store, pump, state, "Учебный автор", "Проверка")
    for destination in ("SQL", "Synapse"):
        rows = package(store, pump.id, "R1", destination)
        assert len(rows["Attributes"])==317 and len(rows["Classes"])==8
        assert len(rows["Requirements"])>=433
    manual = models["Ручная модель"]
    m = store.read_standard(manual.id)
    assert len(m.attributes)==1 and len(m.requirements)==1 and len(m.documents)==1
    for state in ("review","approved","published"):
        manual = transition(store, manual, state, "Учебный автор", "Проверка")
    rows = package(store,manual.id,"R1","SQL")
    assert len(rows["Requirements"])==2 and len(rows["DocumentRequirements"])==2
    assert digest(LIBRARY)==HASH
    print("Reopen, inherited requirements/documents, 22 tables, immutable CFIHOS OK")


if __name__ == "__main__":
    check()
