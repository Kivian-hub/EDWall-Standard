"""Native Qt controls, isolated synthetic project and direct SQLite reads."""
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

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


if __name__ == "__main__":
    run()
