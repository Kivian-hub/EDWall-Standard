"""Desktop stage 21 onward. Synthetic data, native Qt events and separate SQLite reads."""
from pathlib import Path
import tempfile
import sys
import shutil

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.i18n import select_language
select_language("ru")

from src.adapters.projects import ProjectStore
from src.ui.appearance import configure_app
from src.model.profiles import settings
from src.ui.standard import Editor
from tests.integration.standard import choose, read
from src.demo import example


def run():
    app = QApplication([])
    configure_app(app)
    reports = []
    accept = True

    def confirm():
        dialog = app.activeModalWidget()
        if dialog and dialog.windowTitle() == "Последствия изменения":
            reports.append(dialog.report.toPlainText())
            if accept:
                dialog.confirm.click()
            else:
                dialog.reject()

    timer = QTimer()
    timer.timeout.connect(confirm)
    timer.start(10)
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
    for obj, code in ((pump, "UP"), (motor, "EM")):
        choose(t.obj, obj)
        for i in (0, 2, 4):
            choose(t.attr, t.model.blocks[order[i]].attribute)
            t.codes.setText(code if i == 2 else "")
            t.enable.click()
        t.reason.setText("Общая маска")
        t.assign.click()
        assert t.model.nominations[obj]["rule"] == rule, ui.notice.text()
    choose(t.obj, child)
    assert "От " in t.origin.text() and "PUMP" in t.origin.text()
    choose(t.rule, copy)
    t.order.setCurrentRow(0)
    t.down.click()
    t.order.setCurrentRow(5)
    t.delete.click()
    choose(t.source, "")
    t.title.setText("Цифра")
    t.regex.setText("[0-9]")
    t.save_block.click()
    t.insert.click()
    t.reason.setText("Суффикс дочернего класса")
    t.assign.click()
    active = t.model.resolved(ui.catalog)
    assert active[child][2].example == "1140-UP-0010", ui.notice.text()
    assert active[pump][2].example == "1140-UP-001A"
    assert active[motor][2].example == "1140-EM-001A"
    assert free not in active
    choose(t.rule, rule)
    t.reason.setText("Второй формат")
    t.assign.click()
    assert t.linked.count() == 2, ui.notice.text()
    assert not t.assign.isEnabled()
    ui.close()
    ui, t = reopen()
    choose(t.obj, child)
    assert t.linked.count() == 2
    choose(t.linked, rule)
    t.reset.click()
    choose(t.linked, copy)
    t.follow.click()
    assert t.current == copy
    t.reset.click()
    t.follow.click()
    assert t.current == rule and child not in read(store, p.id)["nominations"]
    assert t.model.resolved(ui.catalog)[child] == t.model.resolved(ui.catalog)[pump]
    choose(t.obj, free)
    t.reason.setText("Проверка")
    t.assign.click()
    assert "PUMP" in ui.notice.text() and "блок 1" in ui.notice.text() and "недоступен" in ui.notice.text()
    assert free not in read(store, p.id)["nominations"]
    print("22 OK", flush=True)
    choose(t.obj, pump)
    assert t.sample.text() == "1140-UP-001A" and "UP" in t.expression.text()
    choose(t.obj, motor)
    assert t.sample.text() == "1140-EM-001A" and "EM" in t.expression.text()
    choose(t.obj, pump)
    for value, message in (("1140-UP-001", "Соответствует"), ("1140-UP-001!", "лишний"),
                           ("1140-UP-001А", "кириллица"), ("1140-up-001", "регистр"),
                           ("1140-UP-01", "не хватает"), ("1140-UP-001AA", "лишний")):
        t.trial.setText(value)
        assert message in t.result.text(), t.result.text()
    t.order.setCurrentRow(5)
    t.repeat.click()
    t.trial.setText("1140-UP-001A")
    assert "Неоднозначный" in t.result.text()
    t.delete.click()
    assert t.result.text() == "Соответствует"
    before = ui.project
    t.title.setText("Ошибка")
    t.regex.setText("(a+)+$")
    t.save_block.click()
    app.processEvents()
    assert ui.project == before and "позиции" in ui.notice.text()
    t.regex.clear()
    assert t.result.text() == "Соответствует"
    print("23 OK", flush=True)
    r = ui.references
    t.compare.click()
    assert r.links.count() == 9
    r.open.click()
    assert ui.attributes.key == t.model.blocks[order[0]].attribute
    ui.attributes.where.click()
    assert r.links.count() == 2
    r.links.setCurrentRow(1)
    r.open.click()
    assert t.order.currentRow() == 0
    choose(t.rule, rule)
    t.locate(order[1])
    t.where.click()
    assert r.links.count() == 2
    assert r.links.item(0).text().endswith("2") and r.links.item(1).text().endswith("4")
    r.open.click()
    assert t.order.currentRow() == 1
    t.down.click()
    t.compare.click()
    assert "Перестановка" in r.diff.toPlainText(), r.diff.toPlainText()
    ui.tabs.setCurrentWidget(t)
    t.up.click()

    def edit(text=None, attr=None):
        def submit():
            dialog = app.activeModalWidget()
            if text:
                dialog.text.setText(text)
            if attr:
                choose(dialog.source, attr)
            dialog.save.click()
            dialog.close()
        QTimer.singleShot(0, submit)
        t.edit.click()
        t.compare.click()
        ui.tabs.setCurrentWidget(t)
        return r.diff.toPlainText()

    assert "Regex" in edit(r"\.")
    assert t.sample.text() == "1140.UP.001A"
    edit("-")
    t.locate(order[0])
    assert "Атрибут" in edit(attr=t.model.blocks[order[4]].attribute)
    edit(attr=t.model.blocks[copied[1]].attribute)
    assert t.sample.text() == "1140-UP-001A"
    t.compare.click()
    r.links.setCurrentRow(6)
    r.open.click()
    assert t.obj.currentData() in (pump, motor, child)
    ui.close()
    ui, t = reopen()
    choose(t.rule, rule)
    t.compare.click()
    assert "Атрибут" in ui.references.diff.toPlainText()
    print("24 OK", flush=True)
    ui.close()
    plant = t.model.blocks[order[0]].attribute
    with store.edit_standard(store.open(p.id)) as m:
        stage = m.add_term("stages", "РД")
        mech = m.add_term("disciplines", "Механика")
        src = m.add_term("sources", "План")
        m.assign(plant, stage, mech, src)
        for obj in (pump, motor):
            m.decide("/".join((obj, plant, stage)), "required", "Условное решение")
        m.profiles["SQL"] = settings(mappings={"Attributes/" + plant: "unit_code"})
        m.profiles["Synapse"] = settings(mappings={"Classes/" + motor: "MOTOR_EXT"})

    ui, t = reopen()
    choose(t.obj, pump)
    choose(t.rule, rule)
    t.trial.setText("1140-UP-001A")
    app.processEvents()
    assert ui.grab().save(str(out / "tags.png"))
    a = ui.attributes
    ui.tabs.setCurrentWidget(a)
    a.items.setCurrentRow(a.keys.index(plant))
    a.fields["length"].setText("5")
    a.fields["example"].setText("01140")
    before = read(store, p.id)
    accept = False
    a.save.click()
    assert read(store, p.id) == before and "отменено" in ui.notice.text()
    report = reports[-1]
    assert "Агрегат" not in report
    for text in ("Условная насосная", "РД", "Условное решение", "unit_code", "MOTOR_EXT",
                 "1140-UP-001A    соответствует → отказ", "01140-UP-001A    отказ → соответствует",
                 "1140-EM-001A", "01140-EM-001A", "[0-9]{4}", "[0-9]{5}"):
        assert text in report, (text, report)
    accept = True
    a.save.click()
    assert reports[-1] == report and read(store, p.id)["attributes"][plant]["length"] == "5"
    ui.close()
    ui, t = reopen()
    choose(t.rule, rule)
    for obj, code in ((pump, "UP"), (motor, "EM")):
        choose(t.obj, obj)
        assert t.sample.text() == f"01140-{code}-001A"
    choose(t.attr, plant)
    t.disable.click()
    assert "блок 1" in reports[-1] and "недоступен" in reports[-1]
    try:
        t.model.resolved(ui.catalog)
    except ValueError as exc:
        assert "MOTOR" in str(exc)
    else:
        raise AssertionError("Incomplete draft resolved")
    t.enable.click()
    assert len(t.model.resolved(ui.catalog)) == 3
    ui.close()
    if len(sys.argv) > 1:
        from tests.integration.exe_06 import launch
        binary = out / "Soma"
        shutil.copytree(sys.argv[1], binary)
        local = binary / ".local"
        path = local / "projects" / store.path(p.id).name
        path.parent.mkdir(parents=True)
        shutil.copyfile(store.path(p.id), path)
        (local / "tmp").mkdir()
        for _ in range(2):
            launch(binary / "Soma.exe", "Условная насосная — Soma", local / "tmp")
            assert path.read_bytes() == store.path(p.id).read_bytes()
    print("25 OK", flush=True)


if __name__ == "__main__":
    run()
