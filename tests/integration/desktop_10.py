"""Native Qt checks against the local read-only CFIHOS release."""

import os
import sys
import tempfile
from pathlib import Path
from time import perf_counter

from src.i18n import select_language
select_language("ru")

from src.adapters.library import LIBRARY
from src.adapters.projects import ProjectStore

ROOT = Path(__file__).resolve().parents[2]


def run():
    os.environ["QT_QPA_PLATFORM"] = "windows"
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from src.ui.workspace import Workspace
    app = QApplication([])
    from src.ui.appearance import configure_app
    configure_app(app)
    qa = ROOT / ".local/qa/10"
    qa.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=qa))
    print(out, flush=True)
    window = Workspace(ProjectStore(out / "projects"))
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    window.name.setText("Условный черновик")
    window.library_path = LIBRARY
    t = perf_counter()
    QTest.mouseClick(window.browse, Qt.LeftButton)
    ui = window.browser
    assert ui.isVisible()
    app.processEvents()
    print("first card", round(perf_counter() - t, 3), flush=True)

    def shot(name):
        app.processEvents()
        assert ui.grab().save(str(out / (name + ".png")))

    def click(button):
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()

    window.grab().save(str(out / "projects.png"))
    shot("tree")
    assert "рабоч" in ui.translation.text().lower()
    assert "насос" in ui.definition.toPlainText().lower()
    assert "impellers" in ui.definition.toPlainText()
    assert "Центробежный насос" in ui.windowTitle()
    assert ui.current.role == "tag" and ui.current.code == "CFIHOS-30000521"
    tag = ui.current.uid
    click(ui.up)
    assert ui.current.name == "pump"
    click(ui.back)
    assert ui.current.uid == tag
    parent_node = ui.nodes[tag].parent()
    QTest.mouseClick(ui.tree.viewport(), Qt.LeftButton, pos=ui.tree.visualItemRect(parent_node).center())
    app.processEvents()
    assert ui.current.name == "pump"
    QTest.mouseClick(ui.tree.viewport(), Qt.LeftButton, pos=ui.tree.visualItemRect(ui.nodes[tag]).center())
    app.processEvents()
    assert ui.current.uid == tag
    ui.role.setCurrentIndex(ui.role.findData("tag"))
    for query in ("CFIHOS-30000521", "Центробежный насос", "centrifugal pump"):
        ui.search.setText(query)
        QTest.keyClick(ui.search, Qt.Key_Return)
        app.processEvents()
        assert ui.current.uid == tag
    assert ui.table.model().rowCount() == 260
    ui.filter.setText("rated volume flow rate")
    assert ui.table.model().rowCount() == 1
    shot("property")
    ui.tabs.setCurrentIndex(1)
    ui.filter.setText("оборудование")
    assert ui.table.model().rowCount() == 1
    click(ui.follow)
    assert ui.current.role == "equipment" and ui.current.uid != tag
    assert ui.table.model().rowCount() == 137
    click(ui.back)
    assert ui.current.uid == tag and ui.tabs.currentIndex() == 1
    assert ui.search.text() == "centrifugal pump" and ui.filter.text() == "оборудование"
    ui.tabs.setCurrentIndex(2)
    assert ui.table.model().rowCount() == 132
    ui.filter.setText("S-615:2023")
    assert ui.table.model().rowCount() == 68
    ui.table.selectRow(33)
    app.processEvents()
    scroll = ui.table.verticalScrollBar().value()
    shot("documents")
    click(ui.follow)
    assert ui.current.role == "document"
    shot("document_type")
    click(ui.back)
    assert ui.tabs.currentIndex() == 2 and ui.table.currentIndex().row() == 33
    assert ui.table.verticalScrollBar().value() == scroll
    assert ui.role.currentData() == "tag" and ui.filter.text() == "S-615:2023"
    ui.search.setText("beam clamp")
    assert "нет перевода" in ui.translation.text().lower()
    ui.resize(920, 610)
    shot("missing")
    assert "нет перевода" in ui.definition.toPlainText().lower()
    ui.search.setText("nonexistent-class-soma")
    assert ui.current is None and not ui.table.isVisible()
    ui.search.clear()
    ui.role.setCurrentIndex(0)
    click(ui.archive)
    assert len(ui.nodes) == 2360
    archived = next(i for i in ui.index.items.values() if i.archived)
    ui.role.setCurrentIndex(ui.role.findData(archived.role))
    ui.search.setText(archived.code)
    assert ui.current.uid == archived.uid and "Выведен" in ui.badge.text()
    click(ui.archive)
    assert ui.current is None
    ui.close()
    assert window.name.text() == "Условный черновик"
    window.name.clear()
    window.close()
    print("OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    run()
