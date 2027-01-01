"""Project-specific classes. Each explicit action commits one draft transaction."""
from src.ui.theme import apply_style
from src.i18n import tr

import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from src.adapters.catalog import ROLES
from src.adapters.projects import ProjectError
from src.model.classes import ClassError
from src.ui.appearance import STYLE


def caption(value, style="caption"):
    widget = QLabel(value)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    return widget


def action(name, slot, primary=False):
    widget = QPushButton(name)
    widget.setAutoDefault(False)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(slot)
    if primary:
        widget.setObjectName("primary")
    return widget


def describe(c):
    return f"{c.code}   ·   {c.name}"


class Draft(QDialog):
    def __init__(self, store, project, parent=None):
        super().__init__(parent)
        self.store, self.project = store, project
        self.setWindowTitle(tr('Project classes — {0}').format(project.name))
        self.resize(1040, 690)
        self.setObjectName("surface")
        apply_style(self, STYLE + """
            QDialog#surface {background:white;}
            QComboBox {border:1px solid #c6d1e0;border-radius:6px;padding:7px;background:white;}
            QListWidget::item {padding:9px;border-radius:6px;}
            QListWidget::item:selected {background:#dce8ff;color:#1647b8;}
            QListWidget::item:hover:!selected {background:#eaf0fa;}
            QPushButton {height:34px;padding:0 12px;}
            QLabel#section {font-size:20px;font-weight:600;}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(350)
        layout.addWidget(rail)
        left = QVBoxLayout(rail)
        left.setContentsMargins(20, 22, 20, 20)
        left.setSpacing(12)
        left.addWidget(caption(tr('Project classes'), "brand"))
        left.addWidget(caption(project.name, "muted"))
        self.new = action(tr('+  Create class'), self.begin, True)
        left.addWidget(self.new)
        self.query = QLineEdit()
        self.query.setPlaceholderText(tr('Code or name'))
        self.query.setClearButtonEnabled(True)
        left.addWidget(self.query)
        self.listing = QListWidget()
        left.addWidget(self.listing, 1)
        left.addWidget(caption(tr('Changes are saved in the project draft. Library CFIHOS remains unchanged.'), "muted"))
        right = QVBoxLayout()
        layout.addLayout(right, 1)
        right.setContentsMargins(24, 22, 24, 20)
        right.setSpacing(11)
        self.heading = caption("", "section")
        right.addWidget(self.heading)
        self.info = caption("", "muted")
        right.addWidget(self.info)
        line = QHBoxLayout()
        self.role = QComboBox()
        for key, title in ROLES.items():
            self.role.addItem(title, key)
        self.code = QLineEdit()
        self.code.setPlaceholderText(tr('Class code'))
        line.addWidget(self.role)
        line.addWidget(self.code, 1)
        right.addLayout(line)
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr('Class name'))
        right.addWidget(self.name)
        right.addWidget(caption(tr('Parent class')))
        self.parent_box = QComboBox()
        right.addWidget(self.parent_box)
        buttons = QHBoxLayout()
        self.remove = action(tr('Retire from project'), self.retire)
        buttons.addWidget(self.remove)
        buttons.addStretch()
        self.save = action(tr('Add to project'), self.apply, True)
        buttons.addWidget(self.save)
        right.addLayout(buttons)
        self.subtitle = caption("", "section")
        right.addWidget(self.subtitle)
        line = QHBoxLayout()
        self.target = QComboBox()
        self.connect_btn = action(tr('Link'), self.connect_pair)
        line.addWidget(self.target, 1)
        line.addWidget(self.connect_btn)
        right.addLayout(line)
        self.links = QListWidget()
        right.addWidget(self.links, 1)
        self.unlink = action(tr('Unlink'), self.disconnect_pair)
        right.addWidget(self.unlink, 0, Qt.AlignRight)
        footer = QHBoxLayout()
        self.notice = caption("", "saved")
        footer.addWidget(self.notice, 1)
        self.docs = action(tr('Class documents'), self.show_documents)
        self.tags = action(tr('Tagging'), self.show_tags)
        footer.addWidget(self.tags)
        footer.addWidget(self.docs)
        footer.addWidget(action(tr('Close'), self.accept))
        right.addLayout(footer)
        self.listing.currentItemChanged.connect(self.select)
        self.query.textChanged.connect(self.filter_items)
        self.role.currentIndexChanged.connect(self.options)
        self.links.currentItemChanged.connect(self.select_link)
        self.reload()

    def reload(self, key=None):
        self.project = self.store.open(self.project.id)
        data = self.store.read_classes(self.project.id)
        self.records = {c.id: c for c in data.classes}
        self.parents = dict(data.parents)
        self.pairs = data.installations
        self.listing.clear()
        selected = None
        for c in sorted(data.classes, key=lambda x: (x.role, x.code)):
            row = QListWidgetItem(f"{c.name}\n{ROLES[c.role]}   ·   {c.code}")
            row.setToolTip(describe(c))
            row.setData(Qt.UserRole, c.id)
            self.listing.addItem(row)
            if c.id == key:
                selected = row
        self.filter_items()
        if selected and selected.isHidden():
            self.query.clear()
        selected = selected or next((self.listing.item(i) for i in range(self.listing.count())
                                     if not self.listing.item(i).isHidden()), None)
        if selected:
            self.listing.setCurrentItem(selected)
        else:
            self.begin()

    def filter_items(self):
        query = self.query.text().strip().casefold()
        for index in range(self.listing.count()):
            row = self.listing.item(index)
            row.setHidden(query not in row.text().casefold())

    def begin(self):
        self.listing.setCurrentRow(-1)
        self.select(None)
        self.code.setFocus()

    def select(self, row):
        self.notice.clear()
        c = self.records[row.data(Qt.UserRole)] if row else None
        self.key = c.id if c else None
        own = bool(c and (c.origin.source, c.origin.version) == ("PROJECT", "DRAFT"))
        self.heading.setText(tr('Class card') if c else tr('New class'))
        if c:
            source = tr("Project class") if own else f"{c.origin.source}   /   {c.origin.version}"
            reference = c.code if own or c.origin.source == "CFIHOS" else c.origin.record_id
            self.info.setText(f"{source}   ·   {reference}")
        else:
            self.info.setText(tr('Select a role and enter a code unique within that role.'))
        self.code.setText(c.code if c else "")
        self.name.setText(c.name if c else "")
        self.role.setEnabled(not c)
        self.code.setReadOnly(bool(c))
        self.name.setReadOnly(bool(c))
        self.docs.setEnabled(bool(c))
        self.tags.setEnabled(bool(c))
        self.remove.setVisible(own)
        self.save.setVisible(not c or own)
        self.save.setText(tr('Save parent') if c else tr('Add to project'))
        self.parent_box.setEnabled(not c or own)
        if c:
            self.role.setCurrentIndex(self.role.findData(c.role))
        self.options()

    def show_tags(self):
        from src.ui.standard import Editor

        dialog = Editor(self.store, self.project, self)
        dialog.tabs.setCurrentWidget(dialog.tags)
        field = dialog.tags.obj
        field.setCurrentIndex(field.findData(self.key))
        dialog.tags.follow_rule()
        dialog.exec()
        dialog.deleteLater()
        self.reload(self.key)

    def show_documents(self):
        from src.ui.standard import Editor

        dialog = Editor(self.store, self.project, self)
        dialog.tabs.setCurrentWidget(dialog.documents)
        focus = dialog.documents.focus
        focus.setCurrentIndex(focus.findData(self.key))
        field = dialog.documents.doc if self.records[self.key].role == "document" else dialog.documents.obj
        field.setCurrentIndex(field.findData(self.key))
        dialog.exec()
        dialog.deleteLater()
        self.reload(self.key)

    def options(self):
        role = self.role.currentData()
        self.parent_box.clear()
        self.parent_box.addItem(tr('Without parent'), None)
        self.target.clear()
        self.links.clear()
        linked = {}
        for pair in self.pairs:
            if self.key in (pair.tag_id, pair.equipment_id):
                other = pair.tag_id if pair.equipment_id == self.key else pair.equipment_id
                linked[other] = pair
        for c in self.records.values():
            if c.role == role and c.id != self.key:
                self.parent_box.addItem(describe(c), c.id)
            if {c.role, role} == {"tag", "equipment"}:
                if c.id in linked:
                    pair = linked[c.id]
                    row = QListWidgetItem(describe(c))
                    if (pair.origin.source, pair.origin.version) == ("PROJECT", "DRAFT"):
                        row.setData(Qt.UserRole, pair.id)
                    else:
                        row.setText(row.text() + tr('  ·  Source relationship'))
                    self.links.addItem(row)
                else:
                    self.target.addItem(describe(c), c.id)
        if self.key in self.parents:
            self.parent_box.setCurrentIndex(self.parent_box.findData(self.parents[self.key]))
        active = bool(self.key and role in ("tag", "equipment"))
        self.subtitle.setText(tr('Allowed equipment') if role == "tag" else tr('Allowed positions'))
        for widget in (self.subtitle, self.target, self.links, self.connect_btn, self.unlink):
            widget.setVisible(active)
        if not self.target.count():
            self.target.addItem(tr('No free classes of another role'), None)
        self.connect_btn.setEnabled(bool(self.target.currentData()))
        self.links.setCurrentRow(0)
        self.select_link(self.links.currentItem())

    def select_link(self, row):
        self.unlink.setEnabled(bool(row and row.data(Qt.UserRole)))

    def commit(self, operation, message):
        try:
            with self.store.edit_classes(self.project) as edit:
                selected = operation(edit)
            self.reload(selected)
        except (ClassError, ProjectError, sqlite3.Error, OSError) as exc:
            apply_style(self.notice, "color:#b22938")
            self.notice.setText(str(exc))
        else:
            apply_style(self.notice, "")
            self.notice.setText(message)

    def apply(self):
        def update(edit):
            parent = self.parent_box.currentData()
            if not self.key:
                return edit.create(self.role.currentData(), self.code.text(), self.name.text(), parent).id
            edit.set_parent(self.key, parent)
            return self.key
        self.commit(update, tr('Saved in draft'))

    def connect_pair(self):
        def update(edit):
            a, b = self.key, self.target.currentData()
            edit.connect(a, b) if self.role.currentData() == "tag" else edit.connect(b, a)
            return self.key
        self.commit(update, tr('Relationship added'))

    def disconnect_pair(self):
        def update(edit):
            edit.disconnect(self.links.currentItem().data(Qt.UserRole))
            return self.key
        self.commit(update, tr('Relationship removed'))

    def retire(self):
        dialog = QMessageBox(QMessageBox.Question, tr('Project classes'),
                             tr('Retire class {0} from draft? The code stays in history.').format(self.code.text()), parent=self)
        confirm = dialog.addButton(tr('Retire'), QMessageBox.DestructiveRole)
        dialog.setDefaultButton(dialog.addButton(tr('Cancel'), QMessageBox.RejectRole))
        dialog.exec()
        if dialog.clickedButton() == confirm:
            self.commit(lambda edit: edit.retire(self.key), tr('Class retired from project'))
