"""Desktop appearance and project navigation with a new, isolated Qt profile."""
from tempfile import TemporaryDirectory
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.adapters.projects import ProjectStore
from src.i18n import using_language, tr
from src.ui.appearance import configure_app
from src.ui.workspace import Workspace
from src.ui.atlas import Theme, tokens


def choose_spacing(window, label):
    bar = window.menuBar()
    settings = next(a for a in bar.actions() if a.text() == tr("Settings"))
    QTest.mouseClick(bar, Qt.LeftButton, pos=bar.actionGeometry(settings).center())
    menu = settings.menu()
    select = next(a for a in menu.actions() if a.text() == tr("Density"))
    assert menu.isVisible()
    for _ in menu.actions():
        if menu.activeAction() == select:
            break
        QTest.keyClick(menu, Qt.Key_Down)
    assert menu.activeAction() == select
    QTest.keyClick(menu, Qt.Key_Right)
    QApplication.processEvents()
    submenu = select.menu()
    assert submenu.isVisible()
    target = next(a for a in submenu.actions() if a.text() == tr(label))
    for _ in submenu.actions():
        if submenu.activeAction() == target:
            break
        QTest.keyClick(submenu, Qt.Key_Down)
    assert submenu.activeAction() == target
    QTest.keyClick(submenu, Qt.Key_Return)
    QApplication.processEvents()
    if submenu.isVisible():
        QTest.keyClick(submenu, Qt.Key_Escape)
    if menu.isVisible():
        QTest.keyClick(menu, Qt.Key_Escape)
    QApplication.processEvents()
    assert target.isChecked()
    assert not menu.isVisible() and not submenu.isVisible()
    QTest.mouseClick(window.card, Qt.LeftButton)


def exercise():
    app = QApplication([])
    with TemporaryDirectory() as name:
        home = Path(name)
        store = ProjectStore(home / "projects")
        configure_app(app, home)
        for lang in ("en", "ru"):
            with using_language(lang):
                window = Workspace(store)
                window.show()
                assert QTest.qWaitForWindowExposed(window)
                app.processEvents()
                for family in ("atlas", "eims", "studio"):
                    window.configure_theme("appearance", family)
                    for mode in ("light", "dark"):
                        window.configure_theme("mode", mode)
                        assert app.atlas_theme.colors == tokens(mode, family)
                        choose_spacing(window, "Regular spacing")
                        height = window.search.sizeHint().height()
                        choose_spacing(window, "Compact layout")
                        assert window.search.sizeHint().height() < height
                        assert app.atlas_theme.density == "compact"
                        assert app.atlas_theme.settings.value("density") == "compact"
                        assert app.atlas_theme.mode == mode
                        for width in (1440, 1366, 1024, 760):
                            window.resize(width, 768)
                            app.processEvents()
                            assert window.compact == (family == "studio" or width < 800)
                            assert window.card.isVisible()
                        if family == "studio":
                            QTest.keyClick(window, Qt.Key_K, Qt.ControlModifier)
                            app.processEvents()
                            assert window.search.hasFocus()
                            window.show_panel(False)
                restored = Theme(app, home)
                assert restored.appearance == "studio" and restored.density == "compact"
                window.close()
        assert [tokens("light", f)["paper"] for f in ("atlas", "eims", "studio")] == [
            "#f8f7ef", "#edf2f8", "#f6f7f9"]
        assert tokens("dark", "studio")["paper"] == "#0d0e12"
    print("Standard Desktop · Qt palettes, compact navigation, keyboard, language and persistence OK")


if __name__ == "__main__":
    exercise()
