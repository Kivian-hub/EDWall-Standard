"""Produce files only from a checked publication, never from a client path."""
from src.i18n import tr
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from src.exchange.files import save
from src.exchange.package import package
from src.model.profiles import DESTINATIONS


def download(office, key, data):
    destination, rev = data["destination"], data["revision"]
    rows = package(office.store, key, rev, destination)
    if data["op"] == "inventory":
        lines = [rev + " · " + destination, tr(DESTINATIONS[destination]),
                 tr('Profile ') + rows["Manifest"][0]["profile_version"]]
        lines.extend(f"{item['name']} · {item['version']}" for item in rows["Sources"])
        lines.extend(f"{table} · {len(items)}" for table, items in rows.items())
        return dict(description="\n".join(lines))
    fmt = data["format"]
    with TemporaryDirectory(dir=office.root) as folder:
        path = save(rows, Path(folder) / "standard", fmt)
        if fmt == "XLSX":
            return path.read_bytes()
        archive = path.with_suffix(".zip")
        with ZipFile(archive, "x", ZIP_DEFLATED) as output:
            for file in path.glob("*.csv"):
                output.write(file, file.name)
        return archive.read_bytes()
