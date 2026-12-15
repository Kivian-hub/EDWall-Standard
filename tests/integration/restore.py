from tests.integration.exchange import ROOT, generate, Path, tempfile, ProjectStore, package, save, read_csv, read_xlsx, indexed
from src.adapters.backup import transfer, ExistingProject
from src.adapters.revisions import events_for


def run():
    root = Path(tempfile.mkdtemp(dir=ROOT / ".local/tmp", prefix="Копия-"))
    store, project, expected = generate(root)
    key = project.id
    backup = ProjectStore(root / "Архив")
    target = ProjectStore(root / "Восстановление")
    assert transfer(store.path(key), backup) == project
    assert transfer(backup.path(key), target) == project
    for _ in range(2):
        target = ProjectStore(target.folder)
        assert target.open(key) == project
        assert events_for(store, project) == events_for(target, project)
        assert store.read_standard(key) == target.read_standard(key)
        assert store.read_classes(key) == target.read_classes(key)
    for (dest, revision), data in expected.items():
        result = package(target, key, revision, dest)
        path = target.folder / (dest + revision)
        assert indexed(read_csv(save(result, path, "CSV"))) == indexed(data)
        assert indexed(read_xlsx(save(result, path.with_suffix(".xlsx"), "XLSX"))) == indexed(data)
    try:
        transfer(backup.path(key), target)
    except ExistingProject:
        assert target.open(key) == project
    else:
        raise AssertionError("replacement")
    old = store.create("Ранний формат")
    before = store.path(old.id).read_bytes()
    try:
        with store.edit_classes(old) as writer:
            writer.create("tag", "001", "Насос")
            raise InterruptedError()
    except InterruptedError:
        assert store.path(old.id).read_bytes() == before
    with store.edit_classes(store.open(old.id)) as writer:
        writer.create("tag", "001", "Насос")
    assert store.read_classes(old.id).classes[0].code == "001"
    print("Restore, 8 exports, migration rollback and retry OK", root)


if __name__ == "__main__":
    run()
