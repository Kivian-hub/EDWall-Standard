"""Isolated browser + reopened SQLite checks on the local Extended library."""
import json
import tempfile
from pathlib import Path
from src.adapters.projects import ProjectStore
from src.adapters.revisions import transition
from src.exchange.package import package
from src.exchange.files import save
from tests.integration.workbook import read_xlsx
from tests.unit.test_csv import read_csv
from src.server.launch import running
from src.server.rdl import LIBRARY, HASH, REFERENCE, database, proposals
from tests.unit.test_server import request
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
        port = int(address.split(":")[-1])
        def login(role):
            return request(port,link(role).split("#open=")[1],"redeem")["token"]
        editor,reader,reviewer = (login(role) for role in ("editor","reader","reviewer"))
        request(port,reviewer,"open",403,project=REFERENCE)
        request(port,reader,"create",403,project=REFERENCE,selection="*",name="Нет прав",code="X")
        for user in (reader,editor):
            for op in ("apply","plan","edit","review","published","export"):
                request(port,user,op,403,project=REFERENCE)
        source = request(port,reader,"open",project=REFERENCE)
        assert source["reference"] and not source["actions"]
        assert len(source["catalog"]["classes"])==2009 and len(source["attributes"])==1388
        assert all(item["id"]==item["origin"]["record_id"] for item in source["catalog"]["classes"])
        browser(home,port,{"url":link("editor")},p.id,"R1","studio")
        assert source==request(port,editor,"open",project=REFERENCE)
        projects = request(port,editor,"list")["projects"]
        clone = next(row for row in projects if row["name"]=="Копия насоса")
        selected = ",".join(c["id"] for c in source["catalog"]["classes"] if c["code"]=="CFIHOS-30000521")
        before = request(port,editor,"open",project=clone["id"])
        for method,keys in (("copy",selected),("invalid",selected),("inherit","missing")):
            request(port,editor,"apply",422,project=clone["id"],action="inherit",method=method,
                    selection=keys,generation=clone["generation"],reason="Повтор или ошибка")
        assert before==request(port,editor,"open",project=clone["id"])
    store = ProjectStore(home / "server/projects")
    projects, errors = store.catalog()
    assert not errors
    models = {p.name:p for p in projects}
    assert "CFIHOS Extended" not in models
    copy = models["Копия насоса"]
    copied, objects = store.read_standard(copy.id), store.read_classes(copy.id)
    records = copied.basis["copies"]
    assert sum(r["group"]=="classes" for r in records.values())==8
    local = {k for k,r in records.items() if r["group"]=="attributes"}
    assert len(local)==317 and not (local & copied.layers.keys())
    assert all(records[k]["uid"]!=k and records[k]["checksum"]==HASH for k in local)
    assert any(c.code=="P-LOCAL" and c.origin.source=="PROJECT" for c in objects.classes)
    assert any(c.code=="CFIHOS-30000521" and c.origin.source=="CFIHOS" for c in objects.classes)
    assert any(copied.attributes[k].ru=="Проектное свойство" for k in local)
    assert any(r.origin.source=="PROJECT" for r in objects.installations)
    assert len([v for v in copied.requirements.values() if "copied" in v])>=397
    copy = publish(store,copy)
    for dest in ("SQL","Synapse"):
        bundle = package(store,copy.id,"R1",dest)
        assert sum(r["reason"]=="Независимый перенос из CFIHOS" for r in bundle["Overrides"])==325
        assert read_csv(save(bundle,home/(dest+"-copy"),"CSV"))==bundle
        assert read_xlsx(save(bundle,home/(dest+"-copy.xlsx"),"XLSX"))==bundle
    print("Reference immutable, mixed inheritance and copy, provenance and reopen OK",flush=True)
    full = models["Полная библиотека"]
    catalog = store.read_classes(full.id)
    model = store.read_standard(full.id)
    assert (len(catalog.classes),len(catalog.parents),len(catalog.installations)) == (2009,1678,911)
    assert (len(model.attributes),len(model.requirements)) == (1388,8725)
    chosen = {k:layer for k,layer in model.layers.items() if layer["base"]["unresolved"]}
    assert len(chosen)==35 and sum(len(model.attributes[k].values) for k in chosen)==132
    with database() as db:
        codes = set()
        for k, layer in chosen.items():
            assert layer["base"]["value"]["kind"]=="text" and model.attributes[k].kind=="list"
            source = layer["base"]["picklist"]
            (uid, raw), = db.execute("""SELECT uid, raw FROM record WHERE sheet='property picklist'
                AND status='STANDARD' AND lower(json_extract(raw,'$[1]'))=lower(?)""",(source,))
            code, name, *_ = json.loads(raw)
            assert source != name and layer["project"]["author"]=="editor" and code in layer["project"]["reason"]
            codes.add(code)
            values = [json.loads(v) for v, in db.execute("""SELECT r.raw FROM record r JOIN link l ON r.uid=l.src
                WHERE l.dst=? AND l.field='B' AND r.sheet='property picklist value' AND r.status='STANDARD'""",(uid,))]
            assert {v[2]:v[3] or v[2] for v in values}==model.attributes[k].values
        assert len(codes)==23 and not proposals(model)
    for state in ("review", "approved", "published"):
        full = transition(store, full, state, "Учебный автор", "Проверка библиотеки")
    for destination in ("SQL", "Synapse"):
        rows = package(store,full.id,"R1",destination)
        assert len(rows)==22 and len(rows["Requirements"])==10369
        for fmt, read in (("CSV",read_csv),("XLSX",read_xlsx)):
            path = home / (destination+(".xlsx" if fmt=="XLSX" else "-csv"))
            assert read(save(rows,path,fmt))==rows
            print("Extended",destination,fmt,"round trip OK",flush=True)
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
