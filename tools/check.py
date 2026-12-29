"""Offline checks for the repository, examples and exchange contract."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from check_control import check_control

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args, data=None):
    return subprocess.run(
        ["git", *args], cwd=ROOT, input=data, capture_output=True, check=True
    ).stdout.decode("utf-8")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def check_files():
    tracked = set(git("ls-files", "-z").split("\0")) - {""}
    required = {
        "README.md", "CONTRIBUTING.md", "BUILD-FROM-SOURCE.md", "CHANGELOG.md", "docs/CONCEPT.md",
        "docs/TAGGING.md", "docs/EXPORT.md", "docs/STATUS.md", "docs/ROADMAP.md",
        "tests/fixtures/demo_package.py", "tests/integration/postgres_04.py",
        "tests/integration/synapse_05.py", "tests/integration/synapse_05.mjs", "docs/IMPORT-TRIAL.md",
        "tests/integration/cluster_04.py", "src/adapters/postgres.py",
        "tests/fixtures/control/project.json", "tests/fixtures/control/expected.json",
        "schemas/exchange/1.0.0/schema.json", "src/exchange/contract.py", "tests/unit/test_exchange.py",
        "schemas/exchange/1.1.0/schema.json", "schemas/units/1.0.0/schema.json",
        "src/exchange/edwall.py", "src/server/index.html", "src/portable/portable.js",
        "tools/check_browser_scripts.py",
        "docs/IMPORT-REQUIREMENTS.md", "docs/DESKTOP.md", "soma.py", "tools/build_desktop.py",
        "docs/LIBRARY.md", "schemas/cfihos/2.0.0/keys.json", "src/model/rdl.py",
        "src/adapters/library.py", "tools/import_cfihos.py", "tests/unit/test_library.py",
        "tests/integration/library_09.py",
        "src/adapters/catalog.py", "src/model/ru.py", "src/ui/browser.py",
        "tests/unit/test_catalog.py", "tests/integration/catalog_10.py",
        "tests/integration/desktop_10.py", "tests/integration/exe_10.py", "tests/integration/timing_10.py",
        "docs/CFIHOS.md", "schemas/cfihos/2.0.0/profile.json", "src/adapters/cfihos.py",
        "tests/unit/test_cfihos.py", "tests/integration/cfihos_08.py", "tools/check_cfihos.py",
        "docs/IDENTITY.md", "src/model/classes.py", "src/adapters/classes.py",
        "tests/unit/test_identity.py", "tests/integration/identity_07.py",
        "src/ui/draft.py", "tests/unit/test_draft.py", "tests/integration/desktop_11.py", "tests/integration/exe_11.py",
        "src/adapters/projects.py", "src/ui/workspace.py", "src/ui/appearance.py",
        "tests/unit/test_projects.py", "tests/integration/desktop_06.py", "tests/integration/exe_06.py",
        "src/model/impact.py", "tests/integration/tagging.py", "src/ui/tagging.py", "src/model/expressions.py", "src/model/tagging.py", "tests/unit/test_tagging.py",
        "src/model/standard.py", "src/ui/standard.py", "tests/unit/test_standard.py",
        "tests/integration/standard.py", "tests/integration/desktop_18.py",
        "tools/check_control.py", "docs/RELEASES.md", ".github/workflows/check.yml", "tools/check.py",
    }
    require(required <= tracked, f"Missing versioned paths: {required - tracked}")
    samples = {
        ".local/tmp/probe.txt", "data/site.db", "exports/manifest.csv",
        "artifacts/app.zip", "credentials.key", ".env", "site.xlsx",
        "standards/rdl.xlsx", "build/demo.exe", "test.sqlite-wal",
    }
    payload = ("\0".join(sorted(samples | tracked)) + "\0").encode("utf-8")
    ignored = set(git("check-ignore", "--no-index", "-z", "--stdin", data=payload).split("\0"))
    require(samples <= ignored, f"Unprotected paths: {samples - ignored}")
    require(not tracked & ignored, f"Unexpected tracked files: {tracked & ignored}")
    links = 0
    for path in sorted(tracked):
        if not path.endswith(".md"):
            continue
        body = read(path)
        for target in re.findall(r"\]\(([^)]+)\)", body):
            if target.startswith(("http://", "https://", "#")):
                continue
            dest = ((ROOT / path).parent / target.split("#")[0]).resolve()
            require(dest.is_relative_to(ROOT), f"External local link in {path}")
            require(dest.is_file() and dest.relative_to(ROOT).as_posix() in tracked,
                    f"{path} links to missing or untracked {target}")
            links += 1
        for table in re.findall(r"(?:^\|.*\|\n)+", body, re.M):
            widths = {line.count("|") for line in table.splitlines()}
            require(len(widths) == 1, f"Broken table in {path}")
    print(f"Git: {len(tracked)} files, {links} links, {len(samples)} ignored path probes")


def check_plan():
    stages = {}
    for line in read("docs/ROADMAP.md").splitlines():
        if not re.match(r"^\| \d\d \|", line):
            continue
        num, after, result, criteria = (x.strip() for x in line.strip("|").split("|"))
        require(num not in stages and result and criteria, f"Invalid stage {num}")
        deps = [] if after == "—" else after.split(", ")
        require(bool(deps) == (num != "00"), f"Check prerequisites for {num}")
        require(all(d in stages for d in deps), f"Invalid dependencies: {num} <- {deps}")
        stages[num] = deps
    require(list(stages) == [f"{n:02d}" for n in range(47)], "Unexpected stage order")
    pending, covered = ["46"], set()
    while pending:
        current = pending.pop()
        if current not in covered:
            covered.add(current)
            pending.extend(stages[current])
    require(covered == stages.keys(), f"Orphan stages: {stages.keys() - covered}")
    print(f"Roadmap: {len(stages)} stages including 00, all dependencies connected")


def check_examples():
    before, after = read("docs/TAGGING.md").split("## 3.", 1)
    examples = after.split("## 4.", 1)[0]
    patterns = {
        f"{rev} {name}": re.compile(pattern)
        for rev, name, pattern in re.findall(
            r"^\| (R[12]) \| (.*?) \| \x60([^\x60]+)\x60 \|", before, re.M
        )
    }
    rows = re.findall(r"^\| \x60([^\x60]+)\x60 \| (.*?) \|", examples, re.M)
    require(len(patterns) == 4 and len(rows) == 12, "Tagging fixture changed")
    for text, expected in rows:
        actual = [name for name, regex in patterns.items() if regex.fullmatch(text)]
        require(actual == ([] if expected == "—" else [expected]), f"Unexpected match: {text}")
    check_control(read, patterns, rows)
    export = read("docs/EXPORT.md")
    table = export.split("Передаваемые сведения")[1].split("Получатель читает")[0]
    names = re.findall(r"\x60([A-Za-z]+)\x60", table)
    require(len(names) == len(set(n.lower() for n in names)) == 22, "Export table list")
    for fmt in ("CSV", "XLSX"):
        for dest in ("SQL", "Basic format"):
            route = f"{fmt} → {dest}"
            for path in ("docs/EXPORT.md", "docs/STATUS.md", "docs/ROADMAP.md"):
                require(route in read(path), f"Missing {route} in {path}")
    print("Documentation examples only: 48 regex checks, 22 tables, 4 routes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-integration", action="store_true",
                        help="Require real local EDWall Contracts and Handover sources")
    args = parser.parse_args()
    env = dict(os.environ, STANDARD_TEST_RECEIVERS="1" if args.with_integration else "0")
    if args.with_integration:
        sources = []
        for product, package in (("Contracts", "edwall_contracts"), ("Handover", "handover")):
            path = Path(env.get(f"EDWALL_{product.upper()}_SRC", ROOT.parents[1] / product / "src")).resolve()
            if not (path / package).is_dir():
                parser.error(f"Missing integration source: {path / package}")
            sources.append(str(path))
        env["PYTHONPATH"] = os.pathsep.join(sources + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
        print("Wire tests: local Contracts and Handover", flush=True)
    else:
        print("Wire tests: independent training fixture checks only. Use --with-integration for receivers.", flush=True)
    try:
        check_files()
        check_plan()
        check_examples()
        subprocess.run([sys.executable, "-B", "-m", "tests.run_unit"], cwd=ROOT, env=env, check=True)
    except (ValueError, KeyError, TypeError, IndexError, OSError, subprocess.CalledProcessError, re.error) as error:
        sys.exit(f"Check failed: {error}")
