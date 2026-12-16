"""Open each synthetic project via the Qt Project menu and repeat in read-only mode."""
from unittest.mock import patch
from urllib.parse import urlsplit

from src.adapters.backup import transfer
from src.adapters.projects import ProjectStore
from src.i18n import select_language, save_language
from tests.integration.team import browser
from tests.unit.test_server import request


def exercise(home, source, script, base=None, options=None):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox
    from src.ui.workspace import Workspace
    from src.ui.appearance import configure_app
    app = QApplication([])
    configure_app(app)
    root = home / "Desktop"
    store = ProjectStore(root / "projects")
    if base:
        transfer(base, store)
    project = transfer(source, store)
    for role, locale in (("author","en"), ("reader","ru")):
        save_language(root, locale)
        select_language(locale)
        window = Workspace(store)
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        app.processEvents()
        window.display(store.open(project.id))
        assert window.project.id == project.id
        folder = home if script == 'ism' and role == 'author' else root / role
        folder.mkdir(exist_ok=True)
        assert window.grab().save(str(folder / "workspace.png"))
        launched = []

        def launch(url, profile):
            port = urlsplit(url).port
            assert profile == root / "standard-editor"
            browser(folder, port, dict(options or {}, entry=url, id=project.id, role=role), project.id, "R1", script)
            request(port, url.split("#open=")[1], "redeem", 403)
            launched.append(True)

        failures = []
        with patch("src.server.browser.launch_browser", launch), patch.object(QMessageBox,"exec",return_value=0), \
                patch.object(QMessageBox,"warning",side_effect=AssertionError), \
                patch("sys.excepthook", side_effect=lambda kind, error, trace: failures.append(error)):
            actions = window.menuBar().actions()[0].menu().actions()
            actions[-1 if role == "reader" else -2].trigger()
        if failures:
            raise failures[0]
        assert launched and window.project == store.open(project.id)
        window.close()
        print("Desktop", script, locale, role, "OK", flush=True)
