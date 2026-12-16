"""Synthetic full-size project, working-copy backup and replay."""
from pathlib import Path
from tempfile import TemporaryDirectory

from src.server.access import exclusive
from src.server.service import Service
from src.server.snapshot import backup, restore
from tests.unit.test_extended import plant


def check(root):
    def request(operation, **kw):
        return service.request(token, dict(op=operation, project=p.id, **kw))

    with exclusive(root) as office:
        p = plant(office.store, True)
        token = office.issue("creator")
        office.set_role("creator", "Creator")
        office.grant(p.id, "creator", "editor")
        service = Service(office)
        before = request("open")
        g = before["generation"]
        assert (len(before["classes"]), len(before["attributes"])) == (2009, 1705)
        request("take", generation=g)
        for i in range(2):
            request("apply", action="metadata", generation=g+i, name="Plant "+str(i),
                    code="PLANT", description="Synthetic", reason="Large model")
        request("undo", generation=g+2)
        archive = root / "backup.zip"
        restore(root / "restore", archive, backup(office, archive))
    with exclusive(root / "restore") as restored:
        service = Service(restored)
        assert request("open")["name"] == "Plant 0"
        request("redo", generation=g+3)
        request("accept", generation=g+4)
        last = request("open")
        assert last["name"] == "Plant 1" and last["model"] == before["model"]
        assert last["catalog"] == before["catalog"]
        print("Large model restoration and check-in passed")


if __name__ == "__main__":
    with TemporaryDirectory(dir=Path(".local/tmp").resolve()) as temp:
        check(Path(temp))
