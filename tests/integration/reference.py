"""Exercise both modes together on a separate local packaged installation."""
from pathlib import Path
import sys
import tempfile

from src.adapters.projects import ProjectStore
from src.server.rdl import REFERENCE
from tests.fixtures.publication import station
from tests.integration.server import Installation, ROOT
from tests.unit.test_server import request


def check(archive, ui=False):
    home = Path(tempfile.mkdtemp(dir=ROOT/".local/tmp", prefix="CFIHOS-EXE-"))
    print(home, flush=True)
    store = ProjectStore(home/"seed")
    seed = station(store)
    app = Installation(home, "Project", archive)
    app.cli("init")
    app.cli("import", store.path(seed.id))
    token = app.cli("issue", "test")
    app.cli("grant", seed.id, "test", "editor")

    def api(op, **data):
        return request(port, token, op, **data)

    with app.running() as port:
        ref = api("open", project=REFERENCE)
        ids = [c["id"] for c in ref["catalog"]["classes"] if c["code"]=="CFIHOS-30000521"]
        assert len(ids)==2
        copy = api("create", selection=",".join(ids), method="copy", code="DEMO", name="Локальная копия")["id"]
        start = api("open", project=copy)
        assert len(start["catalog"]["classes"])==8 and len(start["attributes"])==317
        assert not start["model"]["layers"]
        data = dict(project=copy, action="inherit", generation=start["generation"],
                    reason="Испытание", selection="*", method="inherit")
        plan = api("plan", **data)
        assert plan["counts"]["classes"]==2009 and plan["counts"]["attributes"]==1388
        assert api("open", project=copy)==start
        api("apply", **data)
        final = api("open", project=copy)
        assert len(final["catalog"]["classes"])==2017
        assert len(final["model"]["layers"])==1388 and len(final["attributes"])==1705
        assert api("open", project=REFERENCE)==ref
        print("2009 + 8 classes, 1388 + 317 attributes, preview and commit OK")
    app.cli("check")
    with app.running() as port:
        assert api("open", project=REFERENCE)==ref
        assert api("open", project=copy)==final
        print("Restart, source UID and mixed project snapshot verified")
        if ui:
            import csv
            from openpyxl import load_workbook
            from tests.integration.team import browser
            browser(home,port,dict(id=copy,editor=token),copy,"R1","reference")
            assert api("open", project=copy)==final
            folder = home / "Браузер"
            with (folder/"Matrix.csv").open(encoding="utf-8-sig",newline="") as stream:
                rows = list(csv.reader(stream))
            assert len(rows) > 2017
            assert {row[8] for row in rows[1:]} == {c["id"] for c in final["catalog"]["classes"]}
            book = load_workbook(folder/"Matrix.xlsx",read_only=True)
            try:
                assert rows == [[v or "" for v in row] for row in book["Matrix"].values]
            finally:
                book.close()
            print(len(rows)-1,"matching rows in both reports, unchanged project")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), "--ui" in sys.argv[2:])
