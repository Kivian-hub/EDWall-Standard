"""Exercise both directions in separate Qt processes, with an isolated preference."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from src.i18n import preference, select_language


def exercise(home, expected):
    from PySide6.QtWidgets import QApplication, QMessageBox
    assert preference(home) == expected
    select_language(preference(home))
    from src.adapters.projects import ProjectStore
    from src.ui.appearance import configure_app
    from src.ui.workspace import Workspace
    app = QApplication([])
    configure_app(app, home)
    window = Workspace(ProjectStore(home / "projects"))
    from PySide6.QtCore import Qt
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    app.processEvents()
    menu = window.menuBar().actions()[1].menu()
    assert menu.title() == ("Settings" if expected == "en" else "Настройки")
    assert window.grab().save(str(home / (expected + ".png")))
    family = menu.actions()[1].menu().actions()
    theme = menu.actions()[2].menu().actions()
    assert [item.text() for item in family] == ["Atlas", "EIMS"]
    palettes = set()
    for index, name in enumerate(("atlas", "eims")):
        family[index].trigger()
        for choice, mode in enumerate(("light", "dark"), start=1):
            theme[choice].trigger()
            app.processEvents()
            current = app.atlas_theme
            assert (current.appearance, current.mode) == (name, mode)
            assert current.settings.value("appearance") == name
            assert current.settings.value("theme") == mode
            palettes.add(current.colors["paper"])
            assert window.grab().save(str(home / f"{expected}-{name}-{mode}.png"))
    assert len(palettes) == 4
    theme[0].trigger()
    assert app.atlas_theme.mode == "system"
    actions = menu.actions()[0].menu().actions()
    assert actions[expected == "ru"].isChecked()
    with patch.object(QMessageBox, "information"):
        actions[expected == "en"].trigger()
    assert preference(home) != expected
    window.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        exercise(Path(sys.argv[1]), sys.argv[2])
    else:
        root = Path(__file__).resolve().parents[2]
        folder = Path(tempfile.mkdtemp(dir=root / ".local/tmp", prefix="Qt-languages-"))
        print(folder, flush=True)
        env = dict(os.environ, QT_QPA_PLATFORM="windows")
        for code in ("en", "ru"):
            subprocess.run([sys.executable, "-B", "-m", "tests.integration.desktop_languages",
                            folder, code], check=True, env=env, timeout=30)
        assert preference(folder) == "en"
