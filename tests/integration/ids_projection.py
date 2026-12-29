"""Compare one draft with the Standard preview on six synthetic IFC4 elements. No external IDS validation."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.adapters.revisions import publication
from src.exchange.files import save
from src.exchange.inspection import native_csv
from src.model.classes import ClassCatalog
from src.model.requirement_preview import preview
from tests.unit.test_ids import published


def run(out, model):
    out.mkdir()
    store, rows, choices = published(out / "project")
    mapping = out / "Mapping.json"
    mapping.write_text(json.dumps(choices, indent=2), encoding="utf-8")
    csv = save(rows, out / "Tables", "CSV")
    book = save(rows, out / "Codes.xlsx", "XLSX")
    zipped = out / "Codes.zip"
    zipped.write_bytes(native_csv(rows))
    snap = publication(store, rows["Manifest"][0]["project_id"], "R1")
    obj, field, stage = next(iter(choices["properties"])).split("/")
    # The control project also contains a position with this code. Use the explicitly mapped equipment.
    catalog = ClassCatalog(tuple(c for c in snap.catalog.classes if c.id == obj))
    sample = "\n".join(f"P-00{i}\tPUMP\t{value}" for i, value in enumerate(("001", "002", "", "003", "1"), 1))
    check = preview(snap.model, catalog, field, stage, sample)
    expected = {r["id"]: r["status"] for r in check["rows"]}
    assert expected == {"P-001": "checked", "P-002": "checked", "P-003": "missing",
                        "P-004": "invalid", "P-005": "invalid"}
    (out / "Standard.json").write_text(json.dumps(check, indent=2, ensure_ascii=False), encoding="utf-8")

    def execute(cmd, code=0, payload=None):
        print(subprocess.list2cmdline([str(x) for x in cmd]), flush=True)
        process = subprocess.run(cmd, input=payload, capture_output=True)
        print("exit", process.returncode, process.stdout.decode(), process.stderr.decode(), flush=True)
        assert process.returncode == code
        return process.stdout.decode().replace("\r\n", "\n")

    results = []
    for i, file in enumerate((csv, zipped, book)):
        for lang in ("en", "ru"):
            target = out / (file.name + "-" + lang)
            args = [sys.executable, "-B", ROOT / "tools/ids_export.py", file]
            opts = ["--language", lang, "--mapping", mapping]
            review = out / f"Review-{i}-{lang}"
            text = execute([*args, review, *opts])
            assert text == (review / "Review.txt").read_text(encoding="utf-8")
            assert not list(review.glob("*.ids"))
            plan = json.loads((review / "Inspection.json").read_bytes())
            assert not plan["fullCompliance"] and not plan["independentValidation"]
            assert plan["packageId"] == choices["packageId"]
            assert ("Независимая проверка" if lang == "ru" else "No independent validation") in text
            assert not any(token in text for token in ("ST-EW", "D:\\", "schemaVersion", "ruleId", "codex-"))
            execute([*args, target, *opts, "--reviewed", "expired"], 2)
            assert not target.exists()
            command = [*args, target, *opts, "--reviewed", plan["reviewSha256"]]
            execute(command)
            path = target / "Inspection-draft.ids"
            raw = path.read_bytes()
            execute(command, 2)
            assert raw == path.read_bytes()
            spec, = ET.fromstring(raw).findall("{*}specifications/{*}specification")
            assert spec.get("ifcVersion") == "IFC4"
            assert spec.get("identifier") == next(iter(choices["properties"]))
            prop, = spec.findall("{*}requirements/{*}property")
            assert prop.get("cardinality") == "required"
            query = dict(entity=spec.findtext("{*}applicability/{*}entity/{*}name/{*}simpleValue"),
                         property=prop.findtext("{*}baseName/{*}simpleValue"), datatype=prop.get("dataType"),
                         set=prop.findtext("{*}propertySet/{*}simpleValue"),
                         allowed=[r.get("value") for r in prop.findall("{*}value/{*}restriction/{*}enumeration")])
            assert query["allowed"] == ["001", "002"]
            found = json.loads(execute(["node", Path(__file__).with_name("ids_fixture.cjs"), model],
                                       payload=json.dumps(query).encode()))
            assert {r["tag"]: r["status"] for r in found} == {**expected, "P-006": "excluded"}
            assert len(found) == 6 and len(set(r["guid"] for r in found)) == 6
            results.append(dict(file=str(path.relative_to(out)), sha256=sha256(raw).hexdigest(),
                                modelSha256=sha256(model.read_bytes()).hexdigest(), results=found))
    assert len({r["sha256"] for r in results}) == 1
    (out / "Comparison.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
