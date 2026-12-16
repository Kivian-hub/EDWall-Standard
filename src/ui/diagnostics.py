"""Measure on a separate local diagnostic dataset only."""
from src.i18n import tr
from dataclasses import replace
import json
import sys
from time import perf_counter
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QProgressDialog

from src.adapters.backup import transfer
from src.adapters.library import LIBRARY
from src.adapters.projects import ProjectStore
from src.ui.browser import Browser
from src.ui.standard import Editor


def measure(app, root):
    def offline(event, args):
        if event.startswith("socket."):
            raise RuntimeError("Network access during diagnostics")

    sys.addaudithook(offline)
    data = root / "diagnostics"
    result = {}
    store = ProjectStore(data / "projects")
    (project,), errors = store.catalog()
    if errors:
        raise ValueError(errors)
    window = Browser(root / "library" / LIBRARY.name)
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    app.processEvents()
    assert window.current and not window.grab().isNull()
    (data / "ready").touch()
    app.sendEvent(window.search, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    assert window.current
    window.role.setCurrentIndex(window.role.findData("tag"))
    names = ("centrifugal pump", "electric motor", "pump", "heat exchanger", "compressor", "valve")
    classes = [window.index.find(name, "tag")[0] for name in names]
    for field in ("code", "name", "ru", "select"):
        window.search.clear()
        times = []
        for n in range(31):
            item = classes[n % len(classes)]
            if field == "select":
                start = perf_counter()
                window.tree.setCurrentItem(window.nodes[item.uid])
            else:
                query = getattr(item, field)
                window.search.setText(query[:-1])
                app.processEvents()
                start = perf_counter()
                window.search.insert(query[-1])
            app.processEvents()
            shot = window.grab()
            elapsed = 1000 * (perf_counter() - start)
            if shot.isNull() or window.current.uid != item.uid:
                raise RuntimeError(f"Unexpected result for {field}, {item.code}")
            if n:
                times.append(elapsed)

        result[field] = sorted(times)[28]
    window.close()
    times = []
    for i in range(31):
        with TemporaryDirectory(dir=data) as folder:
            scratch = ProjectStore(folder)
            transfer(store.path(project.id), scratch)
            editor = Editor(scratch, project)
            editor.setAttribute(Qt.WA_DontShowOnScreen)
            editor.show()
            app.processEvents()
            key = next(k for k, a in editor.model.attributes.items() if a.code == "UNIT")
            change = replace(editor.model.attributes[key], length="6", example="001140")
            starts = []

            def confirm():
                dialog = app.activeModalWidget()
                starts.append(perf_counter())
                dialog.confirm.click()

            QTimer.singleShot(0, confirm)
            editor.commit(lambda m: m.save_attribute(change, key))
            app.processEvents()
            assert not editor.grab().isNull()
            times.append(1000 * (perf_counter() - starts[0]))
            assert scratch.read_standard(project.id).attributes[key] == change
            editor.close()
    result["edit"] = sorted(times[1:])[28]
    editor = Editor(store, project)
    editor.setAttribute(Qt.WA_DontShowOnScreen)
    export = editor.export
    editor.tabs.setCurrentWidget(export)
    editor.show()
    app.processEvents()
    for dest in ("SQL", "Synapse"):
        export.dest.setCurrentIndex(export.dest.findData(dest))
        for fmt in ("CSV", "XLSX"):
            export.format.setCurrentIndex(export.format.findData(fmt))
            start = perf_counter()
            export.save.click()
            result[dest + fmt] = 1000 * (perf_counter() - start)
            assert export.data["Manifest"][0]["revision"] == "R2"
            assert str(data / "exports") in export.result.text(), export.result.text()

    # Exercise cancellation while the writer is still streaming a large table.
    from copy import deepcopy
    export.data = deepcopy(export.data)
    rows = export.data["Classes"]
    for i in range(10000):
        rows.append(dict(rows[0], id="extra" + str(i), code="TEST" + str(i)))
    next(r for r in export.data["Manifest"] if r["table_name"] == "Classes")["row_count"] = len(rows)
    starts = []
    before = set((data / "exports").iterdir())

    def cancel():
        bar = export.findChild(QProgressDialog)
        starts.append(perf_counter())
        app.sendEvent(bar, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))

    QTimer.singleShot(30, cancel)
    export.save.click()
    result["cancel"] = 1000 * (perf_counter() - starts[0])
    assert tr('cancelled') in export.result.text(), export.result.text()
    assert set((data / "exports").iterdir()) == before
    editor.close()
    (data / "metrics.json").write_text(json.dumps(result), "utf8")
