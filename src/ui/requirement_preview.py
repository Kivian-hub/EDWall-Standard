"""Temporary, read-only sample comparison for the native requirements matrix."""
import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QPlainTextEdit, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from src.adapters.projects import ProjectError
from src.i18n import tr
from src.model.requirement_preview import preview
from src.model.evidence import EVIDENCE
from src.model.standard import KINDS
from src.ui.draft import action, caption


def outcome(row):
    return tr({
        "checked": "Value checked", "missing": "Missing value", "optionalEmpty": "Optional value absent",
        "excluded": "Excluded", "unknown": "Applicability unknown", "invalid": "Invalid sample value",
        "error": "Evaluation error",
    }[row["status"]])


class Applicability(QDialog):
    def __init__(self, matrix, obj, attr, stage):
        super().__init__(matrix)
        self.editor = matrix.editor
        self.attr, self.stage = attr, stage
        self.classes = {c.id: c.code for c in self.editor.catalog.classes}
        self.baseline = None
        self.setWindowTitle(tr("Preview applicability"))
        self.resize(min(1020, max(720, self.editor.width())), min(650, max(500, self.editor.height())))
        layout = QVBoxLayout(self)
        layout.addWidget(caption(matrix.columns[attr] + " · " + self.editor.model.stages[stage], "brand"))
        layout.addWidget(caption(tr("Paste up to 200 tab-separated rows from a spreadsheet. Repeat an object for each occurrence.")))
        columns = " · ".join(map(tr, ("Object", "Class code", "Value", "Unit")))
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("P-001\t" + self.classes[obj])
        self.input.setAccessibleName(columns)
        self.input.setTabChangesFocus(True)
        self.input.setMaximumHeight(105)
        label = caption(columns, "muted")
        label.setBuddy(self.input)
        layout.addWidget(label)
        layout.addWidget(self.input)
        self.check = action(tr("Preview"), self.evaluate, True)
        self.keep = action(tr("Keep for comparison"), self.remember)
        self.clear = action(tr("Clear comparison"), self.forget)
        self.clear.hide()
        controls = QHBoxLayout()
        for button in (self.check, self.keep, self.clear):
            controls.addWidget(button)
        controls.addStretch()
        layout.addLayout(controls)
        self.status = caption("")
        self.description = caption("", "muted")
        layout.addWidget(self.status)
        layout.addWidget(self.description)
        self.results = QTableWidget()
        self.results.setAccessibleName(tr("Preview applicability"))
        self.results.setEditTriggers(QTableWidget.NoEditTriggers)
        self.results.setAlternatingRowColors(True)
        self.results.setSelectionBehavior(QTableWidget.SelectRows)
        self.results.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        self.results.horizontalHeader().setMaximumSectionSize(380)
        layout.addWidget(self.results, 1)
        layout.addWidget(caption(tr("This preview checks values only. Review the supporting records separately."), "muted"))
        layout.addWidget(action(tr("Close"), self.reject), alignment=Qt.AlignRight)
        self.input.textChanged.connect(self.reset)
        self.reset()

    def reset(self):
        self.latest = []
        self.keep.setEnabled(False)
        self.results.setRowCount(0)
        self.results.setColumnCount(0)
        self.description.clear()
        self.status.setText(tr("Ready to compare. Edit the sample and preview again.") if self.baseline else "")

    def remember(self):
        self.baseline = {(row["id"], row["code"]): outcome(row) for row in self.latest}
        self.clear.show()
        self.reset()
        self.input.setFocus()

    def forget(self):
        self.baseline = None
        self.clear.hide()
        self.reset()
        self.input.setFocus()

    def evaluate(self):
        self.reset()
        try:
            if self.editor.store.open(self.editor.project.id).generation != self.editor.project.generation:
                self.forget()
                self.status.setText(tr("Project changed. Refresh before comparing."))
                return
            report = preview(self.editor.model, self.editor.catalog, self.attr, self.stage, self.input.toPlainText())
        except (OSError, ProjectError, sqlite3.Error):
            self.forget()
            self.status.setText(tr("Storage error."))
            return
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.latest = report["rows"]
        self.keep.setEnabled(bool(self.latest))
        total = f"{len(report['applicable'])} / {len(self.latest)}"
        self.status.setText(tr("Applicable") + " · " + total if self.latest else tr("No sample objects"))
        self.description.setText("   /   ".join([
            tr("Source") + " · " + (report["source"] or "—"),
            tr("Type") + " · " + tr(KINDS[report["valueKind"]]),
            tr("Allowed units") + " · " + (", ".join(report["units"]) or "—"),
        ]))
        headers = ["Object", "Class", "Status"]
        if self.baseline:
            headers.append("Previous result")
        headers.extend(["Occurrence count", "Criticality", "Evidence type", "From class", "Reason"])
        self.results.setColumnCount(len(headers))
        self.results.setHorizontalHeaderLabels([tr(label) for label in headers])
        previous = dict(self.baseline or {})
        for row in self.latest:
            values = [row["id"], row["code"], outcome(row)]
            if self.baseline:
                values.append(previous.pop((row["id"], row["code"]), tr("New object")))
            maximum = "∞" if row.get("maximum") == "unbounded" else row.get("maximum")
            count = f"{row['count']} / {row['minimum']}…{maximum}" if "minimum" in row else "—"
            criticality = {"blocking": tr("Blocking"), "advisory": tr("Advisory")}.get(row.get("criticality"), "—")
            detail = " · ".join(filter(None, [row.get("detail"), row.get("reason")]))
            evidence = tr(EVIDENCE.get(row.get("evidence"), "Not specified")) if "evidence" in row else "—"
            self.add_row(values + [count, criticality, evidence, self.classes.get(row.get("owner"), "—"), detail])
        for (obj, code), status in previous.items():
            self.add_row([obj, code, tr("Absent from sample"), status, "—", "—", "—", "—", "—"])
        self.results.resizeColumnsToContents()
        self.results.resizeRowsToContents()
        self.results.scrollToTop()
        self.results.horizontalScrollBar().setValue(0)

    def add_row(self, values):
        row = self.results.rowCount()
        self.results.insertRow(row)
        for column, value in enumerate(values):
            self.results.setItem(row, column, QTableWidgetItem(value))
