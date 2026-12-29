"""Publish R1, edit a shared attribute, publish R2 and reproduce R1 from disk."""
from dataclasses import replace
from pathlib import Path
import re
import sys
import tempfile

from src.adapters.projects import ProjectStore
from src.exchange.contract import TABLES
from src.exchange.files import save
from src.exchange.package import package
from src.demo import station
from tests.integration.workbook import read_xlsx
from tests.unit.test_csv import read_csv
from src.demo import publish

ROOT = Path(__file__).resolve().parents[2]


def indexed(data):
    return {name: {tuple(r[k] for k in TABLES[name]["primary"]): r for r in rows}
            for name, rows in data.items()}


def generate(out, destinations=("SQL", "Synapse")):
    store = ProjectStore(out / "projects")
    # Keep the historical receiver fixture independent of the current demo labels.
    p = publish(store, station(store, flow_name="Synapse_flow", pump_name="Synapse-T-PUMP"))
    results = {}

    def export(rev, suffix=""):
        for dest in destinations:
            data = package(store, p.id, rev, dest)
            name = dest + "-" + rev + suffix
            csv = read_csv(save(data, out / name, "CSV"))
            xlsx = read_xlsx(save(data, out / (name + ".xlsx"), "XLSX"))
            assert indexed(csv) == indexed(xlsx) == indexed(data)
            assert [r["code"] for r in csv["ListValues"]] == ["001"]
            assert any(r["minimum"] == "0" for r in csv["Attributes"])
            assert any(r["state"] == "undetermined" and r["data_source"] is None
                       for r in xlsx["Requirements"])
            assert any(r["definition"] == "" for r in xlsx["Translations"])
            if suffix:
                assert results[dest, rev] == data
            results[dest, rev] = data
            print(name, len(data), sum(map(len, data.values())), "OK")

    export("R1")
    with store.edit_standard(p) as m:
        key = next(k for k, a in m.attributes.items() if a.code == "UNIT")
        m.save_attribute(replace(m.attributes[key], length="5", example="01140"), key)
    p = publish(store, store.open(p.id))
    export("R2")
    with store.edit_standard(p) as m:
        key = next(k for k, a in m.attributes.items() if a.code == "REF")
        m.save_attribute(replace(m.attributes[key], values={"002": "Новый код"}), key)
    export("R1", "-repeat")
    samples = (ROOT / "docs/TAGGING.md").read_text(encoding="utf-8").split("## 3.")[1].split("## 4.")[0]
    cases = re.findall(r"^\| `([^`]+)` \| (.*?) \|", samples, re.M)
    assert len(cases) == 12
    for dest in destinations:
        patterns = {}
        for rev in ("R1", "R2"):
            d = results[dest, rev]
            names = {r["id"]: r["name"] for r in d["Classes"]}
            for row in d["ClassRules"]:
                title = names[row["class_id"]]
                if title in ("Насос", "Двигатель"):
                    patterns[rev + " " + title.replace("Двигатель", "Электродвигатель")] = row["expression"]
        assert len(patterns) == 4
        for tag, expected in cases:
            actual = [name for name, pattern in patterns.items() if re.fullmatch(pattern, tag)]
            assert actual == ([] if expected == "—" else [expected]), (tag, actual, expected)
        print(dest, "48 regex checks OK")
    return store, store.open(p.id), results


if __name__ == "__main__":
    base = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Обмен-"))
    app = base / "Soma"
    if len(sys.argv) > 1:
        from shutil import copytree
        copytree(sys.argv[1], app)
    out = app / ".local"
    out.mkdir(parents=True, exist_ok=True)
    print(out)
    store, p, results = generate(out)
    if len(sys.argv) > 1:
        from tests.integration.exe_06 import launch
        temp = out / "tmp"
        temp.mkdir()
        assert (app / "_internal/schemas/exchange/1.0.0/schema.json").is_file()
        for _ in range(2):
            launch(app / "Soma.exe", p.name + " — Soma", temp)
            assert store.open(p.id) == p
            assert package(store, p.id, "R1", "SQL") == results["SQL", "R1"]
