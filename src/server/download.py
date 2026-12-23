"""Produce files only from a checked publication, never from a client path."""
from src.i18n import tr
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from src.exchange.files import save
from src.exchange.contract import EDWALL, EDWALL_PROFILE, VERSION
from src.adapters.revisions import publication
from src.exchange.package import Package
from src.exchange.synapse import blockers, limitations
from src.model.profiles import DESTINATIONS


def download(office, key, data):
    destination, rev = data["destination"], data["revision"]
    snapshot = publication(office.store, key, rev)
    version = data.get("schemaVersion", VERSION)
    if version == EDWALL and data.get("bundle"):
        raise ValueError(tr('Select CSV in ZIP or XLSX for EDWall-3D.'))
    if destination == "Synapse":
        issues = blockers(snapshot.model, snapshot.catalog, version)
        if issues:
            message = "\n".join([rev+" · Synapse · "+version, *issues])
            if data["op"] == "inventory":
                return dict(description=message, blocked=True)
            raise ValueError(message)
    rows = Package(snapshot,destination,version).assemble()
    if data["op"] == "inventory":
        lines = [rev + " · " + destination + " · " + version,
                 tr('Profile ') + rows["Manifest"][0]["profile_version"]]
        if destination == EDWALL_PROFILE:
            from src.exchange.edwall import limitations as mask_limitations
            lines.append(tr('Complete publication snapshot included.'))
            lines.extend(mask_limitations(rows))
        else:
            lines.insert(1, tr(DESTINATIONS[destination]))
        lines.extend(limitations(rows, snapshot.catalog))
        sources = [f"{item['name']} · {item['version']}" for item in rows["Sources"]]
        tables = {table: len(items) for table, items in rows.items()}
        description = lines + sources + [f"{table} · {count}" for table, count in tables.items()]
        return dict(description="\n".join(description), notes=lines, sources=sources, tables=tables)
    if data.get("bundle") == "3.0.0":
        from src.exchange.bundle import bundle
        return bundle(office.root, snapshot, rows, data["format"], rev)
    return encode(office, rows, data["format"])


def encode(office, rows, fmt):
    if fmt not in ("CSV", "XLSX"):
        raise ValueError(tr("Choose Excel or CSV."))
    with TemporaryDirectory(dir=office.root) as folder:
        path = save(rows, Path(folder) / "standard", fmt)
        if fmt == "XLSX":
            return path.read_bytes()
        archive = path.with_suffix(".zip")
        with ZipFile(archive, "x", ZIP_DEFLATED) as output:
            for file in path.glob("*.csv"):
                output.write(file, file.name)
        return archive.read_bytes()
