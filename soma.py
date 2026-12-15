"""Windows Desktop entry point for the local development build."""

import os
import sys
from pathlib import Path


def data_root():
    if getattr(sys, "frozen", False):
        path = Path(sys.executable).resolve()
        return next(p for p in path.parents if p.name == ".local")
    return Path(__file__).resolve().parent / ".local"


def main():
    root = data_root()
    temp = root / "tmp"
    temp.mkdir(exist_ok=True, parents=True)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(temp)
    from PySide6.QtWidgets import QApplication, QMessageBox
    from src.adapters.projects import ProjectStore
    from src.ui.workspace import Workspace

    app = QApplication(sys.argv)
    app.setApplicationName("Soma")
    app.setStyle("Fusion")
    try:
        window = Workspace(ProjectStore(root / "projects"))
    except OSError as exc:
        QMessageBox.critical(None, "Soma", f"Нет доступа к папке проектов.\n{exc}")
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
