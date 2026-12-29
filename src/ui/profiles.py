from src.i18n import tr, labels
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from src.model.profiles import DESTINATIONS, DIALECTS, check_profile, settings, targets
DESTINATIONS = labels(DESTINATIONS)
from src.ui.draft import action, caption


class Profiles(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.destination = QComboBox()
        self.destination.addItem(tr("Basic format"), "Synapse")
        self.dialect = QComboBox()
        for index, value in enumerate(DIALECTS):
            self.dialect.addItem("Soma-1 " + tr("without alternatives") if index == 1 else value, value)
        self.limit = QSpinBox()
        self.limit.setRange(1, 32767)
        form.addRow(tr('Assignment'), self.destination)
        form.addRow(tr('Dialect · full string, case sensitive'), self.dialect)
        form.addRow(tr('Expression length limit'), self.limit)
        self.warning = caption("")
        layout.addWidget(self.warning)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr('In project'), tr('External name · leave blank to remove')])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 450)
        layout.addWidget(self.table)
        self.save = action(tr('Save and validate profile'), self.apply, True)
        layout.addWidget(self.save)
        self.destination.currentIndexChanged.connect(self.refresh)

    def refresh(self):
        model, catalog = self.editor.model, self.editor.catalog
        dest = self.destination.currentData()
        default = settings({}, "ECMAScript", 2048) if dest == "Synapse" else settings({})
        cfg = settings(**model.profiles.get(dest, default))
        self.dialect.setCurrentIndex(self.dialect.findData(cfg["dialect"]))
        self.limit.setValue(cfg["limit"])
        rows = targets(model, catalog)
        for key in cfg["mappings"]:
            rows.setdefault(key, tr('Deleted · ') + key)
        self.table.setRowCount(len(rows))
        for i, (key, label) in enumerate(rows.items()):
            item = QTableWidgetItem(label)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            item.setData(Qt.UserRole, key)
            self.table.setItem(i, 0, item)
            self.table.setItem(i, 1, QTableWidgetItem(cfg["mappings"].get(key, "")))
        try:
            count = len(check_profile(model, catalog, dest))
            status = tr('Expressions checked in saved profile — {0}.').format(count)
        except ValueError as exc:
            status = str(exc)
        self.warning.setWordWrap(True)
        self.warning.setText(DESTINATIONS[dest] + "\n" + status)

    def apply(self):
        def change(model):
            mappings = {self.table.item(i, 0).data(Qt.UserRole): self.table.item(i, 1).text()
                        for i in range(self.table.rowCount()) if self.table.item(i, 1).text()}
            model.profiles[self.destination.currentData()] = settings(
                mappings, self.dialect.currentData(), self.limit.value())
        self.editor.commit(change)
