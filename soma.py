"""Windows Desktop entry point for the local development build."""
from src.i18n import tr
from src.version import VERSION

import os
import sys
from pathlib import Path


def data_root():
    if getattr(sys, "frozen", False):
        path = Path(sys.executable).resolve()
        return path.parent / ".local"
    return Path(__file__).resolve().parent / ".local"


def main():
    root = data_root()
    temp = root / "tmp"
    temp.mkdir(exist_ok=True, parents=True)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(temp)
    from src.i18n import preference, select_language
    select_language(preference(root))
    from PySide6.QtWidgets import QApplication, QMessageBox
    from src.adapters.projects import ProjectStore
    import sqlite3
    from src.ui.appearance import configure_app
    from src.ui.browser import Browser
    from src.ui.workspace import Workspace
    from src.adapters.library import LIBRARY

    app = QApplication(sys.argv)
    app.setApplicationVersion(VERSION)
    app.setApplicationName("EDWall-Standard")
    configure_app(app, root)
    try:
        if "--diagnostics" in sys.argv:
            from src.ui.diagnostics import measure
            import traceback
            try:
                measure(app, root)
                return 0
            except Exception:
                (root / "tmp/diagnostics-error.txt").write_text(traceback.format_exc(), "utf8")
                return 2
        if "--library" in sys.argv:
            from src.server.rdl import BUNDLED
            window = Browser(BUNDLED if BUNDLED.is_file() else root / "library" / LIBRARY.name)
        else:
            window = Workspace(ProjectStore(root / "projects"))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        QMessageBox.critical(None, "EDWall-Standard", tr('Cannot open local data for EDWall-Standard.\n{0}').format(exc))
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
