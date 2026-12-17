"""Native Windows Qt path, read-only real CFIHOS copy and synthetic decisions."""
import hashlib
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from src.i18n import select_language
select_language("ru")

from src.adapters.library import LIBRARY
from src.adapters.projects import ProjectStore
from src.ui.appearance import configure_app
from src.ui.workspace import Workspace
from tests.integration.exe_06 import ROOT, launch
from tests.integration.standard import choose, read


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(binary=None):
    app = QApplication([])
    configure_app(app)
    qa = ROOT / ".local/qa/18"
    qa.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=qa))
    directory = base / "Soma"
    if binary:
        shutil.copytree(binary, directory)
    out = directory / ".local"
    (out / "library").mkdir(parents=True)
    print(out, flush=True)
    original = digest(LIBRARY)
    copy = out / "library" / LIBRARY.name
    shutil.copyfile(LIBRARY, copy)
    store = ProjectStore(out / "projects")

    def workspace():
        window = Workspace(store)
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        app.processEvents()
        return window

    w = workspace()
    w.name.setText("Условный водозабор")
    w.commit.click()
    key = w.project.id
    w.browse.click()
    browser = w.browser
    choose(browser.role, "tag")
    browser.search.setText("centrifugal pump")
    browser.first_result()
    item = browser.current
    assert item.code == "CFIHOS-30000521" and item.role == "tag"
    assert browser.include.isVisible()
    browser.include.click()
    parent, = store.read_classes(key).classes
    assert parent.origin.record_id == item.uid and parent.origin.version == "2.0.0"
    saved = store.open(key)
    w.browse.click()
    warnings = []

    def dismiss():
        message = app.activeModalWidget()
        if isinstance(message, QMessageBox):
            warnings.append(message.text())
            message.accept()
    QTimer.singleShot(0, dismiss)
    browser.include.click()
    assert warnings and "Повтор" in warnings[0]
    assert store.open(key) == saved
    browser.close()
    ids = {}

    def exercise(button, scenario):
        errors = []

        def callback():
            dialog = app.activeModalWidget()
            try:
                scenario(dialog)
            except Exception as exc:
                errors.append(exc)
            finally:
                dialog.close()
        assert button.isEnabled()
        QTimer.singleShot(0, callback)
        button.click()
        if errors:
            raise errors[0]

    def classes(draft):
        for role, code, name in (("tag", "P-01", "Насос оборотной воды"),
                                 ("document", "PASS", "Паспорт")):
            draft.new.click()
            choose(draft.role, role)
            draft.code.setText(code)
            draft.name.setText(name)
            if role == "tag":
                choose(draft.parent_box, parent.id)
            draft.save.click()
            assert draft.key, draft.notice.text()
            ids[role] = draft.key
    exercise(w.classes, classes)

    def standard(ui):
        a = ui.attributes
        choose(a.kind, "decimal")
        for field, value in dict(code="FLOW", ru="Расход", definition="Проектная подача",
                                 low="0", high="200", example="120").items():
            a.fields[field].setText(value)
        a.save.click()
        assert a.key, ui.notice.text()
        ids["flow"] = a.key
        s = ui.schedule
        ui.tabs.setCurrentWidget(s)
        for group, name in (("disciplines", "Механика"), ("sources", "Расчёт"),
                            ("stages", "Поставка"), ("stages", "РД")):
            s.inputs[group].setText(name)
            s.add[group].click()
            ids[name] = s.options[group].currentData()
        s.save.click()
        mat = ui.matrix
        ui.tabs.setCurrentWidget(mat)
        choose(mat.stage, ids["РД"])
        mat.table.setCurrentCell(list(mat.rows).index(ids["tag"]), 0)
        choose(mat.state, "required")
        mat.reason.setText("Подбор насоса")
        mat.save.click()
        assert "Подбор насоса" in mat.info.text(), ui.notice.text()
        d = ui.documents
        ui.tabs.setCurrentWidget(d)
        choose(d.obj, ids["tag"])
        choose(d.doc, ids["document"])
        choose(d.stage, ids["Поставка"])
        d.reason.setText("Условие договора")
        d.save.click()
        assert d.rows.count() == 1, ui.notice.text()
    exercise(w.standard, standard)
    w.close()
    before = read(store, key)
    path = store.path(key)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("SELECT child,parent FROM class_parent").fetchall() == [(ids["tag"], parent.id)]
        assert db.execute("SELECT code,source,record_id FROM class_record WHERE id=?",
                          (parent.id,)).fetchone() == (item.code, "CFIHOS", item.uid)
    w = workspace()
    assert w.project.id == key

    def reopen(ui):
        m = ui.matrix
        ui.tabs.setCurrentWidget(m)
        choose(m.stage, ids["РД"])
        m.table.setCurrentCell(list(m.rows).index(ids["tag"]), 0)
        assert m.state.currentData() == "required" and m.reason.text() == "Подбор насоса"
        assert "Механика · Расчёт" in m.info.text()
        assert ui.grab().save(str(out / "matrix.png"))
        assert "Условие договора" in ui.documents.rows.item(0).text()
        assert ui.attributes.fields["example"].text() == "120"
        assert ui.attributes.unit.currentData() == "м³/ч"
    exercise(w.standard, reopen)
    w.close()
    assert before == read(store, key)
    if binary:
        (out / "tmp").mkdir()
        checksum = digest(path)
        for _ in range(2):
            launch(directory / "Soma.exe", "Условный водозабор — Soma", out / "tmp")
            assert digest(path) == checksum
    assert original == digest(copy) == digest(LIBRARY)
    print("18 OK", original)


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
