"""Reopen all 23 Soma views from one restored office with synthetic publications."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile

from src.adapters.projects import ProjectStore
from src.exchange.contract import EXTENDED
from src.exchange.files import save
from src.exchange.package import package
from src.model import registers
from tests.integration.server import Installation, ROOT, digest, compare
from tests.integration.team import browser
from tests.unit.test_extended import plant
from tests.unit.test_publication import publish
from tests.unit.test_server import request


def station(store):
    project = plant(store)
    cat = store.read_classes(project.id)
    pump = next(c.id for c in cat.classes if c.role=="tag" and c.code=="PUMP")
    with store.edit_standard(project) as model:
        def add(section, code, **fields):
            return registers.edit(model,dict(section=section,Id=code,**fields))
        attrs = {a.code:k for k,a in model.attributes.items()}
        unit = attrs["UNIT"]
        model.save_attribute(replace(model.attributes[unit],length="5",example="01140"),unit)
        template = model.definitions["template/Alternate"]
        template["RegularExpression"] = "ALT-[0-9]{4}"
        target = "class/"+pump
        measure = add("measure","VolumeFlow")
        for code,symbol in [("H","m³/h"),("S","l/s")]:
            ref = add("unit",code,Symbol=symbol,System="Metric")
            add("allowed",code,Unit=ref,Measure=measure)
        convention = add("convention","Site")
        add("mapping","Pump",Convention=convention,Target=target,Code="01")
        add("mapping","Flow",Convention=convention,Target="attribute/"+attrs["FLOW"],Code="01")
        levels = [add("level",n,Presence=v) for n,v in
                  [("0","Optional"),("5","Preferred"),("8","Required")]]
        cycle = add("cycle","Project",Role="tag",Levels=",".join(levels))
        model.definitions[target] = dict(cycle=cycle,classification="",abstract=False,obsolete=False,sortOrder=None)
        for level in levels:
            add("gate","Passport"+level,Target="document/"+next(iter(model.documents)),Level=level)
            add("gate","Area"+level,Target="property/"+pump+"/"+attrs["AREA"],Level=level)
        tree = add("taxonomy","Discipline",Role="tag")
        node = add("node","Mechanical",Parent=tree)
        add("membership","Team",Node=node,Target=target)
        model.validate_classes(cat)
    return publish(store,store.open(project.id)),pump


def prepare(port,user,base,pump,site):
    def call(op,key=base,**kw):
        return request(port,user,op,project=key,**kw)
    call("link",folder="public")
    call("favourites",version="0",lists=json.dumps({"Pumps":["classes/"+pump]}))
    info = call("open",site)
    call("take",site,generation=info["generation"])
    info = call("open",site)
    args = dict(pins=json.dumps([dict(id=base,revision="R1")]),choices="{}",
                generation=info["generation"],started=info["lock"]["started"],reason="Initial pin")
    plan = call("composePreview",site,**args)
    assert not plan["unresolved"]
    call("composeSave",site,**args,fingerprint=plan["fingerprint"])
    call("accept",site,generation=call("open",site)["generation"])
    return call("open")["model"]


def check(archive):
    home = Path(tempfile.mkdtemp(dir=ROOT/".local/tmp", prefix="review-"))
    print(home,flush=True)
    store = ProjectStore(home/"seed")
    project,pump = station(store)
    base = project.id
    site = store.create("Site").id
    workbook = home/"review.xlsx"
    save(package(store,base,"R2","Synapse",EXTENDED),workbook,"XLSX")
    original = digest(workbook)
    app = Installation(home,"original",archive)
    app.cli("init")
    for key in (base,site):
        assert app.cli("import",store.path(key))==key
    user = app.cli("issue","inspector")
    app.cli("role","inspector","Administrator")
    reader = app.cli("issue","observer")
    app.cli("role","observer","Reader")
    for key in (base,site):
        app.cli("grant",key,"inspector","editor")
        app.cli("grant",key,"observer","reader")
    with app.running() as port:
        before = prepare(port,user,base,pump,site)
    backup = home/"backup.zip"
    checksum = app.cli("backup",backup)
    assert digest(backup)==checksum
    restored = Installation(home,"restored",archive)
    restored.cli("restore",backup,checksum)
    assert app.cli("check")==restored.cli("check")
    with restored.running() as port:
        browser(home,port,dict(editor=user,reader=reader,id=base,site=site,pump=pump,
                               workbook=str(workbook)),base,"R2","review")
        after = request(port,user,"open",project=base)
        assert after["model"]==before and not after["lock"]
    assert digest(workbook)==original
    assert restored.cli("export",base,home/"returned")==base
    compare(store.path(base),home/"returned"/store.path(base).name)
    assert len(list((home/"Браузер").glob("S??.png")))==23
    print("All 23 views after restore, unchanged R1/R2 project, input and reader restrictions OK")


if __name__=="__main__":
    check(Path(sys.argv[1]).resolve())
