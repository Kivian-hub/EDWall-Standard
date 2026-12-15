"""All four recipients use exactly the same pair of publications."""
import tempfile
from pathlib import Path

from tests.integration.exchange import ROOT, generate
from tests.integration.postgres_files import receiver, same_rows
from tests.integration.synapse import receive


def check(out, project, expected):
    csv = receiver(out, project, expected, "")
    book = receiver(out, project, expected, ".xlsx")
    for rev in ("R1", "R2"):
        assert same_rows(csv[rev], book[rev])
    for fmt in ("csv", "xlsx"):
        receive(out, expected, fmt)
    print("Four routes OK", out)


if __name__ == "__main__":
    out = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Маршруты-"))
    _, project, expected = generate(out)
    check(out, project, expected)
