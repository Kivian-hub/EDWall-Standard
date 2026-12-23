from src.i18n import tr, labels
import sqlite3
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from queue import SimpleQueue
from threading import Event

from PySide6.QtCore import Qt, QTimer, QEventLoop
from PySide6.QtWidgets import QProgressDialog
from src.exchange.files import save

from PySide6.QtWidgets import QFormLayout, QPlainTextEdit, QVBoxLayout, QWidget

from src.adapters.projects import ProjectError
from src.adapters.revisions import events_for
from src.exchange.contract import EDWALL, EDWALL_PROFILE
from src.exchange.package import Package
from src.model.profiles import DESTINATIONS
DESTINATIONS = labels(DESTINATIONS)
from src.ui.draft import action, caption
from src.ui.standard import combo, fill


class Export(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        layout.addWidget(caption(tr('Full published standard · all classes and stages')))
        form = QFormLayout()
        form.setVerticalSpacing(6)
        layout.addLayout(form)
        self.revision = combo({})
        self.dest = combo({"Synapse": "Synapse", EDWALL_PROFILE: EDWALL_PROFILE})
        form.addRow(tr('Revision'), self.revision)
        form.addRow(tr('Assignment'), self.dest)
        self.schema = combo({})
        form.addRow(tr("Exchange schema"), self.schema)
        self.format = combo({"CSV": tr('CSV · folder UTF-8'), "XLSX": tr('XLSX · workbook')})
        form.addRow(tr('Format'), self.format)
        self.preview = QPlainTextEdit(readOnly=True)
        self.preview.setMinimumHeight(120)
        layout.addWidget(self.preview, 1)
        self.save = action(tr('Export to local folder exports'), self.write, True)
        layout.addWidget(self.save)
        self.result = caption("")
        self.result.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        layout.addWidget(self.result)
        self.revision.currentIndexChanged.connect(self.inspect)
        self.dest.currentIndexChanged.connect(self.destination_changed)
        self.schema.currentIndexChanged.connect(self.inspect)
        self.destination_changed()

    def destination_changed(self):
        choices = ({EDWALL: tr("Complete model · 1.1.0")} if self.dest.currentData() == EDWALL_PROFILE else
                   {"1.0.0": tr("Installed · 1.0.0"), "2.0.0": tr("Isolated copy · 2.0.0")})
        fill(self.schema, choices)
        self.inspect()

    def refresh(self):
        e = self.editor
        fill(self.revision, {ev.revision: ev.revision + " · " + ev.time
                             for ev in reversed(events_for(e.store, e.project)) if ev.state == "published"})
        self.inspect()

    def inspect(self):
        e = self.editor
        dest = self.dest.currentData()
        self.data = None
        self.result.clear()
        self.save.setEnabled(False)
        try:
            if not self.revision.currentData():
                raise ValueError(tr('Publish a revision first.'))
            from src.adapters.revisions import publication
            from src.exchange.synapse import require_supported, limitations
            snapshot = publication(e.store, e.project.id, self.revision.currentData())
            version = self.schema.currentData()
            if version == "1.0.0":
                require_supported(snapshot.model, snapshot.catalog)
            self.data = Package(snapshot, dest, version).assemble()
            self.save.setEnabled(True)
            sources = [row["name"] + " · " + row["version"] for row in self.data["Sources"]]
            counts = [f"{k}    {len(v)}" for k, v in self.data.items()]
            issues = limitations(self.data, snapshot.catalog)
            if dest == EDWALL_PROFILE:
                from src.exchange.edwall import limitations as mask_limitations
                issues.extend(mask_limitations(self.data))
                description = tr('Complete publication snapshot included.')
            else:
                description = DESTINATIONS[dest]
            revision = self.revision.currentData()
            profile = self.data["Manifest"][0]["profile_version"]
            self.preview.setPlainText("\n".join([
                f"{revision} · {dest} · {version}", tr("Profile ") + profile,
                description, *issues, *sources, "", *counts,
            ]))
        except (ProjectError, ValueError, sqlite3.Error, OSError) as exc:
            self.preview.setPlainText(str(exc))

    def write(self):
        header = self.data["Manifest"][0]
        name = "-".join([header["project_id"][:8], header["revision"], header["profile"], header["schema_version"],
                         datetime.now().strftime("%Y%m%d-%H%M%S-%f")])
        fmt = self.format.currentData()
        folder = self.editor.store.folder
        root = folder.parent if folder.name == "projects" else folder
        path = root / "exports" / (name + (".xlsx" if fmt == "XLSX" else ""))
        bar = QProgressDialog(tr('Writing tables'), tr('Cancel'), 0, len(self.data), self)
        bar.setWindowModality(Qt.WindowModal)
        bar.setAutoReset(False)
        bar.setMinimumDuration(0)

        pending = SimpleQueue()
        cancelled = Event()
        bar.canceled.connect(cancelled.set)
        loop = QEventLoop()
        timer = QTimer()

        def progress(n, table):
            if cancelled.is_set():
                raise InterruptedError(tr('Export cancelled'))
            pending.put((n, table))

        def refresh():
            while not pending.empty():
                n, table = pending.get()
                bar.setLabelText(table)
                bar.setValue(n)
            if task.done():
                loop.quit()

        try:
            bar.show()
            with ThreadPoolExecutor(max_workers=1) as executor:
                task = executor.submit(copy_context().run, save, self.data, path, fmt, progress)
                timer.timeout.connect(refresh)
                timer.start(15)
                loop.exec()
                timer.stop()
                task.result()
            self.result.setText(str(path))
        except (OSError, ValueError) as exc:
            self.result.setText(str(exc))
        finally:
            bar.close()
            bar.deleteLater()
