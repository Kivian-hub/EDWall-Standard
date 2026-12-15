"""Measure a fresh unpacking without Python on the application search path."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from src.adapters.library import LIBRARY
from src.exchange.reader import read_package
from tests.integration.exchange import ROOT, generate, indexed
from tests.integration.exe_06 import launch


def sample(process):
    # PROCESS_MEMORY_COUNTERS_EX: DWORD cb, DWORD faults, nine SIZE_T fields.
    counters = (ctypes.c_size_t * 10)()
    size = ctypes.sizeof(counters)
    if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(process._handle)),
                                              ctypes.byref(counters), size):
        return counters[9]
    if process.poll() is None:
        raise ctypes.WinError()
    return 0


def run(archive):
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert (archive.parent / "SHA256SUMS.txt").read_text().split() == [digest, archive.name]
    work = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Кандидат-"))
    print(work, flush=True)
    with zipfile.ZipFile(archive) as book:
        assert all(n.startswith("Soma/") and ".local/" not in n and ".." not in n.split("/") for n in book.namelist())
        book.extractall(work)
    folder = work / "Soma"
    version, revision = (folder / "VERSION.txt").read_text().split()
    assert revision[:10] == archive.parent.name and version in archive.name
    exe = folder / "Soma.exe"
    root = folder / ".local"
    data = root / "diagnostics"
    _, p, expected = generate(data)
    shutil.copytree(data / "projects", root / "projects")
    (root / "library").mkdir()
    shutil.copy(LIBRARY, root / "library")
    temp = root / "tmp"
    temp.mkdir()
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR")}
    env.update(PATH=os.environ["SYSTEMROOT"] + r"\System32", TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    startup = subprocess.STARTUPINFO()
    startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    reports = []
    for i in range(5):
        (data / "ready").unlink(missing_ok=True)
        start = time.perf_counter()
        opened = peak = 0
        with subprocess.Popen([exe, "--diagnostics"], cwd=folder, env=env, startupinfo=startup) as proc:
            while proc.poll() is None:
                peak = max(peak, sample(proc))
                elapsed = time.perf_counter() - start
                if not opened and (data / "ready").exists():
                    opened = elapsed * 1000
                if elapsed > 160:
                    proc.kill()
                    raise TimeoutError(work)
                time.sleep(.1)
            if proc.returncode:
                raise RuntimeError((temp / "diagnostics-error.txt").read_text("utf8"))
        row = json.loads((data / "metrics.json").read_text())
        row.update(open=opened, MiB=peak / 1048576)
        assert opened and peak
        reports.append(row)
        print(i, {k:round(v, 1) for k,v in row.items()}, flush=True)
        (work / "runs.json").write_text(json.dumps(reports), "ascii")
    files = list((data / "exports").iterdir())
    assert len(files) == 20
    for path in files:
        dest = "SQL" if "-SQL-" in path.name else "Synapse"
        assert indexed(read_package(path)) == indexed(expected[dest, "R2"])
    launch(exe, p.name + " — Soma", temp)
    launch(exe, p.name + " — Soma", temp)
    print("EXE accepted", revision, digest)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
