"""Build a reproducible R1/R2/R3 training station through the public store."""
from contextlib import ExitStack
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from src.adapters.projects import ProjectStore
from src.demo import publish, station
from src.exchange.files import save
from src.exchange.package import package


def build(folder):
    store = ProjectStore(Path(folder) / "store")
    # Freeze only identifiers and event times. Use the real publisher and exporter.
    serial = count(1)
    ticks = count()
    with ExitStack() as stack:
        for module in ("adapters.projects", "adapters.classes", "model.standard", "model.tagging"):
            stack.enter_context(patch(f"src.{module}.uuid4", lambda: UUID(int=next(serial), version=4)))
        for module in ("adapters.projects", "adapters.revisions"):
            stack.enter_context(patch(f"src.{module}.timestamp",
                                      lambda: f"2026-01-01T00:00:00.{next(ticks):06d}+00:00"))
        # These external names are part of the pinned training publication.
        project = publish(store, station(store, flow_name="Synapse_flow", pump_name="Synapse-T-PUMP"))
        with store.edit_standard(project) as model:
            key = next(k for k, row in model.requirements.items() if row["state"] == "optional")
            model.decide(key, "notApplicable", "Training FEED exception", author="Test engineer")
        project = publish(store, store.open(project.id))
        with store.edit_standard(project) as model:
            document, = model.documents.values()
            document.update(state="optional", reason="Training: passport optional at supply")
        publish(store, store.open(project.id))

    exports = Path(folder) / "exports"
    for revision in ("R1", "R2", "R3"):
        for target, version in (("EDWall-3D", "1.1.0"), ("Synapse", "1.0.0")):
            rows = package(store, project.id, revision, target, version)
            save(rows, exports / f"{target}_{revision}.xlsx", "XLSX")
            save(rows, exports / f"{target}_{revision}.csv", "CSV")
    return store, project.id, exports


def setup_station(cls):
    folder = cls.enterClassContext(TemporaryDirectory(prefix="station-"))
    cls.store, cls.key, cls.exports = build(folder)
