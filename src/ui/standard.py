"""Desktop editor for the local draft standard."""
from src.ui.atlas import apply_style
from src.i18n import tr, labels
import sqlite3
from copy import deepcopy
from dataclasses import fields

from src.model.impact import impact

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLineEdit, QListWidget,
    QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from src.adapters.projects import ProjectError
from src.adapters.catalog import ROLES
from src.model.standard import Attribute, KINDS, STATES, UNITS
from src.model.evidence import EVIDENCE, CRITICALITY
STATES = labels(STATES)
KINDS = labels(KINDS)
from src.ui.appearance import STYLE
from src.ui.draft import action, caption

QUANTITY_LABELS = {"Расход": "Flow", "Давление": "Pressure", "Длина": "Length",
                   "Масса": "Mass", "Температура": "Temperature"}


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
        self.setWindowTitle(tr('Project standard — ') + project.name)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            width = min(1000, max(760, avail.width() - 40))
            height = min(680, max(540, avail.height() - 48))
        else:
            width, height = 1000, 680
        self.setMinimumSize(720, 500)
        self.resize(width, height)
        apply_style(self, STYLE + """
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
        self.author = QLineEdit(placeholderText=tr('Author of deviations and matrix decisions'))
        layout.addWidget(self.author)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.notice = caption("", "saved")
        layout.addWidget(self.notice)
        self.attributes = Attributes(self)
        self.tabs.addTab(self.attributes, tr('Attributes and dictionaries'))
        self.inheritance = Inheritance(self)
        self.tabs.addTab(self.inheritance, tr('Inheritance'))
        self.schedule = Schedule(self)
        self.tabs.addTab(self.schedule, tr('Stages'))
        self.matrix = Matrix(self)
        self.tabs.addTab(self.matrix, tr('Matrix'))
        self.documents = Documents(self)
        self.tabs.addTab(self.documents, tr('Documents'))
        from src.ui.tagging import References, Tags
        self.tags = Tags(self)
        self.tabs.addTab(self.tags, tr('Tagging'))
        self.references = References(self)
        self.tabs.addTab(self.references, tr('Mask relationships'))
        from src.ui.profiles import Profiles
        self.profiles = Profiles(self)
        self.tabs.addTab(self.profiles, tr('Profiles'))
        from src.ui.revisions import Revisions
        self.revisions = Revisions(self)
        self.tabs.addTab(self.revisions, tr('Revisions'))
        from src.ui.export import Export
        self.export = Export(self)
        self.tabs.addTab(self.export, tr('Export version'))
        self.reload()

    def reload(self):
        self.model = self.store.read_standard(self.project.id)
        self.catalog = self.store.read_classes(self.project.id)
        for i in range(self.tabs.count()):
            self.tabs.widget(i).refresh()

    def review_impact(self, text):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('Change impact'))
        dialog.resize(840, 520)
        layout = QVBoxLayout(dialog)
        layout.addWidget(caption(tr('Affected rules and requirements')))
        dialog.report = QPlainTextEdit(readOnly=True)
        dialog.report.setPlainText(text)
        layout.addWidget(dialog.report)
        dialog.confirm = action(tr('Save in draft'), dialog.accept, True)
        layout.addWidget(dialog.confirm)
        layout.addWidget(action(tr('Cancel'), dialog.reject))
        result = dialog.exec()
        dialog.deleteLater()
        return result

    def commit(self, operation):
        try:
            candidate = deepcopy(self.model)
            result = operation(candidate)
            report = impact(self.project, self.catalog, self.model, candidate)
            if report and not self.review_impact(report):
                self.notice.setText(tr('Change cancelled'))
                return None
            with self.store.edit_standard(self.project) as model:
                if model != self.model:
                    raise ValueError(tr('Standard changed. Open the current version.'))
                for f in fields(candidate):
                    setattr(model, f.name, getattr(candidate, f.name))
            self.project = self.store.open(self.project.id)
            self.reload()
        except (ValueError, ProjectError, OSError, sqlite3.Error) as exc:
            apply_style(self.notice, "color:#ae3027")
            self.notice.setText(str(exc))
            return None
        apply_style(self.notice, "color:#13705f")
        self.notice.setText(tr('Saved in project'))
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
        self.new = action(tr('New attribute'), self.begin)
        left.addWidget(self.new)
        self.where = action(tr('Attribute masks'), lambda: editor.tags.references("attr", self.key))
        left.addWidget(self.where)
        form = self.form = QFormLayout()
        form.setVerticalSpacing(7)
        form.setContentsMargins(20, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        box.addLayout(form, 2)
        self.fields = {}
        for key, title in (("code", tr('Code')), ("ru", tr('Name RU')), ("definition", tr('Definition RU')),
                           ("en", tr('Name EN')), ("english", tr('Definition EN')),
                           ("example", tr('Example value')), ("low", tr('Minimum')), ("high", tr('Maximum')),
                           ("length", tr('Exact length'))):
            self.fields[key] = QLineEdit()
            form.addRow(title, self.fields[key])
        self.kind = combo(KINDS)
        form.insertRow(5, tr('Type'), self.kind)
        self.quantity = QComboBox()
        self.unit = QComboBox()
        form.addRow(tr('Quantity'), self.quantity)
        form.addRow(tr('Unit'), self.unit)
        self.values = QPlainTextEdit(placeholderText=tr('001 = Primary configuration\n002 = Backup configuration'))
        form.addRow(tr('Code = name'), self.values)
        self.level = combo({"corporate": tr('Corporate'), "customer": tr('Customer'), "project": tr('Project')})
        self.reason = QLineEdit(placeholderText=tr('Reason for deviation'))
        form.addRow(tr('Edit at layer'), self.level)
        form.addRow(tr('Reason'), self.reason)
        self.save = action(tr('Save attribute'), self.apply, True)
        form.addRow("", self.save)
        self.items.currentRowChanged.connect(self.select)
        self.kind.currentIndexChanged.connect(self.visibility)
        self.quantity.currentIndexChanged.connect(lambda _: self.update_units())

    def begin(self):
        self.items.setCurrentRow(-1)
        self.select(-1)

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
        self.where.setEnabled(bool(self.key))
        attr = self.editor.model.attributes.get(self.key)
        for key, widget in self.fields.items():
            widget.setText(getattr(attr, key, ""))
        self.kind.setCurrentIndex(self.kind.findData(attr.kind if attr else "text"))
        quantities = {key: tr(label) for key, label in QUANTITY_LABELS.items()}
        if attr and attr.quantity:
            quantities.setdefault(attr.quantity, attr.quantity)
        fill(self.quantity, quantities)
        self.quantity.setCurrentIndex(max(0, self.quantity.findData(attr.quantity if attr else "")))
        self.update_units(reload=True)
        self.values.setPlainText("\n".join(f"{k} = {v}" for k, v in attr.values.items()) if attr else "")
        self.visibility()
        self.reason.clear()
        for widget in (self.level, self.reason):
            self.form.setRowVisible(widget, self.key in self.editor.model.layers)
        self.save.setText(tr('Save changes') if attr else tr('Create attribute'))

    def update_units(self, reload=False):
        quantity = self.quantity.currentData()
        attr = self.editor.model.attributes.get(self.key)
        units = {unit: unit for unit in UNITS.get(quantity, ())}
        if attr and attr.quantity == quantity:
            units.setdefault(attr.unit, attr.unit or "—")
        fill(self.unit, units)
        if reload and attr and attr.quantity == quantity:
            self.unit.setCurrentIndex(self.unit.findData(attr.unit))

    def apply(self):
        def save(model):
            fields = {k: w.text().strip() for k, w in self.fields.items() if self.form.isRowVisible(w)}
            kind = self.kind.currentData()
            if kind == "decimal":
                fields.update(quantity=self.quantity.currentData(), unit=self.unit.currentData())
            if kind == "list":
                values = {}
                for line in self.values.toPlainText().splitlines():
                    if not line.strip():
                        continue
                    code, _, name = line.partition("=")
                    if code.strip() in values:
                        raise ValueError(tr('Duplicate dictionary code.'))
                    values[code.strip()] = name.strip()
                fields["values"] = values
            value = Attribute(kind=kind, **fields)
            if self.key in model.layers:
                return model.override(self.key, self.level.currentData(), value, self.reason.text(), self.editor.author.text())
            return model.save_attribute(value, self.key)

        key = self.editor.commit(save)
        if key:
            self.items.setCurrentRow(self.keys.index(key))


class Inheritance(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        self.source = combo({})
        self.attach = action(tr('Accept base'), self.adopt, True)
        box.addWidget(caption(tr('Shared base · Attribute snapshot from another project')))
        box.addWidget(self.source)
        box.addWidget(self.attach)
        self.info = caption("", "muted")
        box.addWidget(self.info)
        self.attr = combo({})
        box.addWidget(self.attr)
        self.chain = QPlainTextEdit()
        self.chain.setReadOnly(True)
        box.addWidget(self.chain)
        self.layer = combo({"corporate": tr('Corporate'), "customer": tr('Customer'), "project": tr('Project')})
        self.reset = action(tr('Remove deviation at selected layer'), self.remove)
        box.addWidget(self.layer)
        box.addWidget(self.reset)
        from src.ui.upgrade import controls
        controls(self, box)
        self.attr.currentIndexChanged.connect(self.show_chain)
        self.layer.currentIndexChanged.connect(self.show_chain)

    def refresh(self):
        model = self.editor.model
        self.projects = {p.id: p for p in self.editor.store.catalog()[0] if p.id != self.editor.project.id}
        fill(self.source, {k: f"{p.name} · {k[:8]} · №{p.generation}" for k, p in self.projects.items()})
        self.attach.setEnabled(bool(self.projects) and not model.attributes)
        from src.ui.upgrade import refresh
        refresh(self)
        self.source.setEnabled(self.attach.isEnabled())
        b = model.basis
        self.info.setText(tr('Base · {0} · {1} · №{2}').format(b['name'], b['id'], b['version']) if b else
                          tr('Connect before creating the first attribute.'))
        fill(self.attr, {k: model.attributes[k].code for k in model.layers})
        self.show_chain()

    def show_chain(self):
        chain = self.editor.model.layers.get(self.attr.currentData(), {})
        lines = []
        for level, title in (("base", tr('Base')), ("corporate", tr('Corporate')),
                             ("customer", tr('Customer')), ("project", tr('Project'))):
            if level in chain:
                row = chain[level]
                a = Attribute(**row["value"])
                lines.append(f"{title}  ·  {row['reason']}\n{a.code}  {a.ru}  {a.definition}\n"
                             f"{a.en}  {a.english}  {KINDS[a.kind]}  {a.low}…{a.high} {a.unit}  "
                             f"{a.length}  {a.values or ''}  {a.example}")
            else:
                lines.append(title + tr('  ·  no decision'))
        self.chain.setPlainText("\n\n".join(lines))
        self.reset.setEnabled(self.layer.currentData() in chain)

    def remove(self):
        self.editor.commit(lambda m: m.override(self.attr.currentData(), self.layer.currentData(), None, ""))

    def adopt(self):
        source = self.projects[self.source.currentData()]

        def apply(model):
            base = self.editor.store.read_standard(source.id)
            if self.editor.store.open(source.id) != source:
                raise ValueError(tr('Base changed. Reopen the editor.'))
            model.inherit(source, base)
        self.editor.commit(apply)


class Schedule(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        self.inputs = {}
        self.options = {}
        self.add = {}
        box.addWidget(caption(tr('Project dictionaries'), "brand"))
        for group, title in (("stages", tr('Stage')), ("disciplines", tr('Discipline')), ("sources", tr('Source'))):
            row = QHBoxLayout()
            box.addLayout(row)
            row.addWidget(caption(title), 1)
            self.options[group] = combo({})
            row.addWidget(self.options[group], 2)
            self.inputs[group] = QLineEdit(placeholderText=tr('New name'))
            row.addWidget(self.inputs[group], 2)
            self.add[group] = action(tr('Add'), lambda checked=False, g=group: self.create(g))
            row.addWidget(self.add[group])
        self.remove = action(tr('Delete selected stage'), lambda: editor.commit(
            lambda m: m.remove_stage(self.options["stages"].currentData())))
        box.addWidget(self.remove)
        box.addWidget(caption(tr('Stage assignments'), "brand"))
        self.attr = combo({})
        box.addWidget(self.attr)
        self.save = action(tr('Assign selected discipline and source to stage'), self.apply, True)
        box.addWidget(self.save)
        self.rows = QListWidget()
        box.addWidget(self.rows)

    def refresh(self):
        m = self.editor.model
        for group, widget in self.options.items():
            fill(widget, getattr(m, group))
        fill(self.attr, {k: a.code + " · " + a.ru for k, a in m.attributes.items()})
        self.rows.clear()
        for key, entry in m.assignments.items():
            attr, stage = key.split("/")
            self.rows.addItem("   ·   ".join((m.attributes[attr].code, m.stages[stage],
                               m.disciplines[entry["discipline"]], m.sources[entry["source"]])))

    def create(self, group):
        key = self.editor.commit(lambda m: m.add_term(group, self.inputs[group].text().strip()))
        if key:
            self.inputs[group].clear()
            widget = self.options[group]
            widget.setCurrentIndex(widget.findData(key))

    def apply(self):
        self.editor.commit(lambda m: m.assign(self.attr.currentData(),
                                              *(w.currentData() for w in self.options.values())))


class Matrix(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        filters = QHBoxLayout()
        box.addLayout(filters)
        self.stage = combo({})
        self.discipline = combo({})
        for title, widget in ((tr('Stage'), self.stage), (tr('Discipline'), self.discipline)):
            filters.addWidget(caption(title))
            filters.addWidget(widget, 1)
            widget.currentIndexChanged.connect(self.populate)
        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.currentCellChanged.connect(self.inspect)
        box.addWidget(self.table)
        self.info = caption("", "muted")
        box.addWidget(self.info)
        self.state = combo(STATES)
        self.reason = QLineEdit(placeholderText=tr('Project decision rationale'))
        self.save = action(tr('Apply to cell'), self.apply, True)
        requirement = QHBoxLayout()
        requirement.addWidget(self.state, 1)
        self.evidence = combo({"": tr("Not specified"), **labels(EVIDENCE)})
        self.criticality = combo({"": tr("By obligation"), **labels(CRITICALITY)})
        self.evidence.setToolTip(tr("Synapse cannot transfer evidence requirements. Use the EDWall-3D publication to retain them."))
        self.evidence.currentIndexChanged.connect(self.evidence_changed)
        for label, field in ((tr("Evidence type"), self.evidence), (tr("Criticality"), self.criticality)):
            text = caption(label)
            text.setBuddy(field)
            field.setAccessibleName(label)
            requirement.addWidget(text)
            requirement.addWidget(field, 1)
        box.addLayout(requirement)
        box.addWidget(self.reason)
        box.addWidget(self.save)
        self.replace = QCheckBox(tr('Include individual project decisions'))
        self.preview = action(tr('Preview bulk edit'), self.review)
        box.addWidget(self.replace)
        self.applicability = action(tr("Preview applicability"), self.check_sample)
        commands = QHBoxLayout()
        commands.addWidget(self.preview)
        commands.addWidget(self.applicability)
        box.addLayout(commands)
        self.table.itemSelectionChanged.connect(self.selection)

    def selection(self):
        self.save.setEnabled(len(self.table.selectedItems()) == 1)
        self.evidence.setEnabled(self.save.isEnabled())
        self.evidence_changed()
        self.preview.setEnabled(bool(self.table.selectedItems()))
        self.applicability.setEnabled(bool(self.table.currentItem()) and
                                      self.stage.currentData() != self.editor.model.basis.get("stage"))

    def evidence_changed(self):
        if not self.evidence.currentData():
            self.criticality.setCurrentIndex(0)
        self.criticality.setEnabled(bool(self.evidence.currentData()) and self.save.isEnabled())

    def check_sample(self):
        from src.ui.requirement_preview import Applicability
        item = self.table.currentItem()
        if not item or not self.applicability.isEnabled():
            return
        dialog = Applicability(self, *item.data(Qt.UserRole).split("/"))
        dialog.exec()
        dialog.deleteLater()
        self.table.setFocus()

    def review(self):
        keys = [item.data(Qt.UserRole) for item in self.table.selectedItems()]
        state, reason = self.state.currentData(), self.reason.text()
        model = self.editor.model
        try:
            changed, protected = model.preview(keys, state, reason, self.replace.isChecked(), catalog=self.editor.catalog)
        except ValueError as exc:
            self.editor.notice.setText(str(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('Review bulk edit'))
        dialog.resize(790, 430)
        layout = QVBoxLayout(dialog)
        layout.addWidget(caption(tr('To change {0}   ·   Exceptions {1}').format(len(changed), len(protected))))
        layout.addWidget(caption(reason, "muted"))
        report = QPlainTextEdit()
        report.setReadOnly(True)
        layout.addWidget(report)
        for key in changed + protected:
            obj, attr, stage = key.split("/")
            old = model.requirements.get(key)
            before = STATES[old["state"]] if old else "—"
            if old and old["local"]:
                before += tr(' (individual)')
            after = tr('unchanged') if key in protected else STATES[state]
            report.appendPlainText(f"{self.rows[obj]} / {self.columns[attr]} / {model.stages[stage]}"
                                   f"   ·   {before} → {after}")
        confirm = action(tr('Confirm'), dialog.accept, True)
        confirm.setEnabled(bool(changed))
        layout.addWidget(confirm)
        layout.addWidget(action(tr('Cancel'), dialog.reject))

        def apply(model):
            for key in changed:
                model.decide(key, state, reason, local=False, author=self.editor.author.text(),
                             catalog=self.editor.catalog)

        if dialog.exec() and changed:
            self.editor.commit(apply)
        self.replace.setChecked(False)
        dialog.deleteLater()

    def refresh(self):
        model = self.editor.model
        fill(self.stage, model.stages)
        fill(self.discipline, {"": tr('All'), **model.disciplines})
        self.populate()

    def populate(self):
        model = self.editor.model
        stage = self.stage.currentData()
        discipline = self.discipline.currentData()
        t = self.table
        old = t.currentItem().data(Qt.UserRole) if t.currentItem() else None
        t.blockSignals(True)
        t.clear()
        self.rows = {c.id: f"{ROLES[c.role]} · {c.code} · {c.name}" for c in self.editor.catalog.classes}
        self.columns = {k: f"{a.code} · {a.ru}" for k, a in model.attributes.items()
                        if stage and (not discipline or
                        model.assignments.get(k + "/" + stage, {}).get("discipline") == discipline)}
        t.setRowCount(len(self.rows))
        t.setColumnCount(len(self.columns))
        t.setVerticalHeaderLabels(list(self.rows.values()))
        t.setHorizontalHeaderLabels(list(self.columns.values()))
        selected = (0, 0)
        for r, obj in enumerate(self.rows):
            for c, attr in enumerate(self.columns):
                key = "/".join((obj, attr, stage))
                decision = model.requirements.get(key)
                item = QTableWidgetItem(STATES[decision["state"]] if decision else "—")
                item.setData(Qt.UserRole, key)
                item.setToolTip(decision["reason"] if decision else tr('Missing decision'))
                t.setItem(r, c, item)
                if key == old:
                    selected = (r, c)
        t.resizeColumnsToContents()
        t.resizeRowsToContents()
        if self.rows and self.columns:
            t.setCurrentCell(*selected)
        t.blockSignals(False)
        self.inspect()

    def inspect(self):
        item = self.table.currentItem()
        self.selection()
        self.reason.clear()
        if not item:
            self.info.setText(tr('Add classes, attributes and stages or check filters.'))
            return
        model = self.editor.model
        key = item.data(Qt.UserRole)
        obj, attr, stage = key.split("/")
        assignment = model.assignments.get(attr + "/" + stage)
        detail = (model.disciplines[assignment["discipline"]] + " · " + model.sources[assignment["source"]]
                  if assignment else tr('No assignment set'))
        from src.model.requirement_preview import effective_cell
        from src.model.tagging import ancestors
        owner, decision = effective_cell(model, ancestors(self.editor.catalog, obj), attr, stage)
        policy = decision.get("evidencePolicy", {})
        self.evidence.setCurrentIndex(self.evidence.findData(policy.get("evidence", "")))
        self.criticality.setCurrentIndex(self.criticality.findData(policy.get("criticality", "")))
        self.evidence_changed()
        origin = tr('No decision')
        if decision:
            origin = (tr('Project · ') if decision["local"] else tr('Bulk decision · ')) + decision["reason"]
            if owner != obj:
                origin = tr("From class") + " · " + self.rows[owner] + " · " + origin
            self.state.setCurrentIndex(self.state.findData(decision["state"]))
            self.reason.setText(decision["reason"])
        self.info.setText(f"{self.rows[obj]} / {self.columns[attr]} / {model.stages[stage]}\n{origin} · {detail}")

    def apply(self):
        key = self.table.currentItem().data(Qt.UserRole)
        self.editor.commit(lambda model: model.decide(
            key, self.state.currentData(), self.reason.text(), author=self.editor.author.text(),
            evidence=self.evidence.currentData(), criticality=self.criticality.currentData()))


class Documents(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        form = QFormLayout()
        box.addLayout(form)
        self.obj, self.doc, self.stage, self.discipline = (combo({}) for _ in range(4))
        self.reason = QLineEdit()
        for name, widget in ((tr('Object'), self.obj), (tr('Document'), self.doc), (tr('Stage'), self.stage),
                             (tr('Owner'), self.discipline), (tr('Reason'), self.reason)):
            form.addRow(name, widget)
        self.save = action(tr('Require document'), self.apply, True)
        box.addWidget(self.save)
        box.addWidget(caption(tr('Requirements by object or document class')))
        self.focus = combo({})
        self.focus.currentIndexChanged.connect(self.filter)
        box.addWidget(self.focus)
        self.rows = QListWidget()
        box.addWidget(self.rows)

    def refresh(self):
        classes = self.editor.catalog.classes
        model = self.editor.model
        self.labels = {c.id: f"{ROLES[c.role]} · {c.code} · {c.name}" for c in classes}
        fill(self.obj, {c.id: self.labels[c.id] for c in classes if c.role != "document"})
        fill(self.doc, {c.id: self.labels[c.id] for c in classes if c.role == "document"})
        fill(self.stage, model.stages)
        fill(self.discipline, model.disciplines)
        fill(self.focus, {"": tr('All classes'), **self.labels})
        self.filter()

    def filter(self):
        self.rows.clear()
        key = self.focus.currentData()
        model = self.editor.model
        for ids, row in model.documents.items():
            obj, doc, stage = ids.split("/")
            if not key or key in (obj, doc):
                self.rows.addItem(tr('{0} → {1}\n{2} · {3} · Required · Project · {4}').format(self.labels[obj], self.labels[doc], model.stages[stage], model.disciplines[row['discipline']], row['reason']))

    def apply(self):
        self.editor.commit(lambda m: m.require_document(self.obj.currentData(), self.doc.currentData(),
                           self.stage.currentData(), self.discipline.currentData(), self.reason.text()))
