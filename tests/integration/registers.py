"""Synthetic reference data checks across server restarts."""
from pathlib import Path
import tempfile
import sys

from src.server.access import exclusive
from src.server.launch import running
from tests.unit.test_registers import synthetic
from src.adapters.intrinsic import resolve
from tests.integration.team import ROOT, browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="registers-"))
    print(home, flush=True)
    keys = {}
    with exclusive(home) as office:
        project = office.store.create("Synthetic")
        with office.store.edit_standard(project, include_classes=True) as (model, writer):
            resolve(model,writer,synthetic())
            from src.model.registers import edit, ASPECT_FIELDS
            providers = {v for group in ("template","schema","instance","convention")
                         for v in ASPECT_FIELDS[group].values()}
            for aspect in sorted(providers | {"SchemaInstancePropertyBackingList"}):
                folder = edit(model,dict(section="enumeration",Id=aspect,Aspect="Enumerations."+aspect))
                edit(model,dict(section="item",Id=aspect,Parent=folder,Code="01"))
            from src.model.standard import Attribute
            for code in ("A","B"):
                model.save_attribute(Attribute(code,code,"Synthetic"))
                writer.create("tag",code,code)
            stage = model.add_term("stages","FEED")
            discipline = model.add_term("disciplines","ME")
            source = model.add_term("sources","Synthetic")
            for attr in model.attributes:
                model.assign(attr,stage,discipline,source)
            from src.adapters.classes import catalog
            owner = next(c.id for c in catalog(writer._db).classes if c.code=="P")
            for attr in list(model.attributes)[:2]:
                model.decide("/".join((owner,attr,stage)),"optional","Exception")
        key = project.id
        for role in ("Author", "Reader"):
            name = role.lower()
            keys[name] = office.issue(name)
            office.set_role(name, role)
            office.grant(key, name, "editor" if role == "Author" else "reader")
    if sys.argv[1:] == ["--desktop"]:
        from tests.integration.desktop_full import exercise
        exercise(home, office.store.path(key), "registers")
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
            browser(folder, address if app else int(address[0].split(":")[-1]), dict(keys,id=key,role=name),key,"R1","registers")
