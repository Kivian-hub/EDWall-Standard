"""EDWall-Standard Desktop project list and editor."""
from src.ui.atlas import apply_style
from src.i18n import tr, LANGUAGES, preference, save_language

import sqlite3
from datetime import datetime
from threading import Event
from time import monotonic

from PySide6.QtCore import Qt, QSize, QSignalBlocker, QTimer
from PySide6.QtGui import QIcon, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QApplication, QMainWindow, QScrollArea, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from src.adapters.library import LIBRARY
from src.model.classes import Origin
from src.adapters.projects import ProjectError
from src.adapters.revisions import events_for, status
from src.ui.browser import Browser
from src.ui.draft import Draft
from src.ui.standard import Editor
from src.ui.appearance import MUTED, STYLE, Blueprint, ProjectRow, brand_mark, button_icon, icon, mark, themed_image

ERRORS = (ProjectError, OSError, sqlite3.Error)


def label(text, style="muted"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, action, style=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


def divider():
    line = QFrame()
    line.setFixedHeight(1)
    line.setObjectName("divider")
    return line


class Workspace(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.library_path = store.folder.parent / "library" / LIBRARY.name
        from src.server.rdl import BUNDLED
        if BUNDLED.is_file():
            self.library_path = BUNDLED
        self.browser = None
        self.project = None
        self.original = ("", "", "")
        self.setWindowTitle("EDWall-Standard")
        self.setWindowIcon(QIcon(mark(128)))
        self.resize(1030, 685)
        self.setMinimumSize(350, 480)
        apply_style(self, STYLE)
        surface = QWidget()
        surface.setObjectName("surface")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(surface)
        shell = QWidget()
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        shell_layout.addWidget(scroll, 1)
        self.setCentralWidget(shell)
        layout = QHBoxLayout(surface)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        files = self.menuBar().addMenu(tr('Project'))
        settings_menu = self.menuBar().addMenu(tr("Settings"))
        settings = settings_menu.addMenu(tr("Language"))
        from PySide6.QtGui import QActionGroup
        choices = QActionGroup(settings)
        for code, title in LANGUAGES.items():
            choice = settings.addAction(title)
            choice.setCheckable(True)
            choice.setChecked(code == preference(store.folder.parent))
            choices.addAction(choice)
            choice.triggered.connect(lambda checked, value=code: self.set_language(value))
        theme = getattr(QApplication.instance(), "atlas_theme", None)
        if theme:
            for title, property_name, modes in (
                ("Appearance", "appearance", (("atlas", "Atlas"), ("eims", "EIMS"), ("studio", "Spatial Studio"))),
                ("Density", "density", (("regular", "Regular spacing"), ("compact", "Compact layout"))),
                ("Theme", "mode", (("system", "System"), ("light", "Light"), ("dark", "Dark"))),
            ):
                menu = settings_menu.addMenu(tr(title))
                group = QActionGroup(menu)
                for value, text in modes:
                    item = menu.addAction(tr(text))
                    item.setCheckable(True)
                    item.setChecked(value == getattr(theme, property_name))
                    group.addAction(item)
                    item.triggered.connect(lambda checked, key=property_name, mode=value: self.configure_theme(key, mode))
        files.addAction(tr('Back up…'), lambda: self.copy_project(False))
        files.addAction(tr('Restore backup…'), lambda: self.copy_project(True))
        files.addSeparator()
        files.addAction(tr("Open full editor…"), self.full_editor)
        files.addAction(tr("Open read-only view…"), lambda: self.full_editor(True))
        self.rail = self.sidebar()
        self.card = self.editor()
        layout.addWidget(self.rail)
        layout.addWidget(self.card, 1)
        shell_layout.addWidget(self.project_actions())
        self.compact = False
        self.switch_panel = self.menuBar().addAction(tr("Projects"), self.toggle_panel)
        self.switch_panel.setVisible(False)
        for shortcut, action in (("Ctrl+N", self.new_project), ("Ctrl+S", self.save),
                                 ("Ctrl+K", self.find_project), ("Ctrl+F", self.find_project), ("F5", self.refresh)):
            QShortcut(QKeySequence(shortcut), self).activated.connect(action)
        self.reload_list()
        first = self.listing.item(0)
        self.display(first.data(Qt.UserRole) if first else None)

    def configure_theme(self, key, value):
        QApplication.instance().atlas_theme.configure(**{key: value})
        self.update_panels(self.width())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "switch_panel"):
            return
        self.update_panels(event.size().width())

    def update_panels(self, width):
        theme = getattr(QApplication.instance(), "atlas_theme", None)
        compact = width < 800 or bool(theme and theme.appearance == "studio")
        if compact != self.compact:
            self.compact = compact
            self.art.setVisible(not compact)
            self.switch_panel.setVisible(compact)
            self.show_panel(False)

    def show_panel(self, projects):
        self.rail.setVisible(not self.compact or projects)
        self.card.setVisible(not self.compact or not projects)
        self.commit.parentWidget().setVisible(not self.compact or not projects)
        self.switch_panel.setText(tr("Project card") if projects else tr("Projects"))

    def toggle_panel(self):
        self.show_panel(self.rail.isHidden())

    def full_editor(self, reader=False):
        from src.server.browser import launch_browser
        from src.server.launch import desktop_session
        if not self.can_leave():
            return
        home = self.store.folder.parent
        selected = self.project.id if self.project else None
        opened = Event()
        try:
            with desktop_session(self.store, lambda: preference(home), selected, reader, opened=opened) as url:
                browser = launch_browser(url, home / "standard-editor")
                box = QMessageBox(self)
                box.setWindowTitle(tr("Full editor"))
                box.setText(tr("Waiting for the local editor to open…"))
                box.addButton(tr("End session"), QMessageBox.AcceptRole)
                timer = QTimer(box)
                deadline = monotonic() + 20
                failure = None
                announced = False

                def observe_start():
                    nonlocal failure, announced
                    code = browser.poll()
                    if code not in (None, 0):
                        failure = tr("The browser closed with exit code {0}. Open the editor again.").format(code)
                    elif opened.is_set():
                        if not announced:
                            announced = True
                            box.setText(tr("The local editor is open in a private browser window."))
                            box.setInformativeText(tr("Check in changes to see them in Desktop. Unfinished work remains available when you reopen the full editor."))
                    elif monotonic() >= deadline:
                        failure = tr("The local editor did not open. Close the private browser window and try again.")
                    if failure:
                        box.reject()

                timer.timeout.connect(observe_start)
                timer.start(100)
                box.exec()
                timer.stop()
                if failure:
                    raise OSError(failure)
        except (ProjectError, OSError, sqlite3.Error, ValueError) as exc:
            QMessageBox.warning(self, "EDWall-Standard", str(exc))
        self.reload_list()
        self.display(next((self.listing.item(i).data(Qt.UserRole) for i in range(self.listing.count())
                           if self.listing.item(i).data(Qt.UserRole).id == selected), None))

    def set_language(self, code):
        try:
            save_language(self.store.folder.parent, code)
        except OSError as exc:
            QMessageBox.warning(self, "EDWall-Standard", str(exc))
            return
        QMessageBox.information(self, "EDWall-Standard", tr("Reopen EDWall-Standard to apply the language change."))

    def copy_project(self, restore):
        from src.adapters.backup import ExistingProject, transfer
        from src.adapters.projects import ProjectStore
        if not self.can_leave():
            return
        root = self.store.folder.parent
        backups = root / "backups"
        try:
            if restore:
                source, _ = QFileDialog.getOpenFileName(
                    self, tr('Open trusted backup'), str(backups), "EDWall-Standard (*.soma.sqlite)",
                    options=QFileDialog.DontUseNativeDialog)
                if not source:
                    return
                target = self.store
            else:
                if not self.project:
                    raise ProjectError(tr('Select a project first.'))
                source = self.store.path(self.project.id)
                target = ProjectStore(backups / datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
            try:
                project = transfer(source, target)
            except ExistingProject:
                if not restore:
                    raise
                target = ProjectStore(root / "restored" / datetime.now().strftime("%Y%m%d-%H%M%S-%f") / "projects")
                project = transfer(source, target)
            if target is self.store:
                self.reload_list()
                self.display(project)
                self.select_current()
            QMessageBox.information(self, tr('Backup verified'), str(target.path(project.id)))
        except (*ERRORS, ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(self, tr('Backup failed'), str(exc))

    def sidebar(self):
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(280)
        box = QVBoxLayout(rail)
        box.setContentsMargins(19, 26, 19, 21)
        box.setSpacing(12)
        brand = QHBoxLayout()
        logo = QLabel()
        brand_mark(logo, 36)
        brand.addWidget(logo)
        brand.addWidget(label("EDWall-Standard", "brand"))
        brand.addStretch()
        box.addLayout(brand)
        box.addSpacing(8)
        self.create = button(tr(' New project'), self.new_project, "primary")
        button_icon(self.create, "new", "white")
        self.create.setIconSize(QSize(18, 18))
        self.create.setToolTip(tr('New project  ·  Ctrl+N'))
        box.addWidget(self.create)
        self.browse = button(tr(' Class library'), self.open_browser)
        button_icon(self.browse, "library")
        self.browse.setIconSize(QSize(19, 19))
        box.addWidget(self.browse)
        self.classes = button(tr(' Project classes'), lambda: self.open_classes())
        button_icon(self.classes, "folder")
        self.classes.setToolTip(tr('Available after saving the project card'))
        box.addWidget(self.classes)
        self.standard = button(tr(' Project standard'), lambda: self.open_classes(Editor))
        button_icon(self.standard, "library")
        box.addWidget(self.standard)
        box.addSpacing(5)
        head = QHBoxLayout()
        self.count = label(tr('Projects'), "caption")
        head.addWidget(self.count)
        head.addStretch()
        refresh = button("", self.refresh, "refresh")
        refresh.setFixedSize(28, 28)
        button_icon(refresh, "refresh", MUTED)
        refresh.setToolTip(tr('Refresh list  ·  F5'))
        refresh.setAccessibleName(tr('Refresh list'))
        head.addWidget(refresh)
        box.addLayout(head)
        self.search = QLineEdit(placeholderText=tr('Search by name or code'))
        self.search.setAccessibleName(tr('Search projects'))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_list)
        self.search.returnPressed.connect(self.first_match)
        box.addWidget(self.search)
        self.listing = QListWidget()
        self.listing.setAccessibleName(tr('Projects'))
        self.listing.setItemDelegate(ProjectRow(self.listing))
        self.listing.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.listing.setMouseTracking(True)
        self.listing.currentRowChanged.connect(self.switch)
        self.listing.itemActivated.connect(lambda _: self.show_panel(False))
        self.empty = label("")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignHCenter)
        box.addWidget(self.empty)
        box.addWidget(self.listing, 1)
        self.warning = label("", "error")
        self.warning.setWordWrap(True)
        box.addWidget(self.warning)
        box.addWidget(divider())
        local = QHBoxLayout()
        disk = QLabel()
        themed_image(disk, lambda: disk.setPixmap(icon("storage", MUTED).pixmap(18, 18)))
        local.addWidget(disk)
        text = label(tr('On this computer'), "storage")
        text.setToolTip(str(self.store.folder))
        local.addWidget(text)
        local.addStretch()
        box.addLayout(local)
        return rail

    def open_classes(self, dialog=Draft):
        try:
            editor = dialog(self.store, self.project, self)
            editor.exec()
            editor.deleteLater()
            self.reload_list()
            self.display(self.store.open(self.project.id))
        except ERRORS as exc:
            self.message(tr('Cannot open project editor. {0}').format(exc))

    def include_class(self):
        c = self.browser.current
        if not c or c.archived or not self.standard.isEnabled():
            return
        try:
            with self.store.edit_classes(self.project) as writer:
                writer.add(c.role, c.code, c.title, Origin("CFIHOS", "2.0.0", c.uid))
            self.reload_list()
            self.display(self.store.open(self.project.id))
            self.status.setText(tr('Class added {0}').format(c.code))
            self.browser.close()
        except (*ERRORS, ValueError) as exc:
            QMessageBox.warning(self.browser, tr('Project classes'), str(exc))

    def update_browser(self):
        if self.browser:
            self.browser.include.setVisible(self.standard.isEnabled())
            if self.project:
                self.browser.include.setText(tr('To project · ') + self.project.name[:18])
                self.browser.include.setToolTip(f"{self.project.name} · {self.project.id}")

    def open_browser(self):
        if self.browser:
            self.browser.showNormal()
            self.browser.raise_()
            self.browser.activateWindow()
            return
        try:
            self.browser = Browser(self.library_path, self)
            self.browser.include.clicked.connect(self.include_class)
            self.update_browser()
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
            QMessageBox.warning(self, tr('Class library'),
                                tr('Cannot open library CFIHOS. Check file and import.\n{0}\n{1}').format(self.library_path, exc))
            return
        if self.testAttribute(Qt.WA_DontShowOnScreen):
            self.browser.setAttribute(Qt.WA_DontShowOnScreen)
        self.browser.show()

    def editor(self):
        body = QWidget()
        body.setObjectName("body")
        box = QVBoxLayout(body)
        box.setContentsMargins(18, 22, 18, 28)
        box.setSpacing(0)
        header = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(5)
        text.addStretch()
        self.heading = label("", "title")
        self.heading.setWordWrap(True)
        self.subtitle = label("")
        text.addWidget(self.heading)
        text.addWidget(self.subtitle)
        text.addStretch()
        header.addLayout(text, 1)
        self.subtitle.setWordWrap(True)
        self.art = Blueprint()
        header.addWidget(self.art)
        box.addLayout(header)
        box.addSpacing(14)
        box.addWidget(divider())
        self.launchers = QVBoxLayout()
        self.launchers.setSpacing(6)
        self.launchers.setContentsMargins(0, 12, 0, 0)
        self.open_editor = button(tr("Open full editor…"), lambda: self.full_editor(False), "primary")
        self.open_reader = button(tr("Open read-only view…"), lambda: self.full_editor(True))
        self.launchers.addWidget(self.open_editor)
        self.launchers.addWidget(self.open_reader)
        box.addLayout(self.launchers)
        self.name = QLineEdit(placeholderText=tr('For example, Pump station'))
        self.code = QLineEdit(placeholderText=tr('For example, 001'))
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText(tr('Project purpose, site or other details'))
        self.notes.setTabChangesFocus(True)
        self.notes.setMinimumHeight(76)
        for title, entry in ((tr('Project name'), self.name), (tr('Project code'), self.code),
                             (tr('Description'), self.notes)):
            box.addSpacing(18)
            line = QHBoxLayout()
            caption = label(title, "caption")
            caption.setBuddy(entry)
            entry.setAccessibleName(title)
            line.addWidget(caption)
            line.addStretch()
            if entry is not self.name:
                line.addWidget(label(tr('Optional'), "hint"))
            box.addLayout(line)
            box.addSpacing(7)
            box.addWidget(entry, int(entry is self.notes))
            entry.textChanged.connect(self.edited)
        self.error = label("", "error")
        self.error.setWordWrap(True)
        self.error.setMinimumHeight(24)
        self.error.hide()
        box.addWidget(self.error)
        return body

    def project_actions(self):
        panel = QWidget()
        panel.setObjectName("body")
        footer = QHBoxLayout(panel)
        footer.setContentsMargins(18, 8, 18, 12)
        footer.setSpacing(10)
        self.status = label("", "saved")
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        self.revert = button(tr('Reset'), self.reset)
        footer.addWidget(self.revert)
        self.commit = button("", self.save, "primary")
        self.commit.setToolTip(tr('Save  ·  Ctrl+S'))
        footer.addWidget(self.commit)
        return panel

    def values(self):
        return self.name.text(), self.code.text(), self.notes.toPlainText()

    def edited(self):
        self.error.hide()
        dirty = self.values() != self.original
        self.open_editor.setVisible(bool(self.project))
        self.open_reader.setVisible(bool(self.project))
        self.standard.setEnabled(bool(self.project) and not dirty)
        self.classes.setEnabled(bool(self.project) and not dirty)
        self.update_browser()
        self.commit.setEnabled(dirty or not self.project)
        self.revert.setVisible(dirty)
        self.status.setText(tr('Unsaved changes') if dirty else
                            tr('Saved') if self.project else "")
        apply_style(self.status, "color: #906008" if dirty else "color: #13705f")
        self.setWindowTitle(("* " if dirty else "") +
                            (self.project.name if self.project else tr('New project')) + " — EDWall-Standard")

    def display(self, project):
        self.project = project
        self.original = (project.name, project.code, project.description) if project else ("", "", "")
        self.name.setText(self.original[0])
        self.code.setText(self.original[1])
        self.notes.setPlainText(self.original[2])
        self.heading.setText(tr('Project card') if project else tr('New project'))
        if project:
            local_time = datetime.fromisoformat(project.modified).astimezone()
            revision = status(events_for(self.store, project), project.generation)[1]
            self.subtitle.setText(revision + "  ·  " + tr('Modified {0:%d.%m.%Y %H:%M}  ·  {1}').format(
                local_time, project.id[:8]))
        else:
            self.subtitle.setText(tr('Enter a name to create a project.'))
        self.commit.setText(tr('Save') if project else tr('Create project'))
        self.create.setEnabled(bool(project))
        self.edited()
        self.select_current()
        self.show_panel(False)
        self.name.setFocus()

    def message(self, text):
        self.error.setText(text)
        self.error.show()

    def save(self):
        if self.project and self.original == self.values():
            return True
        try:
            result = (self.store.save(self.project, *self.values()) if self.project
                      else self.store.create(*self.values()))
        except ERRORS as exc:
            if not self.name.text().strip():
                self.name.setFocus()
            self.message(str(exc) if isinstance(exc, ProjectError)
                         else tr('Cannot save project. Check folder access and try again.'))
            return False
        self.search.clear()
        self.reload_list()
        self.display(result)
        return True

    def can_leave(self):
        if self.original == self.values():
            return True
        dialog = QMessageBox(QMessageBox.Question, "EDWall-Standard", tr('Save project changes?'), parent=self)
        save = dialog.addButton(tr('Save'), QMessageBox.AcceptRole)
        discard = dialog.addButton(tr('Discard'), QMessageBox.DestructiveRole)
        cancel = dialog.addButton(tr('Cancel'), QMessageBox.RejectRole)
        dialog.setDefaultButton(save)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == discard or (dialog.clickedButton() == save and self.save())

    def closeEvent(self, event):
        if not self.can_leave():
            event.ignore()
        else:
            event.accept()

    def reset(self):
        dialog = QMessageBox(QMessageBox.Question, "EDWall-Standard", tr('Discard unsaved changes?'), parent=self)
        discard = dialog.addButton(tr('Reset'), QMessageBox.DestructiveRole)
        dialog.setDefaultButton(dialog.addButton(tr('Cancel'), QMessageBox.RejectRole))
        dialog.exec()
        if dialog.clickedButton() == discard:
            self.display(self.project)

    def new_project(self):
        self.show_panel(False)
        if self.project is None:
            self.name.setFocus()
            return
        if self.can_leave():
            self.search.clear()
            self.display(None)

    def select_current(self):
        with QSignalBlocker(self.listing):
            self.listing.setCurrentRow(-1)
            for i in range(self.listing.count()):
                item = self.listing.item(i)
                active = bool(self.project and self.project.id == item.data(Qt.UserRole).id)
                item.setData(Qt.UserRole + 1, active)
                if active:
                    self.listing.setCurrentRow(i)

    def switch(self, row):
        if row < 0:
            return
        target = self.listing.item(row).data(Qt.UserRole)
        if self.project and target.id == self.project.id:
            return
        if not self.can_leave():
            self.select_current()
            return
        try:
            self.display(self.store.open(target.id))
        except ERRORS as exc:
            self.select_current()
            self.message(tr('Cannot open project. {0}').format(exc))

    def find_project(self):
        self.show_panel(True)
        self.search.setFocus()
        self.search.selectAll()

    def filter_list(self):
        query = self.search.text().strip().casefold()
        visible = 0
        with QSignalBlocker(self.listing):
            for i in range(self.listing.count()):
                item = self.listing.item(i)
                p = item.data(Qt.UserRole)
                match = query in f"{p.name} {p.code} {p.id}".casefold()
                item.setHidden(not match)
                visible += match
        self.empty.setText(tr('Nothing found') if query else tr('No projects yet'))
        self.empty.setVisible(not visible)

    def first_match(self):
        for i in range(self.listing.count()):
            if not self.listing.item(i).isHidden():
                self.switch(i)
                self.show_panel(False)
                break

    def reload_list(self):
        projects, issues = self.store.catalog()
        with QSignalBlocker(self.listing):
            self.listing.clear()
            for p in projects:
                item = QListWidgetItem(p.name)
                item.setData(Qt.UserRole, p)
                item.setToolTip(f"{p.name}\n{p.code}  ·  {p.id[:8]}")
                self.listing.addItem(item)
        self.count.setText(tr('Projects  ·  {0}').format(len(projects)))
        self.warning.setVisible(bool(issues))
        self.warning.setText(tr('Files that could not be opened: {0}').format(len(issues)))
        self.warning.setToolTip("\n".join(issues))
        self.filter_list()

    def refresh(self):
        if self.can_leave():
            self.reload_list()
            current = next((self.listing.item(i).data(Qt.UserRole) for i in range(self.listing.count())
                            if self.project and self.listing.item(i).data(Qt.UserRole).id == self.project.id), None)
            self.display(current)
