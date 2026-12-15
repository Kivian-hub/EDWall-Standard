import sqlite3

from PySide6.QtWidgets import QFormLayout, QPlainTextEdit, QVBoxLayout, QWidget

from src.adapters.projects import ProjectError
from src.adapters.revisions import events_for
from src.exchange.package import package
from src.model.profiles import DESTINATIONS
from src.ui.draft import caption
from src.ui.standard import combo, fill


class Export(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        layout.addWidget(caption("Весь опубликованный стандарт · все классы и стадии"))
        form = QFormLayout()
        layout.addLayout(form)
        self.revision = combo({})
        self.dest = combo({k: k for k in DESTINATIONS})
        form.addRow("Редакция", self.revision)
        form.addRow("Назначение", self.dest)
        self.preview = QPlainTextEdit(readOnly=True)
        layout.addWidget(self.preview)
        self.revision.currentIndexChanged.connect(self.inspect)
        self.dest.currentIndexChanged.connect(self.inspect)

    def refresh(self):
        e = self.editor
        fill(self.revision, {ev.revision: ev.revision + " · " + ev.time
                             for ev in reversed(events_for(e.store, e.project)) if ev.state == "published"})
        self.inspect()

    def inspect(self):
        e = self.editor
        dest = self.dest.currentData()
        self.data = None
        try:
            if not self.revision.currentData():
                raise ValueError("Сначала опубликуйте редакцию стандарта.")
            self.data = package(e.store, e.project.id, self.revision.currentData(), dest)
            sources = [row["name"] + " · " + row["version"] for row in self.data["Sources"]]
            counts = [f"{k}    {len(v)}" for k, v in self.data.items()]
            self.preview.setPlainText("\n".join([DESTINATIONS[dest], *sources, "", *counts]))
        except (ProjectError, ValueError, sqlite3.Error, OSError) as exc:
            self.preview.setPlainText(str(exc))
