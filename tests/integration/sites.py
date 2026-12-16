"""Replay three composition decisions on separate, disposable Synapse copies."""
from pathlib import Path
import tempfile

from src.exchange.files import save
from src.exchange.reader import read_package
from tests.integration.synapse_lab import LAB, receive
from tests.unit.test_composition import Composition


def check(root, prefix, expected):
    out = root / {"01140":"accept", "140":"exception", "1140":"defer"}[prefix]
    out.mkdir()
    print(out, flush=True)
    for rev, data in [*expected.items(), ("R1-repeat", expected["R1"])]:
        for fmt, suffix in (("CSV",""), ("XLSX",".xlsx")):
            path = save(data, out / ("Synapse-"+rev+suffix), fmt)
            assert read_package(path) == data
    for fmt in ("csv","xlsx"):
        receive(out, expected, fmt, prefix)


if __name__ == "__main__":
    folder = Path(tempfile.mkdtemp(dir=LAB, prefix="sites-"))
    fixture = Composition()
    fixture.setUp()
    try:
        fixture.three_editions(lambda prefix, rows: check(folder, prefix, rows))
    finally:
        fixture.doCleanups()
