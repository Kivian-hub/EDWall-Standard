from src.i18n import tr
from PySide6.QtWidgets import QCheckBox, QDialog, QPlainTextEdit, QVBoxLayout

from src.model.upgrade import compare, retire, upgrade
from src.ui.draft import action, caption
from src.ui.standard import combo, fill


def controls(page, box):
    page.update_base = action(tr('Compare with new base revision'), lambda: review(page))
    box.addWidget(page.update_base)
    box.addWidget(caption(tr('Local library · retire attribute')))
    page.old, page.successor = combo({}), combo({})
    box.addWidget(page.old)
    box.addWidget(page.successor)
    page.retire = action(tr('Review retirement or replacement'), lambda: withdraw(page))
    box.addWidget(page.retire)


def refresh(page):
    m = page.editor.model
    page.update_base.setEnabled(m.basis.get("id") in page.projects)
    own = {k: v.code + " · " + v.ru for k, v in m.attributes.items() if k not in m.layers}
    fill(page.old, own)
    fill(page.successor, {"": tr('No replacement'), **own})
    page.retire.setEnabled(bool(own))


def confirm(page, text, updating=False):
    dialog = QDialog(page)
    dialog.setWindowTitle(tr('Review base changes'))
    dialog.resize(700, 360)
    box = QVBoxLayout(dialog)
    report = QPlainTextEdit(readOnly=True)
    report.setPlainText(text)
    box.addWidget(report)
    keep = QCheckBox(tr('Keep deviations for modified attributes'))
    keep.setChecked(True)
    if updating:
        box.addWidget(keep)
        box.addWidget(caption(tr('If unchecked, deviations for modified and retired records will be removed. References to replaced attributes are not transferred automatically.')))
    box.addWidget(action(tr('Apply in this project'), dialog.accept, True))
    box.addWidget(action(tr('Cancel'), dialog.reject))
    if dialog.exec():
        return keep.isChecked()


def withdraw(page):
    if confirm(page, page.old.currentText() + " → " + page.successor.currentText()):
        page.editor.commit(lambda m: retire(m, page.old.currentData(), page.successor.currentData()))


def review(page):
    e = page.editor

    def apply(model):
        source = e.store.open(model.basis["id"])
        incoming = e.store.read_standard(source.id)
        rows = compare(model, source, incoming)
        keep = confirm(page, f"{source.name} · №{source.generation}\n" + "\n".join(rows), True)
        if keep is None:
            raise ValueError(tr('Update cancelled.'))
        if source != e.store.open(source.id):
            raise ValueError(tr('Base changed. Compare again.'))
        upgrade(model, source, incoming, keep, e.catalog)
    e.commit(apply)
