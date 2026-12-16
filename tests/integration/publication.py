"""Native Qt controls, isolated synthetic project and direct SQLite reads."""
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.i18n import select_language
select_language("ru")

from src.adapters.projects import ProjectStore
from src.ui.standard import Editor
from tests.fixtures.publication import station
from tests.integration.standard import read


def run():
    app = QApplication([])
    root = Path(__file__).resolve().parents[2] / ".local/tmp"
    store = ProjectStore(tempfile.mkdtemp(dir=root))
    p = station(store, profiles=False)

    def reopen(tab):
        editor = Editor(store, store.open(p.id))
        editor.setAttribute(Qt.WA_DontShowOnScreen)
        editor.tabs.setCurrentWidget(getattr(editor, tab))
        editor.show()
        app.processEvents()
        return editor

    old = read(store, p.id)
    ui = reopen("profiles")
    t = ui.profiles
    for dest in ("SQL", "Synapse"):
        t.destination.setCurrentText(dest)
        for i in range(t.table.rowCount()):
            assert not t.table.item(i, 1).text()
            t.table.item(i, 1).setText(dest + str(i))
        t.limit.setValue(11)
        t.save.click()
        assert dest in t.warning.text() and "блок 3" in t.warning.text(), t.warning.text()
        t.limit.setValue(200)
        t.dialect.setCurrentIndex(int(dest == "Synapse"))
        t.save.click()
        assert "— 3" in t.warning.text()
    ui.close()
    new = read(store, p.id)
    configs = new.pop("profiles")
    assert new == old
    ui = reopen("profiles")
    for dest in ("SQL", "Synapse"):
        ui.profiles.destination.setCurrentText(dest)
        cfg = configs[dest]
        assert {k.split("/")[0] for k in cfg["mappings"]} == {
            "Classes", "Attributes", "Lists", "ListValues", "Units"}
        assert ui.profiles.table.item(0, 1).text() == dest + "0"
        assert ui.profiles.dialect.currentIndex() == int(dest == "Synapse")
    ui.close()
    print("26 OK")
    from src.adapters.revisions import publication
    ui = reopen("revisions")
    r = ui.revisions

    def enter(key):
        r.author.setText("Автор" if key == "review" else "Эксперт")
        r.reason.setText("Условное решение " + key)
        assert r.buttons[key].isEnabled(), r.state.text()
        r.buttons[key].click()

    enter("review")
    ui.profiles.save.click()
    assert "верните" in ui.notice.text()
    enter("returned")
    ui.profiles.limit.setValue(300)
    ui.profiles.save.click()
    enter("review")
    enter("approved")
    enter("published")
    ui.close()
    ui = reopen("revisions")
    assert "R1 · Опубликовано" in ui.revisions.state.text()
    from tests.integration.standard import choose
    pump = next(c.id for c in ui.catalog.classes if c.code == "PUMP" and c.role == "tag")
    choose(ui.tags.obj, pump)
    ui.tabs.setCurrentWidget(ui.export)
    ui.export.inspect()
    assert len(ui.export.data["Classes"]) == 5 and ui.tags.obj.currentData() == pump
    print("29 OK")
    ui.export.save.click()
    from tests.unit.test_csv import read_csv
    assert read_csv(Path(ui.export.result.text())) == ui.export.data
    print("30 OK")
    from tests.integration.workbook import verify
    verify(ui)
    print("31 OK")
    frozen = publication(store, p.id, "R1")
    assert frozen.model.profiles["SQL"]["limit"] == 300
    assert frozen.model.basis["version"] == 1 and len(frozen.catalog.classes) == 5
    ui.profiles.limit.setValue(400)
    ui.profiles.save.click()
    assert "R2 · Черновик" in ui.revisions.state.text()
    assert publication(store, p.id, "R1") == frozen and read(store, p.id)["profiles"]["SQL"]["limit"] == 400
    ui.close()
    print("27 OK")
    from src.model.standard import Attribute
    from src.model.upgrade import retire
    from dataclasses import replace
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPlainTextEdit
    lib = store.create("Учебная библиотека")
    with store.edit_standard(lib) as m:
        a, b, c = [m.save_attribute(Attribute(code, code, "Учебный")) for code in "ABC"]
    lib = store.open(lib.id)
    base = store.read_standard(lib.id)
    p, second = store.create("Учебный 1"), store.create("Учебный 2")
    for project in (p, second):
        with store.edit_standard(project) as m:
            m.inherit(lib, base)
            m.override(a, "project", replace(m.attributes[a], ru="Своя запись"), "Проект")
    with store.edit_standard(lib) as m:
        m.save_attribute(replace(m.attributes[a], ru="Новая запись"), a)
        d = m.save_attribute(Attribute("D", "Замена", "Учебный"))
        retire(m, b, d)
        retire(m, c)
    ui = reopen("inheritance")
    reports = []

    def decide(accept):
        dialog = app.activeModalWidget()
        reports.append(dialog.findChild(QPlainTextEdit).toPlainText())
        dialog.done(int(accept))

    for accept in (False, True):
        QTimer.singleShot(0, lambda: decide(accept))
        ui.inheritance.update_base.click()
        assert (b not in read(store, p.id)["attributes"]) == accept, ui.notice.text()
    assert all(s in reports[0] for s in ("Изменение A", "конфликт", "Добавление D", "Замена B", "Отмена C"))
    ui.close()
    ui = reopen("inheritance")
    assert set(ui.model.attributes) == {a, d} and ui.model.attributes[a].ru == "Своя запись"
    assert ui.model.layers[a]["base"]["value"]["ru"] == "Новая запись"
    assert set(store.read_standard(second.id).attributes) == {a, b, c}
    ui.close()
    print("28 OK")


if __name__ == "__main__":
    run()
