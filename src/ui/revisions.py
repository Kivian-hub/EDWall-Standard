from src.i18n import tr, labels
import sqlite3

from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLineEdit, QPlainTextEdit,
                               QVBoxLayout, QWidget)

from src.adapters.projects import ProjectError
from src.adapters.revisions import ACTIONS, TITLES, events_for, status, transition
TITLES = labels(TITLES)
from src.ui.draft import action, caption


class Revisions(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        self.state = caption("", "brand")
        layout.addWidget(self.state)
        layout.addWidget(caption(tr('The first edit after publication creates a draft. Return a revision under review to its author before editing.')))
        layout.addWidget(caption(tr("This local decision records your own review. Independent approval requires another person in Server.")))
        form = QFormLayout()
        self.author, self.reason = QLineEdit(), QLineEdit()
        form.addRow(tr('Assignee'), self.author)
        form.addRow(tr('Reason'), self.reason)
        layout.addLayout(form)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.buttons = {}
        for key, title in (("review", tr('Submit for review')), ("returned", tr('Return')),
                           ("approved", tr('Approve')), ("published", tr('Publish'))):
            self.buttons[key] = action(title, lambda checked=False, k=key: self.apply(k),
                                       key == "published")
            bar.addWidget(self.buttons[key])
        self.log = QPlainTextEdit(readOnly=True)
        layout.addWidget(self.log)

    def refresh(self):
        e = self.editor
        events = events_for(e.store, e.project)
        state, revision = status(events, e.project.generation)
        self.state.setText(revision + " · " + TITLES[state])
        for k, button in self.buttons.items():
            button.setEnabled(state != "published" and k in ACTIONS[state])
        self.log.setPlainText("\n\n".join(
            f"{ev.revision}  ·  {TITLES[ev.state]}  ·  {ev.author}  ·  {ev.time}\n{ev.reason}"
            for ev in reversed(events)))

    def apply(self, key):
        e = self.editor
        try:
            e.project = transition(e.store, e.project, key, self.author.text(), self.reason.text())
            e.reload()
        except (ProjectError, ValueError, sqlite3.Error, OSError) as exc:
            e.notice.setText(str(exc))
            return
        self.reason.clear()
        e.notice.setText(self.state.text())
