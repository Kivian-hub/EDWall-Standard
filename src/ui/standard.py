"""Desktop editor for the local draft standard."""
import sqlite3

from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QLineEdit, QListWidget,
    QPlainTextEdit, QTabWidget, QVBoxLayout, QWidget,
)

from src.adapters.projects import ProjectError
from src.model.standard import Attribute, KINDS, UNITS
from src.ui.appearance import STYLE
from src.ui.draft import action, caption


def combo(entries):
    widget = QComboBox()
    fill(widget, entries)
    return widget


def fill(widget, entries):
    old = widget.currentData()
    widget.blockSignals(True)
    widget.clear()
    for key, name in entries.items():
        widget.addItem(name, key)
    widget.setCurrentIndex(max(0, widget.findData(old)))
    widget.blockSignals(False)


class Editor(QDialog):
    def __init__(self, store, project, parent=None):
        super().__init__(parent)
        self.store, self.project = store, project
        self.setWindowTitle("Стандарт проекта — " + project.name)
        self.resize(1000, 720)
        self.setStyleSheet(STYLE + """
            QDialog, QTabWidget::pane { background:white; border:0; }
            QTabBar::tab { padding:10px 14px; color:#456080; }
            QTabBar::tab:selected { color:#1647b8; border-bottom:2px solid #1647b8; }
            QComboBox { padding:7px; background:white; border:1px solid #c6d1e0; border-radius:6px; }
            QListWidget::item { padding:9px; }
            QListWidget::item:selected { background:#dce8ff; color:#1647b8; }
            QLineEdit, QPushButton { height:32px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.addWidget(caption(project.name, "brand"))
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.notice = caption("", "saved")
        layout.addWidget(self.notice)
        self.attributes = Attributes(self)
        self.tabs.addTab(self.attributes, "Атрибуты и справочники")
        self.reload()

    def reload(self):
        self.model = self.store.read_standard(self.project.id)
        self.catalog = self.store.read_classes(self.project.id)
        for i in range(self.tabs.count()):
            self.tabs.widget(i).refresh()

    def commit(self, operation):
        try:
            with self.store.edit_standard(self.project) as model:
                result = operation(model)
            self.project = self.store.open(self.project.id)
            self.reload()
        except (ValueError, ProjectError, OSError, sqlite3.Error) as exc:
            self.notice.setStyleSheet("color:#ae3027")
            self.notice.setText(str(exc))
            return None
        self.notice.setStyleSheet("color:#13705f")
        self.notice.setText("Сохранено в проекте")
        return result


class Attributes(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QHBoxLayout(self)
        left = QVBoxLayout()
        box.addLayout(left, 1)
        self.items = QListWidget()
        left.addWidget(self.items)
        self.new = action("Новый атрибут", lambda: self.items.setCurrentRow(-1))
        left.addWidget(self.new)
        form = self.form = QFormLayout()
        form.setVerticalSpacing(7)
        form.setContentsMargins(20, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        box.addLayout(form, 2)
        self.fields = {}
        for key, title in (("code", "Код"), ("ru", "Название RU"), ("definition", "Определение RU"),
                           ("en", "Название EN"), ("english", "Определение EN"),
                           ("example", "Пример значения"), ("low", "Минимум"), ("high", "Максимум"),
                           ("length", "Точная длина")):
            self.fields[key] = QLineEdit()
            form.addRow(title, self.fields[key])
        self.kind = combo(KINDS)
        form.insertRow(5, "Тип", self.kind)
        self.quantity = combo({q: q for q in UNITS})
        self.unit = combo({u: u for group in UNITS.values() for u in group})
        form.addRow("Величина", self.quantity)
        form.addRow("Единица", self.unit)
        self.values = QPlainTextEdit(placeholderText="001 = Основное исполнение\n002 = Резервное исполнение")
        form.addRow("Код = название", self.values)
        self.save = action("Сохранить атрибут", self.apply, True)
        form.addRow("", self.save)
        self.items.currentRowChanged.connect(self.select)
        self.kind.currentIndexChanged.connect(self.visibility)

    def visibility(self):
        kind = self.kind.currentData()
        for widget in (self.quantity, self.unit, self.fields["low"], self.fields["high"]):
            self.form.setRowVisible(widget, kind == "decimal")
        self.form.setRowVisible(self.fields["length"], kind in ("text", "asciiDigits"))
        self.form.setRowVisible(self.values, kind == "list")

    def refresh(self):
        key = getattr(self, "key", None)
        self.items.clear()
        self.keys = list(self.editor.model.attributes)
        for attr in self.editor.model.attributes.values():
            self.items.addItem(f"{attr.code}   ·   {attr.ru}")
        self.items.setCurrentRow(self.keys.index(key) if key in self.keys else 0)
        self.select(self.items.currentRow())

    def select(self, row):
        self.key = self.keys[row] if row >= 0 else None
        attr = self.editor.model.attributes.get(self.key)
        for key, widget in self.fields.items():
            widget.setText(getattr(attr, key, ""))
        for widget, value in ((self.kind, attr.kind if attr else "text"),
                              (self.quantity, attr.quantity if attr else ""),
                              (self.unit, attr.unit if attr else "")):
            widget.setCurrentIndex(max(0, widget.findData(value)))
        self.values.setPlainText("\n".join(f"{k} = {v}" for k, v in attr.values.items()) if attr else "")
        self.visibility()
        self.save.setText("Сохранить изменения" if attr else "Создать атрибут")

    def apply(self):
        def save(model):
            fields = {k: w.text().strip() for k, w in self.fields.items() if self.form.isRowVisible(w)}
            kind = self.kind.currentData()
            if kind == "decimal":
                fields.update(quantity=self.quantity.currentData(), unit=self.unit.currentData())
            if kind == "list":
                values = {}
                for line in self.values.toPlainText().splitlines():
                    code, _, name = line.partition("=")
                    if code.strip() in values:
                        raise ValueError("Повтор кода в справочнике.")
                    values[code.strip()] = name.strip()
                fields["values"] = values
            return model.save_attribute(Attribute(kind=kind, **fields), self.key)

        key = self.editor.commit(save)
        if key:
            self.items.setCurrentRow(self.keys.index(key))
