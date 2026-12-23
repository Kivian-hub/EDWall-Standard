"""Qt editor of reusable blocks and their occurrences in the draft."""
from src.ui.atlas import apply_style
from src.i18n import tr
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLineEdit,
    QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout, QWidget,
)

from src.model.tagging import Block
from src.ui.draft import action, caption
from src.ui.standard import combo, fill


def row(layout, *widgets):
    bar = QHBoxLayout()
    for w in widgets:
        bar.addWidget(w, int(isinstance(w, QLineEdit)))
    layout.addLayout(bar)


def choose(widget, key):
    widget.setCurrentIndex(widget.findData(key))


class Order(QListWidget):
    moved = Signal(int, int)
    start = None

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton and self.itemAt(event.pos()):
            self.start = event.pos(), self.currentRow()

    def mouseMoveEvent(self, event):
        if self.start and (self.start[0] - event.pos()).manhattanLength() >= QApplication.startDragDistance():
            target = self.indexAt(event.pos()).row()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            if target >= 0:
                self.setCurrentRow(target)
                self.scrollToItem(self.item(target))
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        start, self.start = self.start, None
        self.viewport().unsetCursor()
        target = self.indexAt(event.pos()).row()
        super().mouseReleaseEvent(event)
        if (start and target >= 0 and target != start[1] and
                (start[0] - event.pos()).manhattanLength() >= QApplication.startDragDistance()):
            self.moved.emit(start[1], target)


class Tags(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        apply_style(self, """
            QLineEdit { height: 23px; padding: 5px 9px; }
            QLineEdit:focus { padding: 4px 8px; }
            QComboBox { padding: 5px; }
            QPushButton { padding: 0 10px; height: 30px; }
            QListWidget { background: #f5f8fc; }
            QListWidget::item { padding: 7px; }
        """)
        layout = QHBoxLayout(self)
        layout.setSpacing(18)
        left, center, right = QVBoxLayout(), QVBoxLayout(), QVBoxLayout()
        for column, width in ((left, 3), (center, 4), (right, 4)):
            column.setSpacing(7)
            layout.addLayout(column, width)
        left.addWidget(caption(tr('Block library')))
        self.library = QListWidget()
        left.addWidget(self.library, 1)
        self.insert = action(tr('Insert into mask'), self.append_block, True)
        left.addWidget(self.insert)
        self.edit = action(tr('Edit'), self.edit_block)
        self.where = action(tr('Relationships'), lambda: self.references("block", self.selected))
        row(left, self.edit, self.where)
        self.title = QLineEdit(placeholderText=tr('Block name'))
        self.source = combo({})
        self.regex = QLineEdit(placeholderText=tr('Fragment Regex'))
        self.source.currentIndexChanged.connect(self.toggle)
        self.save_block = action(tr('Create block'), self.create_block)
        for w in (self.title, self.source, self.regex, self.save_block):
            left.addWidget(w)
        self.dash = action(tr('Hyphen'), lambda: self.preset(tr('Hyphen'), "-"))
        self.dot = action(tr('Dot'), lambda: self.preset(tr('Dot'), r"\."))
        row(left, self.dash, self.dot)
        center.addWidget(caption(tr('Mask · draft')))
        self.rule = combo({})
        center.addWidget(self.rule)
        self.name = QLineEdit(placeholderText=tr('New mask name'))
        center.addWidget(self.name)
        self.create = action(tr('Create'), self.create_rule)
        self.copy = action(tr('Copy'), self.clone)
        row(center, self.create, self.copy)
        self.order = Order()
        self.order.setToolTip(tr('Drag blocks to reorder. Changes are saved immediately.'))
        center.addWidget(self.order, 1)
        self.up = action("↑", lambda: self.shift(-1))
        self.down = action("↓", lambda: self.shift(1))
        self.repeat = action(tr('Clone'), self.duplicate)
        self.delete = action(tr('Remove'), self.remove)
        row(center, self.up, self.down, self.repeat, self.delete)
        self.tip = caption(tr('The new mask starts with the selected block. Order changes are saved immediately.'), "muted")
        center.addWidget(self.tip)
        self.compare = action(tr('Relationships and comparison'), lambda: self.references())
        center.addWidget(self.compare)
        right.addWidget(caption(tr('Class and assignment')))
        self.obj = combo({})
        right.addWidget(self.obj)
        self.linked = combo({})
        self.linked.setAccessibleName(tr('Linked masks'))
        right.addWidget(self.linked)
        self.origin = caption("", "muted")
        right.addWidget(self.origin)
        self.reason = QLineEdit(placeholderText=tr('Assignment rationale'))
        right.addWidget(self.reason)
        self.assign = action('＋ ' + tr('Link mask'), self.nominate, True)
        self.reset = action(tr('Unlink mask'), self.unassign)
        self.follow = action(tr('Open'), self.follow_rule)
        row(right, self.assign, self.reset, self.follow)
        right.addWidget(caption(tr('Tagging attribute')))
        self.attr = combo({})
        right.addWidget(self.attr)
        self.codes = QLineEdit(placeholderText=tr('Separate codes with | or use attribute format'))
        right.addWidget(self.codes)
        self.enable = action(tr('Allow'), lambda: self.bind(True))
        self.disable = action(tr('Exclude'), lambda: self.bind(False))
        row(right, self.enable, self.disable)
        self.sample = QLineEdit(readOnly=True, placeholderText=tr('Sample'))
        self.expression = QLineEdit(readOnly=True, placeholderText=tr('Resulting expression'))
        self.trial = QLineEdit(placeholderText=tr('Enter a tag to test'))
        self.result = caption("", "muted")
        right.addWidget(caption(tr('Test selected mask')))
        for widget in (self.sample, self.expression, self.trial, self.result):
            right.addWidget(widget)
        right.addStretch()
        self.trial.textChanged.connect(self.preview)
        self.regex.textChanged.connect(self.check_fragment)
        self.obj.currentIndexChanged.connect(self.context)
        self.linked.currentIndexChanged.connect(self.assignment_info)
        self.attr.currentIndexChanged.connect(self.load_binding)
        self.library.currentRowChanged.connect(self.buttons)
        self.library.itemDoubleClicked.connect(self.append_block)
        self.order.moved.connect(self.move_block)
        self.order.itemClicked.connect(lambda item: self.locate(self.keys[self.order.row(item)]))
        self.order.currentRowChanged.connect(self.buttons)
        self.rule.currentIndexChanged.connect(self.populate)

    @property
    def model(self):
        return self.editor.model

    @property
    def current(self):
        return self.rule.currentData()

    @property
    def selected(self):
        item = self.library.currentItem()
        return item.data(Qt.UserRole) if item else None

    def describe(self, key):
        b = self.model.blocks[key]
        detail = self.model.attributes[b.attribute].code if b.attribute else b.regex
        return f"{b.name}   ·   {detail}"

    def refresh(self):
        fill(self.source, {"": tr('Regular expression'),
                           **{k: a.code + " · " + a.ru for k, a in self.model.attributes.items()}})
        self.labels = self.editor.matrix.rows
        fill(self.obj, self.labels)
        fill(self.attr, {k: a.code + " · " + a.ru for k, a in self.model.attributes.items()})
        self.toggle()
        old = self.selected
        self.library.clear()
        from collections import Counter
        counts = Counter(self.describe(k) for k in self.model.blocks)
        for k in sorted(self.model.blocks, key=self.describe):
            detail = self.describe(k)
            item = QListWidgetItem(detail + ("  ·  " + k[:6] if counts[detail] > 1 else ""))
            item.setToolTip(item.text() + "\n" + k)
            item.setData(Qt.UserRole, k)
            self.library.addItem(item)
            if k == old:
                self.library.setCurrentItem(item)
        if not self.selected:
            self.library.setCurrentRow(0)
        fill(self.rule, {k: v["name"] for k, v in self.model.rules.items()})
        self.populate()

    def toggle(self):
        self.regex.setVisible(not self.source.currentData())

    def populate(self):
        old = self.order.currentRow()
        self.order.clear()
        self.keys = list(self.model.rules.get(self.current, {}).get("order", []))
        for n, key in enumerate(self.keys, 1):
            item = QListWidgetItem(f"{n:02}    {self.describe(key)}")
            item.setToolTip(item.text() + "\n" + key)
            self.order.addItem(item)
        self.order.setCurrentRow(max(0, min(old, len(self.keys)-1)))
        self.buttons()
        self.context()

    def context(self):
        obj = self.obj.currentData()
        entries, _ = self.model.effective_masks(self.editor.catalog, obj)
        fill(self.linked, {entry["rule"]: self.model.rules[entry["rule"]]["name"] for entry in entries})
        if self.linked.findData(self.current) >= 0:
            choose(self.linked, self.current)
        self.assign.setEnabled(bool(obj and self.current) and all(
            self.current != entry["rule"] for entry in self.model.local_masks(obj)))
        self.reason.clear()
        self.assignment_info()
        self.load_binding()
        self.preview()

    def assignment_info(self):
        obj, key = self.obj.currentData(), self.linked.currentData()
        entries, owner = self.model.effective_masks(self.editor.catalog, obj)
        entry = next((row for row in entries if row["rule"] == key), None)
        self.reset.setEnabled(bool(entry) and obj == owner)
        self.follow.setEnabled(bool(entry))
        if entry:
            source = tr('Project') if obj == owner else tr('From ') + self.labels[owner]
            self.origin.setText(f"{self.model.rules[key]['name']} · {source} · {entry['reason']}")
        else:
            self.origin.setText(tr('No mask assigned'))

    def check_fragment(self):
        if self.source.currentData() or not self.regex.text():
            self.preview()
            return
        try:
            Block(tr('Draft'), regex=self.regex.text())
        except ValueError as exc:
            self.result.setText(str(exc))
            return
        self.preview()

    def preview(self):
        self.expression.clear()
        self.sample.clear()
        try:
            mask = self.model.calculate(self.editor.catalog, self.obj.currentData(), self.current)
            self.sample.setText(mask.example)
            self.expression.setText(mask.expression)
            for widget in (self.sample, self.expression):
                widget.setCursorPosition(0)
                widget.setToolTip(widget.text())
            detail = mask.inspect(self.trial.text()) if self.trial.text() else tr('Full string · case sensitive')
            self.result.setText(detail)
        except ValueError as exc:
            self.result.setText(str(exc))

    def follow_rule(self):
        key = self.linked.currentData()
        if key:
            choose(self.rule, key)

    def load_binding(self):
        obj, attr = self.obj.currentData(), self.attr.currentData()
        link = self.model.bindings.get(f"{obj}/{attr}")
        self.codes.setText("|".join(link["codes"]) if link else "")
        self.enable.setEnabled(bool(obj and attr))
        self.disable.setEnabled(bool(obj and attr))
        self.enable.setText(tr('Allow') if not link or not link["enabled"] else tr('Save'))
        self.disable.setText(tr('Exclude') if not link or link["enabled"] else tr('Excluded'))

    def bind(self, enabled):
        text = self.codes.text()
        codes = text.split("|") if enabled and text else []
        self.editor.commit(lambda m: m.bind(self.obj.currentData(), self.attr.currentData(), codes, enabled))

    def nominate(self):
        if self.current:
            self.editor.commit(lambda m: m.attach_mask(self.editor.catalog, self.obj.currentData(),
                                                      self.current, self.reason.text()))

    def unassign(self):
        self.editor.commit(lambda m: m.detach_mask(self.obj.currentData(), self.linked.currentData()))

    def buttons(self):
        i = self.order.currentRow()
        self.up.setEnabled(i > 0)
        self.down.setEnabled(0 <= i < self.order.count()-1)
        self.delete.setEnabled(i >= 0 and self.order.count() > 1)
        self.repeat.setEnabled(i >= 0)
        self.edit.setEnabled(bool(self.selected))
        self.where.setEnabled(bool(self.selected))
        self.compare.setEnabled(bool(self.current))
        self.insert.setEnabled(bool(self.selected and self.current))
        self.copy.setEnabled(bool(self.current))
        self.create.setEnabled(bool(self.selected))

    def locate(self, key):
        for i in range(self.library.count()):
            if self.library.item(i).data(Qt.UserRole) == key:
                self.library.setCurrentRow(i)
                return

    def create_block(self):
        attr = self.source.currentData() or ""
        key = self.editor.commit(lambda m: m.save_block(
            Block(self.title.text().strip(), attr, "" if attr else self.regex.text())))
        if key:
            self.locate(key)
            self.title.clear()
            self.regex.clear()

    def preset(self, name, text):
        options = self.keys + list(self.model.blocks)
        existing = next((k for k in options if self.model.blocks[k].regex == text), None)
        if not existing:
            existing = self.editor.commit(lambda m: m.save_block(Block(name, regex=text)))
        if existing:
            self.locate(existing)
            if self.current:
                self.append_block()

    def create_rule(self):
        self.make([self.selected])

    def clone(self):
        self.make(self.keys, True)

    def make(self, order, clone=False):
        def save(model):
            blocks = order
            if clone:
                mapping = {key: model.save_block(model.blocks[key]) for key in dict.fromkeys(order)}
                blocks = [mapping[k] for k in order]
            return model.save_rule(self.name.text().strip(), blocks)
        key = self.editor.commit(save)
        if key:
            choose(self.rule, key)
            self.name.clear()

    def change(self, keys, pos):
        if self.editor.commit(lambda m: m.save_rule(self.rule.currentText(), keys, self.current)):
            self.order.setCurrentRow(pos)
        else:
            self.populate()

    def append_block(self):
        if self.current:
            self.change(self.keys + [self.selected], len(self.keys))

    def duplicate(self):
        i = self.order.currentRow()
        self.change(self.keys[:i+1] + self.keys[i:], i+1)

    def remove(self):
        i = self.order.currentRow()
        self.change(self.keys[:i] + self.keys[i+1:], min(i, len(self.keys)-2))

    def shift(self, delta):
        i = self.order.currentRow()
        self.move_block(i, i + delta)

    def move_block(self, source, dest):
        keys = self.keys.copy()
        keys.insert(dest, keys.pop(source))
        self.change(keys, dest)

    def references(self, source="rule", key=None):
        page = self.editor.references
        self.editor.tabs.setCurrentWidget(page)
        choose(page.focus, source + "/" + (key or self.current or ""))
        if self.current:
            choose(page.left, self.current + "/now")
            history = self.model.rule_history.get(self.current, [])
            if len(history) > 1:
                choose(page.right, self.current + "/" + str(len(history)-2))

    def edit_block(self):
        key = self.selected
        block = self.model.blocks[key]
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('Shared block · ') + block.name)
        dialog.resize(610, 410)
        box = QVBoxLayout(dialog)
        box.addWidget(caption(tr('All uses of this block will change')))
        refs = QPlainTextEdit(readOnly=True)
        refs.setPlainText("\n".join(tr('{0} · position {1}').format(self.model.rules[k]['name'], i)
                                    for k, i in self.model.uses(block=key)) or tr('No uses yet'))
        box.addWidget(refs)
        dialog.title = QLineEdit(block.name)
        dialog.source = combo({"": tr('Regular expression'),
                               **{k: a.code + " · " + a.ru for k, a in self.model.attributes.items()}})
        choose(dialog.source, block.attribute)
        dialog.text = QLineEdit(block.regex)
        dialog.text.setEnabled(not block.attribute)
        dialog.source.currentIndexChanged.connect(lambda: dialog.text.setEnabled(not dialog.source.currentData()))
        for w in (dialog.title, dialog.source, dialog.text):
            box.addWidget(w)
        message = caption("")
        box.addWidget(message)

        def apply():
            attr = dialog.source.currentData()
            updated = self.editor.commit(lambda m: m.save_block(
                Block(dialog.title.text(), attr, "" if attr else dialog.text.text()), key))
            if updated:
                dialog.accept()
            else:
                message.setText(self.editor.notice.text())

        dialog.save = action(tr('Edit shared block'), apply, True)
        row(box, action(tr('Cancel'), dialog.reject), dialog.save)
        dialog.exec()
        dialog.deleteLater()


class References(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        box.addWidget(caption(tr('Where used')))
        self.focus = combo({})
        box.addWidget(self.focus)
        self.links = QListWidget()
        box.addWidget(self.links)
        self.open = action(tr('Go to selected record'), self.visit)
        box.addWidget(self.open)
        box.addWidget(caption(tr('Compare masks · draft generations')))
        self.left, self.right = combo({}), combo({})
        row(box, self.left, self.right)
        self.diff = QPlainTextEdit(readOnly=True)
        box.addWidget(self.diff)
        self.focus.currentIndexChanged.connect(self.populate)
        self.links.itemDoubleClicked.connect(self.visit)
        for box in (self.left, self.right):
            box.currentIndexChanged.connect(self.compare)

    def refresh(self):
        model = self.editor.model
        entries = {"rule/"+k: tr('Mask · ') + v["name"] for k, v in model.rules.items()}
        entries.update({"attr/"+k: tr('Attribute · ') + a.code + " · " + a.ru for k, a in model.attributes.items()})
        entries.update({"block/"+k: tr('Block · ') + self.editor.tags.describe(k) + " · " + k[:8]
                        for k in model.blocks})
        fill(self.focus, entries)
        versions = {}
        self.values = {}
        for key, rule in model.rules.items():
            versions[key+"/now"] = rule["name"] + tr(' · now')
            self.values[key+"/now"] = model.snapshot(key)
            for i, version in enumerate(model.rule_history.get(key, [])):
                uid = key + "/" + str(i)
                versions[uid] = f"{rule['name']} · №{version['generation']}"
                self.values[uid] = version["value"]
        for widget in (self.left, self.right):
            fill(widget, versions)
        self.populate()
        self.compare()

    def compare(self):
        from src.model.tagging import compare
        if self.values:
            a, b = (self.values[w.currentData()] for w in (self.left, self.right))
            self.diff.setPlainText("\n".join(compare(a, b)) or tr('Blocks match'))
        else:
            self.diff.clear()

    def populate(self):
        self.links.clear()
        self.targets = []
        focus = self.focus.currentData()
        m = self.editor.model

        def add(title, *target):
            self.links.addItem(title)
            self.targets.append(target)

        if focus:
            kind, key = focus.split("/")
            if kind == "rule":
                for i, block in enumerate(m.rules[key]["order"], 1):
                    b = m.blocks[block]
                    if b.attribute:
                        a = m.attributes[b.attribute]
                        add(tr('{0} · Attribute · {1} · {2}').format(i, a.code, a.ru), "attr", b.attribute)
                    else:
                        add(tr('{0} · Block · {1} · {2}').format(i, b.name, b.regex), "block", block)
                for obj, label in self.editor.tags.labels.items():
                    entries, owner = m.effective_masks(self.editor.catalog, obj)
                    if any(entry["rule"] == key for entry in entries):
                        add(label + (tr(' · inherited') if obj != owner else tr(' · assigned')), "obj", obj, key)
            else:
                for rule, pos in m.uses(**{"attribute" if kind == "attr" else "block": key}):
                    add(tr('{0} · position {1}').format(m.rules[rule]['name'], pos), "position", rule, pos)
        self.open.setEnabled(bool(self.targets))
        self.links.setCurrentRow(0)

    def visit(self):
        if self.links.currentRow() < 0:
            return
        kind, key, *pos = self.targets[self.links.currentRow()]
        t = self.editor.tags
        if kind == "attr":
            a = self.editor.attributes
            self.editor.tabs.setCurrentWidget(a)
            a.items.setCurrentRow(a.keys.index(key))
            return
        self.editor.tabs.setCurrentWidget(t)
        if kind == "obj":
            choose(t.obj, key)
            choose(t.linked, pos[0])
            t.follow_rule()
        elif kind == "block":
            t.locate(key)
        else:
            choose(t.rule, key)
            t.order.setCurrentRow(pos[0]-1)
