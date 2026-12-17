"""Exercise native Qt controls across process restarts, with Python networking denied."""

import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIRST = ("Насосная станция", "001", "Подача оборотной воды\nПлощадка А")
SECOND = ("Водоподготовка", "002", "Площадка Б")
UPDATED = (*FIRST[:2], "Подача оборотной воды\nСохранённый вариант")


def exercise(phase, directory):
    attempts = []

    def deny_network(event, args):
        if event.startswith("socket."):
            attempts.append(event)
            raise PermissionError(event)
    sys.addaudithook(deny_network)

    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox
    from src.adapters.projects import ProjectStore
    from src.i18n import select_language
    from src.ui.workspace import Workspace

    select_language("ru")

    app = QApplication([])
    app.setStyle("Fusion")
    window = Workspace(ProjectStore(directory))
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    app.processEvents()

    def select(row):
        area = window.listing.visualItemRect(window.listing.item(row))
        QTest.mouseClick(window.listing.viewport(), Qt.LeftButton, pos=area.center())
        app.processEvents()

    def click(control):
        QTest.mouseClick(control, Qt.LeftButton)
        app.processEvents()

    def fill(values):
        window.name.setText(values[0])
        window.code.setText(values[1])
        window.notes.setPlainText(values[2])

    def answer(text):
        def respond():
            dialog = app.activeModalWidget()
            assert isinstance(dialog, QMessageBox)
            next(b for b in dialog.buttons() if b.text() == text).click()
        QTimer.singleShot(0, respond)

    def shot(name):
        app.processEvents()
        assert window.grab().save(str(directory.parent / (name + ".png")))

    if phase == "create":
        assert window.listing.count() == 0
        shot("empty")
        click(window.commit)
        assert window.error.isVisible() and window.listing.count() == 0
        fill(FIRST)
        click(window.commit)
        assert window.values() == FIRST and window.project.generation == 1
        click(window.create)
        fill(SECOND)
        click(window.commit)
        assert window.listing.count() == 2
        select(1)
        assert window.values() == FIRST
        fill(UPDATED)
        answer("Сохранить")
        select(0)
        assert window.values() == SECOND
        select(0)
        assert window.values() == UPDATED and window.project.generation == 2
        shot("saved")
    else:
        assert window.listing.count() == 2
        assert window.values() == UPDATED
        select(1)
        assert window.values() == SECOND
        window.notes.setPlainText("Черновик")
        answer("Отмена")
        select(0)
        assert window.values() == (*SECOND[:2], "Черновик")
        answer("Не сохранять")
        select(0)
        assert window.values() == UPDATED
        window.search.setText("водопод")
        QTest.keyClick(window.search, Qt.Key_Return)
        assert window.values() == SECOND
        window.search.clear()
        window.resize(800, 535)
        window.notes.setPlainText("Другое описание")
        shot("dirty")
        answer("Отмена")
        assert not window.close()
        answer("Сбросить")
        click(window.revert)
        assert window.values() == SECOND
        select(0)
        assert window.values() == UPDATED
        shot("reopened")
    assert window.close()
    assert not attempts, attempts
    print(phase, app.platformName(), "OK, Python network attempts:", len(attempts))


def run():
    qa = ROOT / ".local" / "qa" / "06"
    qa.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=qa, prefix="desktop-")) / "Условные проекты"
    print("QA folder:", folder.parent, flush=True)
    env = {**os.environ, "QT_QPA_PLATFORM": "windows", "QT_QPA_PLATFORMTHEME": ""}
    for phase in ("create", "reopen", "recover"):
        if phase == "recover":
            from src.adapters.projects import ProjectStore
            current = ProjectStore(folder).catalog()[0][0]
            crash = subprocess.run([sys.executable, "-B", "-m", "tests.unit.test_projects",
                                    str(folder), current.id], cwd=ROOT, env=env, timeout=20)
            assert crash.returncode == 91
        subprocess.run([sys.executable, "-B", "-m", "tests.integration.desktop_06",
                        phase, str(folder)], env=env, cwd=ROOT, check=True, timeout=25)
        result = []
        for path in folder.glob("*.soma.sqlite"):
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
                result.extend(db.execute("SELECT name,code,description,generation FROM project"))
            finally:
                db.close()
        assert sorted(result) == sorted([(*UPDATED, 2), (*SECOND, 1)]), result
    print("Two independent files, clean SQLite checks after all three launches")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    if len(sys.argv) > 1:
        exercise(sys.argv[1], Path(sys.argv[2]))
    else:
        run()
