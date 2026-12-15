"""Desktop stage 21 onward. Synthetic data, native Qt events and separate SQLite reads."""
from pathlib import Path
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.adapters.projects import ProjectStore
from src.ui.appearance import configure_app
from src.ui.standard import Editor
from tests.integration.standard import choose, read
from tests.unit.test_tagging import example


def run():
    app = QApplication([])
    configure_app(app)
    root = Path(__file__).resolve().parents[2] / ".local/qa"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print(out, flush=True)
    store = ProjectStore(out)
    p = store.create("Условная насосная")
    with store.edit_classes(p) as writer:
        pump = writer.create("tag", "PUMP", "Насос").id
        motor = writer.create("tag", "MOTOR", "Электродвигатель").id
        child = writer.create("tag", "PUMP-2", "Насос 2", pump).id
        free = writer.create("equipment", "PUMP", "Агрегат").id
    with store.edit_standard(store.open(p.id)) as model:
        _, order = example(model)
        model.rules.clear()
        model.blocks.pop(order[-1])
        model.blocks.pop(order[1])

    def reopen():
        editor = Editor(store, store.open(p.id))
        editor.setAttribute(Qt.WA_DontShowOnScreen)
        editor.tabs.setCurrentWidget(editor.tags)
        editor.show()
        app.processEvents()
        return editor, editor.tags

    ui, t = reopen()
    t.locate(order[0])
    t.name.setText("Оборудование установки")
    t.create.click()
    rule = t.current
    assert rule, ui.notice.text()
    for i in (2, 4):
        t.dash.click()
        t.locate(order[i])
        t.insert.click()
    t.title.setText("Суффикс")
    choose(t.source, "")
    t.regex.setText("[A-Z]?")
    t.save_block.click()
    t.insert.click()
    order[1] = order[3] = t.keys[1]
    order[-1] = t.selected
    assert t.keys == order and len(t.model.blocks) == 5
    t.repeat.click()
    assert len(t.keys) == 7
    t.delete.click()
    assert t.keys == order
    app.processEvents()
    w = t.order
    origin, dest = (w.visualItemRect(w.item(n)).center() for n in (0, 1))
    QTest.mousePress(w.viewport(), Qt.LeftButton, pos=origin)
    QTest.mouseMove(w.viewport(), dest)
    QTest.mouseRelease(w.viewport(), Qt.LeftButton, pos=dest)
    assert t.keys[:2] == order[1::-1], t.keys
    t.up.click()
    assert t.keys == order
    t.name.setText("Независимая копия")
    t.copy.click()
    copy = t.current
    assert set(t.keys).isdisjoint(order)
    w.setCurrentRow(0)
    t.down.click()
    copied = t.keys.copy()
    assert copied[0] == copied[3]
    ui.close()
    body = read(store, p.id)
    assert body["rules"][rule]["order"] == order and body["rules"][copy]["order"] == copied
    ui, t = reopen()
    choose(t.rule, copy)
    assert t.keys == copied
    choose(t.rule, rule)
    assert t.keys == order
    print("21 OK", flush=True)
    ui.close()


if __name__ == "__main__":
    run()
