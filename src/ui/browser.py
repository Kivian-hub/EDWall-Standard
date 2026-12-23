"""Read-only CFIHOS browser with persistent search and related-class history."""
from src.ui.atlas import apply_style
from src.i18n import tr

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QSignalBlocker
from PySide6.QtGui import QColor, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFrame, QHeaderView, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QSplitter, QTabBar, QTableView, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from src.adapters.catalog import DEFINITIONS, ROLES, read_card, read_index
from src.adapters.library import open_library
from src.model.classes import search_text
from src.ui.appearance import BLUE, MUTED, STYLE, brand_mark, mark

STYLE_BROWSER = STYLE + """
QWidget#browser,QWidget#card {background:white;}
QFrame#panel {background:#f5f7fb;}
QLabel#section {font-size:20px; font-weight:650;}
QLabel#className {font-size:25px; font-weight:650;}
QLabel#role {background:#e5eeff; color:#1849bc; padding:4px 10px; font-size:13px;
             font-weight:600; border-radius:5px;}
QLabel#source {font-size:13px;color:#485e7d;}
QLabel#version {color:#425d80;font-size:13px;}
QLabel#code {font:600 14px "Consolas";color:#334a70;}
QSplitter::handle {background:#dce3ee;}
QComboBox {background:white;padding:6px;border-radius:5px;border:1px solid #c6d1e0;}
QCheckBox {font-size:13px;}
QTreeWidget {border:none;outline:none;background:transparent;font-size:14px;}
QTreeWidget::item {padding:5px 2px;border-radius:4px;}
QTreeWidget::item:hover {background:#eaf0fa;}
QTreeWidget::item:selected {background:#dce8ff;color:#1647b8;}
QTreeWidget::branch:selected {background:#f5f7fb;}
QTreeWidget::item:selected:!active {background:#dce8ff;color:#1647b8;}
QScrollBar:vertical {background:#f3f6fb; width:11px; margin:0;}
QScrollBar::handle:vertical {background:#b5c4da; border-radius:4px; min-height:24px;}
QScrollBar::handle:vertical:hover {background:#8098bb;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QPushButton {height:32px;padding:0 12px;}
QTabBar::tab {background:white;color:#516482;font-size:14px;font-weight:600;
              padding:8px 11px;border-bottom:2px solid #e0e7f2;}
QTabBar::tab:selected {color:#194dcf;border-bottom:3px solid #2454d6;}
QTabBar::tab:hover {background:#eff4ff;}
QTableView {border:1px solid #dae2ee;border-radius:6px;gridline-color:#edf0f6;
            outline:none;background:white;alternate-background-color:#f7f9fc;font-size:14px;
            selection-color:#153c95;selection-background-color:#e4edff;}
QTableView::item {padding:4px;}
QHeaderView::section {background:#eef3fa;border:none;padding:7px 5px;color:#415776;
                       font-size:13px;font-weight:600;}
QPlainTextEdit#excerpt {font-size:14px;color:#384d6a;background:white;border:none;padding:0;}
QLineEdit#filter {min-height:20px;font-size:14px;padding:5px 10px;}
"""

HEADERS = ((tr('Property'), tr('Type'), tr('SI unit'), tr('Code CFIHOS')),
           (tr('Name'), tr('Relationship'), tr('Code')),
           (tr('Standard record'), tr('Standard'), tr('Record number'), tr('Document type')))
TAB_NAMES = (tr('Properties'), tr('Relationships'), tr('Documents'))


def text(value="", style="muted"):
    label = QLabel(value)
    label.setTextFormat(Qt.PlainText)
    label.setObjectName(style)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


def excerpt(lines):
    box = QPlainTextEdit()
    box.setReadOnly(True)
    box.setObjectName("excerpt")
    box.setFixedHeight(lines * 21 + 8)
    box.setTabChangesFocus(True)
    return box


class Rows(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []
        self.headers = ()

    def replace(self, headers, rows):
        self.beginResetModel()
        self.headers, self.rows = headers, rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def headerData(self, section, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers[section]

    def data(self, index, role):
        if not index.isValid():
            return None
        item = self.rows[index.row()]
        value = item.cells[index.column()]
        if role == Qt.DisplayRole:
            return (tr('[Retired] ') if item.archived and not index.column() else "") + value
        if role == Qt.ToolTipRole:
            return "\n".join((*item.cells, item.source, item.detail))
        if role == Qt.ForegroundRole:
            if item.archived:
                return QColor(MUTED)
            if item.target and not index.column():
                return QColor(BLUE)


class Browser(QWidget):
    def __init__(self, path, parent=None):
        super().__init__(parent, Qt.Window)
        self.path = path
        with open_library(path) as db:
            self.index = read_index(db)
        self.current = None
        self.history = []
        self.setWindowTitle(tr('Class library — EDWall-Standard'))
        self.setWindowIcon(QIcon(mark(128)))
        self.setObjectName("browser")
        self.setAttribute(Qt.WA_StyledBackground)
        apply_style(self, STYLE_BROWSER)
        self.resize(1220, 754)
        self.setMinimumSize(900, 600)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        split = QSplitter()
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        split.addWidget(self.sidebar())
        split.addWidget(self.details())
        split.setSizes([345, 875])
        split.setStretchFactor(1, 1)
        outer.addWidget(split)
        for keys, slot in (("Ctrl+F", self.focus_search), ("Alt+Left", self.go_back), ("Esc", self.close)):
            QShortcut(QKeySequence(keys), self).activated.connect(slot)
        self.rebuild()
        self.search.setFocus()

    def sidebar(self):
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setMinimumWidth(286)
        box = QVBoxLayout(panel)
        box.setContentsMargins(17, 21, 15, 14)
        box.setSpacing(12)
        head = QHBoxLayout()
        logo = QLabel()
        brand_mark(logo, 32)
        head.addWidget(logo)
        head.addWidget(text(tr('Class library'), "section"), 1)
        box.addLayout(head)
        box.addWidget(text("CFIHOS Extended   /   2.0.0", "version"))
        self.search = QLineEdit(placeholderText=tr('Code or name RU / EN'))
        self.search.setAccessibleName(tr('Look up class'))
        self.search.setClearButtonEnabled(True)
        box.addWidget(self.search)
        controls = QHBoxLayout()
        self.role = QComboBox()
        self.role.setAccessibleName(tr('Class role'))
        self.role.addItem(tr('All roles'), "")
        for role, name in ROLES.items():
            self.role.addItem(name, role)
        controls.addWidget(self.role, 1)
        self.archive = QCheckBox(tr('Retired items'))
        self.archive.setToolTip(tr('Include retired classes and card rows'))
        controls.addWidget(self.archive)
        box.addLayout(controls)
        self.count = text("", "caption")
        box.addWidget(self.count)
        self.tree = QTreeWidget()
        self.tree.setAccessibleName(tr('Classes'))
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(15)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setTextElideMode(Qt.ElideRight)
        self.tree.setUniformRowHeights(False)
        box.addWidget(self.tree, 1)
        box.addWidget(text(tr('Read only    ·    Ctrl+F to search'), "hint"))
        self.tree.currentItemChanged.connect(self.select_node)
        self.tree.itemClicked.connect(self.reselect)
        self.search.textChanged.connect(self.rebuild)
        self.search.returnPressed.connect(self.first_result)
        self.role.currentIndexChanged.connect(self.rebuild)
        self.archive.toggled.connect(self.rebuild)
        return panel

    def details(self):
        body = QWidget()
        body.setObjectName("card")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 19, 24, 16)
        self.empty = text(tr('No classes found. Change the query or filters.'))
        self.empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty)
        self.content = QWidget()
        layout.addWidget(self.content)
        box = QVBoxLayout(self.content)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        top = QHBoxLayout()
        self.back = QPushButton(tr('←  Back'))
        self.back.setToolTip(tr('Return to previous card  ·  Alt+←'))
        self.back.clicked.connect(self.go_back)
        top.addWidget(self.back)
        self.up = QPushButton(tr('Go to parent'))
        self.up.clicked.connect(lambda: self.navigate(self.current.parent))
        top.addWidget(self.up)
        self.include = QPushButton(tr('To project'))
        self.include.setVisible(self.parent() is not None)
        top.addWidget(self.include)
        top.addStretch()
        self.badge = text("", "role")
        self.code = text("", "code")
        top.addWidget(self.badge)
        top.addWidget(self.code)
        box.addLayout(top)
        self.trail = text("", "hint")
        self.title = text("", "className")
        self.translation = text()
        self.source = text("", "source")
        for line in (self.trail, self.title, self.translation, self.source):
            line.setWordWrap(True)
            box.addWidget(line)
        self.definition = excerpt(3)
        self.definition.setAccessibleName(tr('Class definition'))
        box.addWidget(self.definition)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        for name in TAB_NAMES:
            self.tabs.addTab(name)
        box.addWidget(self.tabs)
        self.note = text("", "hint")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        bar = QHBoxLayout()
        self.filter = QLineEdit(placeholderText=tr('Search section'))
        self.filter.setObjectName("filter")
        self.filter.setAccessibleName(tr('Search section'))
        self.filter.setClearButtonEnabled(True)
        bar.addWidget(self.filter, 1)
        self.total = text("", "hint")
        bar.addWidget(self.total)
        self.follow = QPushButton(tr('Open class  →'))
        self.follow.setObjectName("primary")
        self.follow.clicked.connect(self.open_link)
        bar.addWidget(self.follow)
        box.addLayout(bar)
        self.table = QTableView()
        self.table.setAccessibleName(tr('Card records'))
        self.model = Rows(self.table)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        box.addWidget(self.table, 1)
        self.lineage = text("", "source")
        self.lineage.setWordWrap(True)
        box.addWidget(self.lineage)
        self.detail = excerpt(3)
        self.detail.setAccessibleName(tr('Selected record details'))
        self.detail.setToolTip(tr('Scroll for the full record and conditions'))
        box.addWidget(self.detail)
        self.table.selectionModel().currentRowChanged.connect(self.describe)
        self.table.activated.connect(self.open_link)
        self.tabs.currentChanged.connect(self.change_tab)
        self.filter.textChanged.connect(self.fill)
        return body

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def rebuild(self):
        query = self.search.text().strip()
        entries = self.index.find(query, self.role.currentData(), self.archive.isChecked())
        self.count.setText((tr('Results') if query else tr('Class tree')) + f"   ·   {len(entries)}")
        self.history.clear()
        self.nodes = {}
        with QSignalBlocker(self.tree):
            self.tree.clear()
            groups = {}
            if not query:
                for r, name in ROLES.items():
                    if any(c.role == r for c in entries):
                        group = QTreeWidgetItem(self.tree, [name])
                        group.setFlags(Qt.ItemIsEnabled)
                        group.setForeground(0, QColor(BLUE))
                        font = group.font(0)
                        font.setBold(True)
                        group.setFont(0, font)
                        group.setExpanded(True)
                        groups[r] = group
            for item in entries:
                caption = item.title + (tr('  ·  Retired') if item.archived else "")
                if query:
                    caption += f"\n{ROLES[item.role]}   ·   {item.code}"
                node = QTreeWidgetItem([caption])
                node.setData(0, Qt.UserRole, item.uid)
                node.setToolTip(0, f"{item.title}\n{item.name}  ·  {item.code}")
                if item.archived:
                    node.setForeground(0, QColor(MUTED))
                self.nodes[item.uid] = node
            for item in entries:
                node = self.nodes[item.uid]
                if query:
                    self.tree.addTopLevelItem(node)
                else:
                    parent = next((a for a in reversed(self.index.ancestors(item.uid)) if a.uid in self.nodes), None)
                    (self.nodes[parent.uid] if parent else groups[item.role]).addChild(node)
            if entries:
                chosen = entries[0]
                if not query:
                    chosen = next((c for c in entries if self.current and c.uid == self.current.uid),
                                  next((c for c in entries if c.code == "CFIHOS-30000521" and c.role == "tag"),
                                       chosen))
                node = self.nodes[chosen.uid]
                parent = node.parent()
                while parent:
                    parent.setExpanded(True)
                    parent = parent.parent()
                self.tree.setCurrentItem(node)
                self.tree.scrollToItem(node, QAbstractItemView.PositionAtCenter)
        self.content.setVisible(bool(entries))
        self.empty.setVisible(not entries)
        if entries:
            self.show_class(chosen.uid)
        else:
            self.current = None

    def first_result(self):
        if self.nodes:
            node = next(iter(self.nodes.values())) if self.search.text().strip() else self.tree.currentItem()
            self.tree.setCurrentItem(node)
            self.select_node(node)

    def reselect(self, node):
        if self.history:
            self.select_node(node)

    def select_node(self, node):
        uid = node.data(0, Qt.UserRole) if node else None
        if uid:
            self.history.clear()
            self.show_class(uid)

    def show_class(self, uid, state=None):
        c = self.index.items[uid]
        self.current = c
        with open_library(self.path) as db:
            card = read_card(db, self.index, uid, self.archive.isChecked())
        self.sections = [card.properties, card.relations, card.documents]
        self.back.setEnabled(bool(self.history))
        self.up.setVisible(bool(c.parent))
        self.include.setEnabled(not c.archived)
        self.badge.setText(ROLES[c.role] + (tr('  ·  Retired') if c.archived else ""))
        self.code.setText(c.code)
        path = "  /  ".join(p.title for p in self.index.ancestors(uid))
        self.trail.setText(path or (tr('Document type') if c.role == "document" else tr('Hierarchy root')))
        self.title.setText(c.title)
        self.setWindowTitle(tr('{0} · {1} — Library EDWall-Standard').format(c.title, ROLES[c.role]))
        self.translation.setText(tr('EN   {0}   ·   RU   Draft translation by EDWall-Standard').format(c.name) if c.ru else
                                 tr('EN   Original name   ·   RU   No translation'))
        self.source.setText(f"CFIHOS 2.0.0   /   {c.sheet} · {c.row}" +
                            (f"   /   tag or equipment class · {c.common_row}" if c.common_row else "") +
                            (tr('   /   Short code {0}').format(c.short_code) if c.short_code else ""))
        definition = tr('No source definition.')
        if c.definition:
            translated = DEFINITIONS.get(c.code, tr('No definition translation'))
            definition = f"RU   {translated}\nEN   {c.definition}"
        self.definition.setPlainText(definition)
        self.definition.setToolTip(definition)
        start = next((i for i, values in enumerate(self.sections) if values), 0)
        with QSignalBlocker(self.tabs):
            for i, values in enumerate(self.sections):
                self.tabs.setTabText(i, f"{TAB_NAMES[i]}   {len(values)}")
            self.tabs.setCurrentIndex(state[0] if state else start)
        self.change_tab(self.tabs.currentIndex(), state)

    def change_tab(self, tab, state=None):
        notes = (tr('Properties assigned directly to this class.'),
                 tr('Source library relationships and standards.'),
                 tr('All related standard records. Project applicability has not been checked.'))
        self.note.setText(notes[tab])
        with QSignalBlocker(self.filter):
            self.filter.setText(state[1] if state else "")
        self.fill()
        if state and state[2] >= 0:
            self.table.selectRow(state[2])
            self.table.verticalScrollBar().setValue(state[3])
            self.table.horizontalScrollBar().setValue(state[4])

    def fill(self):
        tab = self.tabs.currentIndex()
        needle = search_text(self.filter.text())
        source = self.sections[tab]
        rows = [r for r in source if needle in search_text(" ".join((*r.cells, r.source, r.detail)))] if needle else source
        self.model.replace(HEADERS[tab], rows)
        header = self.table.horizontalHeader()
        for col, width in enumerate(((0, 80, 145, 157), (0, 150, 155), (0, 154, 130, 157))[tab]):
            if width:
                header.setSectionResizeMode(col, QHeaderView.Interactive)
                self.table.setColumnWidth(col, width)
            else:
                header.setMinimumSectionSize(72)
                header.setSectionResizeMode(col, QHeaderView.Stretch)
        self.total.setText(tr('{0} of {1}').format(len(rows), len(source)) if needle else "")
        if rows:
            self.table.selectRow(0)
        self.describe()

    def describe(self):
        idx = self.table.currentIndex().row()
        row = self.model.rows[idx] if idx >= 0 else None
        self.follow.setVisible(bool(row and row.target))
        if row:
            self.lineage.setText(tr('Source   /   ') + row.source)
            self.detail.setPlainText("  ·  ".join(row.cells) + ("\n" + row.detail if row.detail else ""))
        else:
            self.lineage.setText(tr('No matches found') if self.filter.text() else tr('No source records for this section.'))
            self.detail.clear()

    def open_link(self):
        idx = self.table.currentIndex().row()
        if idx >= 0:
            self.navigate(self.model.rows[idx].target)

    def navigate(self, uid):
        if uid:
            self.history.append((self.current.uid, (self.tabs.currentIndex(), self.filter.text(),
                                 self.table.currentIndex().row(), self.table.verticalScrollBar().value(),
                                 self.table.horizontalScrollBar().value())))
            self.show_class(uid)

    def go_back(self):
        if self.history:
            self.show_class(*self.history.pop())
