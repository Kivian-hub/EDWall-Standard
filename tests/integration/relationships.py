"""Source checks for Desktop and Server. Use a fresh output directory."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from src.adapters.projects import ProjectStore
from src.demo import station, publish
from src.exchange.package import package
from src.exchange.files import save
from src.server.launch import desktop_session, running


def probe(url, name, root):
    subprocess.run(["node", str(Path(__file__).with_suffix(".mjs")), str(root), name],
                   input=url, text=True, check=True)


def native(store, root):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from src.i18n import preference, using_language
    from src.ui.appearance import configure_app
    from PySide6.QtGui import QFontDatabase, QFontMetrics
    from PySide6.QtWidgets import QMessageBox
    from unittest.mock import patch
    import os
    from src.ui.workspace import Workspace

    app = QApplication.instance() or QApplication([])
    configure_app(app)
    if app.platformName() == "offscreen" and "WINDIR" in os.environ:
        for name in ("segoeui", "segoeuib", "seguisb"):
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / (name + ".ttf")))
    for index, lang in enumerate(("en", "ru", "en")):
        with using_language(preference(root)):
            assert preference(root) == lang
            window = Workspace(store)
            window.show()
            window.activateWindow()
            app.processEvents()
            assert QFontMetrics(window.heading.font()).inFontUcs4(ord("Я"))
            for width in (1280, 390):
                window.resize(width, 800)
                app.processEvents()
                assert window.open_editor.isVisible() and window.open_reader.isVisible()
                assert "R2" in window.subtitle.text()
                assert window.width() == width and window.card.isVisible()
                assert window.centralWidget().horizontalScrollBar().maximum() == 0
                assert window.grab().save(str(root / f"native-{lang}-{width}.png"))
                QTest.keyClick(window, Qt.Key_F, Qt.ControlModifier)
                app.processEvents()
                assert window.search.hasFocus() and window.rail.isVisible()
                QTest.keyClick(window.search, Qt.Key_Tab)
                assert not window.search.hasFocus()
                QTest.keyClick(window.focusWidget(), Qt.Key_Backtab, Qt.ShiftModifier)
                assert window.search.hasFocus()
                window.search.setText("001")
                QTest.keyClick(window.search, Qt.Key_Return)
                app.processEvents()
                assert window.card.isVisible()
                print("Qt", lang, window.size(), "Ctrl+F, Tab, Shift+Tab, Enter OK", flush=True)
            menu = window.menuBar().actions()[1].menu()
            assert menu.title() == {"en": "Settings", "ru": "Настройки"}[lang]
            if index < 2:
                with patch.object(QMessageBox, "information") as notice:
                    menu.actions()[0].menu().actions()[int(lang == "en")].trigger()
                    notice.assert_called_once()
            window.close()


def check(root):
    root.mkdir(parents=True)
    store = ProjectStore(root / "projects")
    first = publish(store, station(store))
    with store.edit_classes(first) as writer:
        writer.create("tag", "CHILD-A", "Similar code")
    second = publish(store, store.open(first.id))
    before = store.path(second.id).read_bytes()
    data = package(store, second.id, "R2", "Synapse")
    save(data, root / "standard.xlsx", "XLSX")
    (root / "invalid.xlsx").write_bytes(b"invalid")
    from openpyxl import Workbook
    for code, value in (("good", "001"), ("bad", "")):
        book = Workbook()
        sheet = book.active
        sheet.title = "ISM Attributes"
        sheet.append(["Id", "Name"])
        sheet.append([value, "Rate"])
        book.save(root / (code + ".xlsx"))
    native(store, root)
    for reader in (False, True):
        with desktop_session(store, lambda: "en", second.id, reader) as url:
            probe(url, "desktop-" + ("reader" if reader else "editor"), root)
    assert before == store.path(second.id).read_bytes()
    with running(root / "server", store.path(second.id)) as (_, link):
        path = root / "server/projects" / store.path(second.id).name
        server_before = path.read_bytes()
        for role in ("editor", "reader"):
            probe(link(role), "server-" + role, root)
        assert server_before == path.read_bytes()
        probe(json.dumps([link("editor"), link("reviewer")]), "publish", root)
        assert package(ProjectStore(path.parent), second.id, "R2", "Synapse") == data
        assert len(ProjectStore(path.parent).read_classes(second.id).installations) == 2
    assert data == package(store, second.id, "R2", "Synapse")
    print("Unchanged Desktop and Server projects", hashlib.sha256(before).hexdigest(),
          hashlib.sha256(server_before).hexdigest())


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
