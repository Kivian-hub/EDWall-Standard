"""Check the real local distribution and an isolated copy with one broken header."""

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from src.adapters.cfihos import PROFILE, verify_local

ROOT = Path(__file__).resolve().parents[2]


def run():
    folder = ROOT / ".local/sources/cfihos-2.0"
    qa = ROOT / ".local/qa/08"
    qa.mkdir(parents=True, exist_ok=True)
    broken = Path(tempfile.mkdtemp(dir=qa, prefix="bad-header-"))
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    name = profile["files"]["C-ST-001"]["file"]
    source = folder / name
    damaged = broken / name
    with ZipFile(source) as book, ZipFile(damaged, "w", ZIP_DEFLATED) as out:
        for item in book.namelist():
            data = book.read(item)
            if item == "xl/worksheets/sheet33.xml":
                data, changed = re.subn(rb'<c r="B1" t="s"><v>\d+</v></c>',
                                        b'<c r="B1" t="inlineStr"><is><t>BROKEN</t></is></c>', data)
                assert changed == 1
            out.writestr(item, data)
    print(damaged, flush=True)
    original = hashlib.sha256(source.read_bytes()).digest()
    negative = hashlib.sha256(damaged.read_bytes()).digest()
    attempts = []

    def read_only(event, args):
        if (event == "open" and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)
                or event == "sqlite3.connect" or event.startswith("socket.")):
            attempts.append(event)
            raise AssertionError(event)

    sys.addaudithook(read_only)
    results = verify_local(folder)
    assert len(results) == 40
    assert sum(t["fields"] for t in results.values()) == 416
    assert sum(t["rows"] for t in results.values()) == 56877
    assert sum(t["terminated"] for t in results.values()) == 4581
    try:
        verify_local(broken)
    except ValueError as error:
        print(error)
        assert all(x in str(error) for x in ["tag class!B1", "tag class name", "BROKEN"])
    else:
        raise AssertionError("Broken header accepted")
    assert results == verify_local(folder)
    assert original == hashlib.sha256(source.read_bytes()).digest()
    assert negative == hashlib.sha256(damaged.read_bytes()).digest()
    assert not attempts
    print("OK: original, rejected copy, retry. No Python writes, SQLite connections or network.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    run()
