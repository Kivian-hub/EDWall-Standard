"""Exercise the two Qt menu actions, including the actual non-native file dialog."""
from pathlib import Path
import tempfile

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QLineEdit

from src.i18n import select_language
select_language("ru")

from src.adapters.projects import ProjectStore
from src.ui.workspace import Workspace
from tests.fixtures.publication import station
from tests.unit.test_publication import publish


def run():
    app = QApplication([])
    root = Path(tempfile.mkdtemp(dir=Path(__file__).resolve().parents[2] / ".local/tmp"))

    def open_window(folder):
        window = Workspace(ProjectStore(folder))
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        app.processEvents()
        return window

    store = ProjectStore(root / "projects")
    project = publish(store, station(store))
    paths = []

    def answer():
        dialog = app.activeModalWidget()
        if isinstance(dialog, QFileDialog):
            dialog.findChild(QLineEdit, "fileNameEdit").setText(paths[0])
            dialog.accept()
        elif isinstance(dialog, QMessageBox):
            paths.append(dialog.text())
            dialog.accept()

    timer = QTimer()
    timer.timeout.connect(answer)
    timer.start(120)
    QTimer.singleShot(5000, lambda: app.activeModalWidget().reject() if app.activeModalWidget() else None)
    for i, folder in enumerate([store.folder, root / "Копия/projects", root / "Копия/projects"]):
        window = open_window(folder)
        menu = window.menuBar().actions()[0].menu()
        menu.actions()[min(1, i)].trigger()
        assert window.project == project
        assert Path(paths[i]).is_file(), paths
        window.close()
    timer.stop()
    assert len(set(paths)) == 3 and "restored" in paths[-1]
    assert ProjectStore(root / "Копия/projects").open(project.id) == project
    print("Qt backup, restore, collision", paths)


if __name__ == "__main__":
    run()
