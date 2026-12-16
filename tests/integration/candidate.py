"""Stage a private Desktop trial. The guest needs only Windows PowerShell and the kit."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from src.adapters.library import LIBRARY
from src.exchange.reader import read_package
from src.server.rdl import HASH
from tests.integration.exchange import ROOT, generate
from tests.integration.exe_06 import launch
from tests.integration.synapse_lab import generate as extended


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(archive):
    checksum = digest(archive)
    assert (archive.parent / "SHA256SUMS.txt").read_text().split() == [checksum, archive.name]
    with zipfile.ZipFile(archive) as book:
        names = book.namelist()
        assert len(names) == len({n.casefold() for n in names})
        for name in names:
            assert name.startswith("Soma/") and "\\" not in name and ":" not in name
            assert not {"..", ".local", ".git", "node_modules"}.intersection(name.lower().split("/"))
            assert not name.lower().endswith((".sqlite", ".soma", ".csv", ".xlsx", ".pfx", ".pem", ".env"))
        assert book.testzip() is None
        version, revision = book.read("Soma/VERSION.txt").decode().split()
        assert archive.name == f"Soma-{version}-win64.zip"
        assert revision[:10] == archive.parent.name
        assert subprocess.check_output(["git", "rev-parse", revision + "^{commit}"], cwd=ROOT).decode().strip() == revision
        for name, source in [("README.md", "docs/CANDIDATE.md"),
                             ("_internal/schemas/exchange/1.0.0/schema.json", "schemas/exchange/1.0.0/schema.json")]:
            assert book.read("Soma/" + name) == subprocess.check_output(["git", "show", revision + ":" + source], cwd=ROOT)
        from src.server.http import ASSETS
        for file, _ in ASSETS.values():
            assert book.read("Soma/_internal/src/server/" + file) == subprocess.check_output(
                ["git", "show", revision + ":src/server/" + file], cwd=ROOT)
        print(version, revision, len(names), checksum, flush=True)
    return revision


def prepare(archive, portable=False):
    revision = inspect(archive)
    assert digest(LIBRARY) == HASH
    parent = ROOT / (".local/qa/40" if portable else ".local/tmp")
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=parent, prefix="Кандидат-"))
    print(work, flush=True)
    files = []
    for label in ("classic", "extended"):
        target = work / label
        with zipfile.ZipFile(archive) as book:
            book.extractall(target)
        folder = target / "Soma"
        root = folder / ".local"
        data = root / "diagnostics"
        if label == "classic":
            generate(data, ("Synapse",))
        else:
            extended(data)
        shutil.copytree(data / "projects", root / "projects")
        (root / "library").mkdir()
        shutil.copy(LIBRARY, root / "library")
        (root / "tmp").mkdir()
        for file in folder.rglob("*"):
            if file.is_file() and (".local" not in file.relative_to(folder).parts or file.parent.name == "library"):
                files.append(dict(path=str(file.relative_to(work)), sha256=digest(file)))
        assert any(f["path"] == str((folder / "Soma.exe").relative_to(work)) for f in files)
    shutil.copyfile(ROOT / "tools/run_desktop_trial.ps1", work / "Trial.ps1")
    spec = dict(revision=revision, prepared=datetime.now(timezone.utc).isoformat(), files=files)
    (work / "kit.json").write_text(json.dumps(spec), "ascii")
    if portable:
        shutil.copyfile(ROOT / "tools/offline_desktop.cmd", work / "Offline.cmd")
    return work


def verify(work, receivers=False):
    from tests.integration.server import compare
    runs = json.loads((work / "runs.json").read_text("utf-8-sig"))
    machine = json.loads((work / "system.json").read_text("utf-8-sig"))
    assert machine["completed"] and len(runs) == 6
    assert machine["revision"] == json.loads((work / "kit.json").read_text())["revision"]
    for item in json.loads((work / "kit.json").read_text())["files"]:
        path = (work / item["path"]).resolve()
        assert path.is_relative_to(work) and digest(path) == item["sha256"]
    print("Boot, network and environment", machine, flush=True)
    for label, count in (("classic", 5), ("extended", 1)):
        folder = work / label / "Soma"
        root = folder / ".local"
        data = root / "diagnostics"
        records = [r for r in runs if r["schema"] == label]
        assert [r["run"] for r in records] == list(range(1, count + 1))
        rows = []
        expected = {}
        for rev in ("R1", "R2"):
            expected[rev] = read_package(data / ("Synapse-" + rev))
            assert expected[rev] == read_package(data / ("Synapse-" + rev + ".xlsx"))
        if receivers:
            from tools.synapse_lab import LAB
            delivered = Path(tempfile.mkdtemp(dir=LAB, prefix="desktop-" + label + "-"))
            print(delivered, flush=True)
        assert len(list((data / "exports").iterdir())) == count * 6
        seen = set()
        for run in records:
            row = run["data"]["metrics"]
            assert row["processes"] == 1 and run["samples"] and run["peakMiB"] > 0
            rows.append(dict(row, open=run["open"], peakMiB=run["peakMiB"]))
            for name, suffix in zip(run["data"]["exports"],
                                    ("R1", "R1.xlsx", "R2", "R2.xlsx", "R1-repeat", "R1-repeat.xlsx"), strict=True):
                assert Path(name).name == name and name not in seen
                seen.add(name)
                file = data / "exports" / name
                assert read_package(file) == expected[suffix[:2]]
                if receivers and run["run"] == count:
                    (shutil.copytree if file.is_dir() else shutil.copyfile)(file, delivered / ("Synapse-" + suffix))
        print(label, "maxima", {k: round(max(r[k] for r in rows), 2) for k in rows[0]}, flush=True)
        from src.adapters.projects import ProjectStore
        (project,), errors = ProjectStore(data / "projects").catalog()
        assert not errors
        for _ in range(2):
            launch(folder / "Soma.exe", project.name + " — Soma", root / "tmp")
        compare(ProjectStore(root / "projects").path(project.id), ProjectStore(data / "projects").path(project.id))
        if receivers:
            if label == "extended":
                from tests.integration.synapse_lab import receive
            else:
                from tests.integration.synapse import receive
                expected = {("Synapse", key): value for key, value in expected.items()}
            for fmt in ("csv", "xlsx"):
                receive(delivered, expected, fmt)
    print("36 Desktop exports matched R1, R2 and R1 replay", flush=True)


def run(archive, receivers=False):
    work = prepare(archive)
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(work / "Trial.ps1")],
                   cwd=work, check=True, timeout=1200)
    verify(work, receivers)


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    if "--prepare" in sys.argv:
        prepare(target, portable=True)
    elif "--verify" in sys.argv:
        verify(target, "--receivers" in sys.argv)
    else:
        run(target, "--receivers" in sys.argv)
