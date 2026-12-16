"""Four global capacities in a local synthetic office."""
import tempfile
from pathlib import Path

from src.server.access import exclusive
from src.server.launch import running
from tests.fixtures.publication import station
from tests.integration.team import ROOT, browser


if __name__ == "__main__":
    home = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Roles-"))
    print(home, flush=True)
    tokens = {}
    with exclusive(home) as office:
        project = station(office.store)
        tokens["id"] = project.id
        for role in ("Administrator","Creator","Author","Reader"):
            name = role.lower()
            tokens[name] = office.issue(name)
            office.set_role(name,role)
            office.grant(project.id,name,"editor")
    with running(home) as (address, link):
        browser(home,int(address.split(":")[-1]),tokens,project.id,"R1","management")
