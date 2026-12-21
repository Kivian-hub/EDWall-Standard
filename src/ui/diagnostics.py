"""Measure on a separate local diagnostic dataset only."""
from src.i18n import tr
from dataclasses import replace
from pathlib import Path
import json
import sys
from time import perf_counter
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QProgressDialog

from src.adapters.backup import transfer
from src.adapters.projects import ProjectStore
from src.ui.browser import Browser
from src.ui.standard import Editor


class ProcessGroup:
    """Supplement the 100 ms samples with the Windows x64 job commit peak."""

    def __init__(self):
        import ctypes as c
        self.api = c.WinDLL("kernel32", use_last_error=True)
        self.api.CreateJobObjectW.restype = c.c_void_p
        self.api.GetCurrentProcess.restype = c.c_void_p
        self.job = c.c_void_p(self.api.CreateJobObjectW(None, None))
        current = c.c_void_p(self.api.GetCurrentProcess())
        if not self.job or not self.api.AssignProcessToJobObject(self.job, current):
            raise c.WinError(c.get_last_error())

    def finish(self):
        import ctypes as c
        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION and JOBOBJECT_EXTENDED_LIMIT_INFORMATION.
        assert c.sizeof(c.c_void_p) == 8
        accounting = (c.c_uint32 * 12)()
        limits = (c.c_uint64 * 18)()
        try:
            for kind, record in ((1, accounting), (9, limits)):
                if not self.api.QueryInformationJobObject(self.job, kind, c.byref(record), c.sizeof(record), None):
                    raise c.WinError(c.get_last_error())
            assert accounting[9] >= 1 and limits[17] > 0
            return dict(processes=accounting[9], jobMiB=limits[17] / 1048576)
        finally:
            self.api.CloseHandle(self.job)


def measure_library(app, path):
    result = {}
    window = Browser(path)
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    app.processEvents()
    assert window.current and not window.grab().isNull()
    app.sendEvent(window.search, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    assert window.current
    window.role.setCurrentIndex(window.role.findData("tag"))
    names = ("centrifugal pump", "electric motor", "pump", "heat exchanger", "compressor", "valve")
    classes = [window.index.find(name, "tag")[0] for name in names]
    for field in ("code", "name", "ru", "select"):
        if field == "ru" and not all(item.ru for item in classes):
            continue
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
    return result


def measure(app, root):
    def offline(event, args):
        if event.startswith("socket."):
            raise RuntimeError("Network access during diagnostics")

    sys.addaudithook(offline)
    data = root / "diagnostics"
    result = {}
    group = ProcessGroup()
    store = ProjectStore(data / "projects")
    (project,), errors = store.catalog()
    if errors:
        raise ValueError(errors)
    from src.server.rdl import LIBRARY
    from src.ui.workspace import Workspace
    project_window = Workspace(store)
    project_window.setAttribute(Qt.WA_DontShowOnScreen)
    project_window.show()
    app.processEvents()
    assert project_window.project.id == project.id and not project_window.grab().isNull()
    (data / "ready").touch()
    library = project_window.library_path
    if not library.is_file():
        library = LIBRARY
    if library.is_file():
        result.update(measure_library(app, library))
    project_window.close()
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
    schema = "2.0.0" if editor.model.definitions else "1.0.0"
    export.schema.setCurrentIndex(export.schema.findData(schema))
    exports = []
    for revision in ("R1", "R2", "R1"):
        export.revision.setCurrentIndex(export.revision.findData(revision))
        assert export.data, export.preview.toPlainText()
        head = export.data["Manifest"][0]
        assert (head["profile"], head["revision"], head["schema_version"]) == ("Synapse", revision, schema)
        for fmt in ("CSV", "XLSX"):
            export.format.setCurrentIndex(export.format.findData(fmt))
            start = perf_counter()
            export.save.click()
            key = "Synapse" + fmt
            result[key] = max(result.get(key, 0), 1000 * (perf_counter() - start))
            path = Path(export.result.text())
            assert path.parent == data / "exports" and path.exists(), export.result.text()
            exports.append(path.name)
    assert len(set(exports)) == 6

    # Exercise cancellation while the writer is still streaming a large table.
    from copy import deepcopy
    export.data = deepcopy(export.data)
    rows = export.data["Classes"]
    for i in range(10000):
        rows.append(dict(rows[0], id="extra" + str(i), code="TEST" + str(i)))
    next(r for r in export.data["Manifest"] if r["table_name"] == "Classes")["row_count"] = len(rows)
    if schema == "2.0.0":
        from src.exchange.extended import fingerprint
        checksum = fingerprint(export.data)
        for records in export.data.values():
            for record in records:
                record["package_id"] = checksum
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
    result.update(group.finish())
    (data / "metrics.json").write_text(json.dumps(dict(metrics=result, exports=exports)), "utf8")
