"""Produce files only from a checked publication, never from a client path."""
from src.i18n import tr
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from src.exchange.files import save
from src.exchange.inventory import TABLE_LABELS, coverage, rule_report, source_titles, transfer_status
from src.exchange.contract import EDWALL, EDWALL_PROFILE, VERSION
from src.adapters.revisions import publication
from src.exchange.package import Package
from src.exchange.synapse import blockers, limitations
from src.model.profiles import DESTINATIONS, profile_label
from src.server.cancel import checkpoint


def download(office, key, data):
    checkpoint()
    destination, rev = data["destination"], data["revision"]
    label = profile_label(destination)
    snapshot = publication(office.store, key, rev)
    checkpoint()
    version = data.get("schemaVersion", VERSION)
    if version == EDWALL and data.get("bundle"):
        raise ValueError(tr('Select CSV in ZIP or XLSX for EDWall-3D.'))
    if destination == "Synapse":
        issues = blockers(snapshot.model, snapshot.catalog, version)
        if issues:
            message = "\n".join([rev + " · " + label + " · " + version, *issues])
            if data["op"] == "inventory":
                return dict(description=message, blocked=True)
            raise ValueError(message)
    checkpoint()
    rows = Package(snapshot,destination,version).assemble()
    checkpoint()
    if data["op"] == "inventory":
        lines = [rev + " · " + label + " · " + version,
                 tr('Profile ') + rows["Manifest"][0]["profile_version"]]
        if destination == EDWALL_PROFILE:
            from src.exchange.edwall import limitations as mask_limitations
            lines.append(tr('Complete publication snapshot included.'))
            lines.extend(mask_limitations(rows))
        else:
            lines.insert(1, tr(DESTINATIONS[destination]))
        if data.get("bundle") == "3.0.0":
            lines.insert(0, tr("Local archive with units") + " · 3.0.0")
        lines.extend(limitations(rows, snapshot.catalog))
        sources = [f"{item['name']} · {item['version']}" for item in rows["Sources"]]
        tables = {table: len(items) for table, items in rows.items()}
        description = lines + sources + [f"{table} · {count}" for table, count in tables.items()]
        status = transfer_status(rows)
        notes = [lines[0], tr("Profile ") + rows["Manifest"][0]["profile_version"],
                 *coverage(rows, snapshot, status)]
        if data.get("bundle") == "3.0.0":
            notes.insert(1, rev + " · " + label + " · " + version)
        return dict(description="\n".join(description), notes=notes, tables=tables,
                    transfer=status, ruleReport=rule_report(rows, snapshot, status),
                    sources=source_titles(rows, snapshot, office.store.open(key).name),
                    projectSource=next(i for i, row in enumerate(rows["Sources"]) if row["id"] == "project"),
                    tableLabels={key: tr(TABLE_LABELS[key]) for key in tables})
    if data.get("bundle") == "3.0.0":
        from src.exchange.bundle import bundle
        return bundle(office.root, snapshot, rows, data["format"], rev)
    checkpoint()
    return encode(office, rows, data["format"])


def encode(office, rows, fmt):
    checkpoint()
    if fmt not in ("CSV", "XLSX"):
        raise ValueError(tr("Choose Excel or CSV."))

    def progress(n, name):
        checkpoint()

    with TemporaryDirectory(dir=office.root) as folder:
        path = save(rows, Path(folder) / "standard", fmt, progress)
        checkpoint()
        if fmt == "XLSX":
            checkpoint()
            return path.read_bytes()
        archive = path.with_suffix(".zip")
        checkpoint()
        with ZipFile(archive, "x", ZIP_DEFLATED) as output:
            for file in path.glob("*.csv"):
                checkpoint()
                output.write(file, file.name)
            checkpoint()
        checkpoint()
        return archive.read_bytes()
