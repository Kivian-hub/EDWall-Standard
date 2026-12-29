"""Exercise published rules and loss reporting through the normal local export path."""
from dataclasses import replace
import json
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.adapters.revisions import publication
from src.demo import publish, sample_plant
from src.exchange.package import Package
from src.exchange.reader import read_package
from src.i18n import using_language
from src.model.tagging import Block
from src.server.access import exclusive
from src.server.download import download
from tests.unit.test_extended import plant


def prepare(store):
    project = sample_plant(store)
    classes = store.read_classes(project.id)
    pump = next(c.id for c in classes.classes if c.role == "tag" and c.code == "PUMP")
    with store.edit_standard(project) as model:
        stage = next(k for k, v in model.stages.items() if v == "FEED")
        flow = next(k for k, v in model.attributes.items() if v.code == "FLOW")
        key = "/".join((pump, flow, stage))
        model.decide(key, "required", "Supplier records", author="Engineer",
                     evidence="certificate", criticality="blocking")
    project = publish(store, store.open(project.id))
    with store.edit_standard(project) as model:
        # The local full publication keeps these alternatives even though the
        # ECMAScript profile is not configured for this edition.
        model.profiles.pop("Synapse")
        for name, expression in (("Pump alternative", "."), ("Pump series", "a|" * 1023 + "a")):
            block = model.save_block(Block(name, regex=expression))
            rule = model.save_rule(name, [block])
            model.attach_mask(classes, pump, rule, "Alternative vendor designations")
    return publish(store, store.open(project.id)).id


def dictionary_editions(office, key, root):
    """The same display labels and code describe different values in two lists."""
    store = office.store
    for rev in ("R5", "R6"):
        with store.edit_standard(store.open(key)) as model:
            fields = {}
            for uid, attr in list(model.attributes.items()):
                if attr.code not in ("MAT", "FLUID"):
                    continue
                fields[attr.code] = uid
                values = dict(attr.values)
                values["001"] = "Смесь" if attr.code == "FLUID" else "Сплав"
                if rev == "R6" and attr.code == "MAT":
                    del values["001"]
                    values["002"] = "Сплав с покрытием"
                model.save_attribute(replace(attr, ru="Категория", en="Category", values=values), uid)
        publish(store, store.open(key))
        emit(office, key, root, rev, "EDWall-3D", "1.1.0")
        rows = read_package(root / f"EDWall-3D-{rev}-1.1.0")
        actual = {r["id"]: r["name"] for r in rows["ListValues"]}
        assert actual[fields["FLUID"] + ":001"] == "Смесь"
        old = fields["MAT"] + ":001"
        if rev == "R5":
            assert actual[old] == "Сплав"
        else:
            assert old not in actual and actual[fields["MAT"] + ":002"] == "Сплав с покрытием"
        for uid in fields.values():
            assert {(r["language"], r["name"]) for r in rows["Translations"] if r["target_id"] == uid} == {
                ("ru", "Категория"), ("en", "Category")}
    frozen = Package(publication(store, key, "R5"), "EDWall-3D", "1.1.0").assemble()
    assert frozen == read_package(root / "EDWall-3D-R5-1.1.0.xlsx")


def emit(office, key, root, rev, target, version):
    request = dict(destination=target, revision=rev, schemaVersion=version)
    base = root / f"{target}-{rev}-{version}"
    result = {}
    for language in ("en", "ru"):
        with using_language(language):
            result[language] = download(office, key, dict(request, op="inventory"))
    (root / (base.name + ".json")).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    if result["en"].get("blocked"):
        assert result["ru"]["blocked"]
        for fmt in ("CSV", "XLSX"):
            try:
                download(office, key, dict(request, op="export", format=fmt))
            except ValueError:
                continue
            raise AssertionError("An incompatible export produced data")
        print(base.name, "blocked")
        return
    pub = publication(office.store, key, rev)
    data = Package(pub, target, version).assemble()
    inputs = {}
    for fmt, suffix in (("CSV", ".zip"), ("XLSX", ".xlsx")):
        raw = download(office, key, dict(request, op="export", format=fmt))
        path = base.parent / (base.name + suffix)
        path.write_bytes(raw)
        inputs[path.name] = sha256(raw).hexdigest()
        if fmt == "CSV":
            with ZipFile(path) as archive:
                assert sorted(archive.namelist()) == sorted(t + ".csv" for t in data)
                archive.extractall(base)
            restored = read_package(base)
        else:
            restored = read_package(path)
        assert restored == data
    (root / (base.name + ".rows.json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    print(base.name, len(data), sum(map(len, data.values())), inputs, flush=True)


def run(root):
    root.mkdir()
    with exclusive(root) as office:
        key = prepare(office.store)
        for rev in ("R2", "R3", "R4"):
            emit(office, key, root, rev, "EDWall-3D", "1.1.0")
            for version in ("1.0.0", "2.0.0"):
                emit(office, key, root, rev, "Synapse", version)
        dictionary_editions(office, key, root)
        extra = plant(office.store, limited=True)
        emit(office, extra.id, root, "R1", "Synapse", "2.0.0")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
