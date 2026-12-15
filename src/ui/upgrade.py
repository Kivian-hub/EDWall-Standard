from PySide6.QtWidgets import QCheckBox, QDialog, QPlainTextEdit, QVBoxLayout

from src.model.upgrade import compare, retire, upgrade
from src.ui.draft import action, caption
from src.ui.standard import combo, fill


def controls(page, box):
    page.update_base = action("Сравнить с новой редакцией основы", lambda: review(page))
    box.addWidget(page.update_base)
    box.addWidget(caption("Собственная библиотека · вывод атрибута из употребления"))
    page.old, page.successor = combo({}), combo({})
    box.addWidget(page.old)
    box.addWidget(page.successor)
    page.retire = action("Рассмотреть отмену или замену", lambda: withdraw(page))
    box.addWidget(page.retire)


def refresh(page):
    m = page.editor.model
    page.update_base.setEnabled(m.basis.get("id") in page.projects)
    own = {k: v.code + " · " + v.ru for k, v in m.attributes.items() if k not in m.layers}
    fill(page.old, own)
    fill(page.successor, {"": "Без замены", **own})
    page.retire.setEnabled(bool(own))


def confirm(page, text, updating=False):
    dialog = QDialog(page)
    dialog.setWindowTitle("Проверка изменений основы")
    dialog.resize(700, 360)
    box = QVBoxLayout(dialog)
    report = QPlainTextEdit(readOnly=True)
    report.setPlainText(text)
    box.addWidget(report)
    keep = QCheckBox("Сохранить отклонения изменённых атрибутов")
    keep.setChecked(True)
    if updating:
        box.addWidget(keep)
        box.addWidget(caption("Без отметки будут сняты отклонения изменённых и отменённых записей. "
                              "Ссылки на заменённый атрибут автоматически не переносятся."))
    box.addWidget(action("Применить в этом проекте", dialog.accept, True))
    box.addWidget(action("Отмена", dialog.reject))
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
            raise ValueError("Обновление отменено.")
        if source != e.store.open(source.id):
            raise ValueError("Основа изменилась. Повторите сравнение.")
        upgrade(model, source, incoming, keep, e.catalog)
    e.commit(apply)
