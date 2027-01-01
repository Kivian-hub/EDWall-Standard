"""Desktop appearance and project navigation with a new, isolated Qt profile."""
from tempfile import TemporaryDirectory
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.adapters.projects import ProjectStore
from src.i18n import using_language
from src.ui.appearance import configure_app
from src.ui.workspace import Workspace
from src.ui.atlas import Theme, tokens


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
                app.processEvents()
                for family in ("atlas", "eims", "studio"):
                    window.configure_theme("appearance", family)
                    for mode in ("light", "dark"):
                        window.configure_theme("mode", mode)
                        assert app.atlas_theme.colors == tokens(mode, family)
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
                assert Theme(app, home).appearance == "studio"
                window.close()
        assert [tokens("light", f)["paper"] for f in ("atlas", "eims", "studio")] == [
            "#f8f7ef", "#edf2f8", "#f6f7f9"]
        assert tokens("dark", "studio")["paper"] == "#0d0e12"
    print("Standard Desktop · Qt palettes, compact navigation, keyboard, language and persistence OK")


if __name__ == "__main__":
    exercise()
