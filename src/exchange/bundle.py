"""Local Standard 3.0 envelope. Never change the selected Synapse contract."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from src.exchange import unit_bridge
from src.exchange.files import save
from src.exchange.reader import read_package
from src.i18n import tr
from src.model.unit_migration import migrate


def bundle(root, snapshot, rows, fmt, revision):
    if fmt not in ("CSV", "XLSX"):
        raise ValueError(tr("Choose Excel or CSV."))
    migration = migrate(snapshot.model)
    failed = [e["code"] for e in migration.entries if e["status"] == "failed"]
    if failed:
        raise ValueError(tr("Check the unit, range and example for these attributes.") +
                         " " + ", ".join(failed))
    suffix = ".xlsx" if fmt == "XLSX" else ""
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        standard = save(rows, folder / ("standard" + suffix), fmt)
        units = unit_bridge.write(migration.registry, folder / ("units" + suffix), fmt.lower())
        # Refuse incomplete writes or any loss, including silent Excel truncation.
        restored = unit_bridge.read(units, fmt.lower(), snapshot.model)
        if read_package(standard) != rows or not unit_bridge.same(restored, migration.registry):
            raise ValueError(tr("Export verification failed. Check the source data."))
        manifest = dict(version="3.0.0", revision=revision, format=fmt,
                        standard=rows["Manifest"][0]["schema_version"], units="1.0.0", files={})
        output = BytesIO()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    name = path.relative_to(folder).as_posix()
                    content = path.read_bytes()
                    manifest["files"][name] = sha256(content).hexdigest()
                    archive.writestr(name, content)
            archive.writestr("manifest.json", json.dumps(manifest, sort_keys=True))
        return output.getvalue()
