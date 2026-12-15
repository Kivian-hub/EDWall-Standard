from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from src.model.profiles import DESTINATIONS, DIALECTS, check_profile, settings, targets
from src.ui.draft import action, caption


class Profiles(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.destination = QComboBox()
        self.destination.addItems(list(DESTINATIONS))
        self.dialect = QComboBox()
        self.dialect.addItems(DIALECTS)
        self.limit = QSpinBox()
        self.limit.setRange(1, 32767)
        form.addRow("Назначение", self.destination)
        form.addRow("Диалект · вся строка, с учётом регистра", self.dialect)
        form.addRow("Предел длины выражения", self.limit)
        self.warning = caption("")
        layout.addWidget(self.warning)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["В проекте", "Внешнее имя · пусто для отмены"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 450)
        layout.addWidget(self.table)
        self.save = action("Сохранить и проверить профиль", self.apply, True)
        layout.addWidget(self.save)
        self.destination.currentIndexChanged.connect(self.refresh)

    def refresh(self):
        model, catalog = self.editor.model, self.editor.catalog
        dest = self.destination.currentText()
        default = settings({}, "ECMAScript", 2048) if dest == "Synapse" else settings({})
        cfg = settings(**model.profiles.get(dest, default))
        self.dialect.setCurrentText(cfg["dialect"])
        self.limit.setValue(cfg["limit"])
        rows = targets(model, catalog)
        for key in cfg["mappings"]:
            rows.setdefault(key, "Удалено · " + key)
        self.table.setRowCount(len(rows))
        for i, (key, label) in enumerate(rows.items()):
            item = QTableWidgetItem(label)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            item.setData(Qt.UserRole, key)
            self.table.setItem(i, 0, item)
            self.table.setItem(i, 1, QTableWidgetItem(cfg["mappings"].get(key, "")))
        try:
            count = len(check_profile(model, catalog, dest))
            status = f"Проверено выражений в сохранённом профиле — {count}."
        except ValueError as exc:
            status = str(exc)
        self.warning.setWordWrap(True)
        self.warning.setText(DESTINATIONS[dest] + "\n" + status)

    def apply(self):
        def change(model):
            mappings = {self.table.item(i, 0).data(Qt.UserRole): self.table.item(i, 1).text()
                        for i in range(self.table.rowCount()) if self.table.item(i, 1).text()}
            model.profiles[self.destination.currentText()] = settings(
                mappings, self.dialect.currentText(), self.limit.value())
        self.editor.commit(change)
