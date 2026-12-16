"""Windows Qt. Only synthetic classes in a disposable project."""

import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.i18n import select_language
select_language("ru")

from src.adapters.projects import ProjectStore
from src.ui.appearance import configure_app
from src.ui.draft import Draft
from src.ui.workspace import Workspace


def run():
    app = QApplication([])
    configure_app(app)
    qa = Path(__file__).resolve().parents[2] / ".local/qa/11"
    qa.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=qa))
    print(out, flush=True)
    store = ProjectStore(out / "projects")
    window = Workspace(store)
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()

    def click(button):
        assert button.isEnabled() and button.isVisible()
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()

    window.name.setText("Условная насосная станция")
    assert not window.classes.isEnabled()
    click(window.commit)
    project = window.project
    assert window.grab().save(str(out / "project.png"))
    failures = []

    def exercise():
        ui = app.activeModalWidget()
        try:
            assert isinstance(ui, Draft)

            def create(role, code, name, parent=None):
                click(ui.new)
                ui.role.setCurrentIndex(ui.role.findData(role))
                ui.code.setText(code)
                ui.name.setText(name)
                if parent:
                    ui.parent_box.setCurrentIndex(ui.parent_box.findData(parent))
                click(ui.save)
                assert ui.key and ui.records[ui.key].name == name, ui.notice.text()
                return ui.key

            def select(key):
                for i in range(ui.listing.count()):
                    if ui.listing.item(i).data(Qt.UserRole) == key:
                        ui.listing.setCurrentRow(i)
                        return
                raise AssertionError(key)

            base = create("tag", "P", "Насос")
            tag = create("tag", "P-01", "Насос оборотной воды", base)
            create("document", "001", "Паспорт")
            unit = create("equipment", "E-01", "Насосный агрегат")
            select(base)
            ui.parent_box.setCurrentIndex(ui.parent_box.findData(tag))
            click(ui.save)
            assert "Цикл" in ui.notice.text(), ui.notice.text()
            assert ui.grab().save(str(out / "cycle.png"))
            select(tag)
            assert ui.target.currentData() == unit
            click(ui.connect_btn)
            assert len(store.read_classes(project.id).installations) == 1
            click(ui.unlink)
            assert not store.read_classes(project.id).installations
            click(ui.connect_btn)
            assert ui.grab().save(str(out / "pair.png"))

            def confirm():
                box = app.activeModalWidget()
                next(b for b in box.buttons() if box.buttonRole(b) == QMessageBox.DestructiveRole).click()

            QTimer.singleShot(0, confirm)
            click(ui.remove)
            assert "E-01" in ui.notice.text(), ui.notice.text()
            assert ui.grab().save(str(out / "used.png"))
        except BaseException as exc:
            failures.append(exc)
        finally:
            ui.accept()

    QTimer.singleShot(0, exercise)
    click(window.classes)
    if failures:
        raise failures[0]
    assert window.project.generation == 8
    window.close()
    store = ProjectStore(out / "projects")
    ui = Draft(store, store.open(project.id))
    ui.setAttribute(Qt.WA_DontShowOnScreen)
    ui.show()
    app.processEvents()
    assert len(ui.records) == 4 and len(ui.parents) == len(ui.pairs) == 1
    assert ui.records[ui.pairs[0].tag_id].code == "P-01"
    assert ui.records[ui.pairs[0].equipment_id].code == "E-01"
    ui.close()
    with closing(sqlite3.connect(store.path(project.id))) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (3,)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT code FROM class_record WHERE role='document'").fetchone() == ("001",)
    print("Classes, parent, cycle, link, cancel, retirement guard and reopen OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    run()
