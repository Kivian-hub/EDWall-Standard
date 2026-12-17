"""Exercise Qt against isolated project files, then check SQLite independently."""
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QPushButton

from src.i18n import select_language
select_language("ru")

from src.adapters.projects import ProjectStore
from src.ui.appearance import configure_app
from src.ui.standard import Editor
from src.ui.draft import Draft
from src.adapters.projects import ProjectError


def read(store, key):
    with closing(sqlite3.connect(store.path(key).as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return json.loads(db.execute("SELECT body FROM standard").fetchone()[0])


def choose(box, key):
    index = box.findData(key)
    assert index >= 0, key
    box.setCurrentIndex(index)


def run():
    app = QApplication([])
    configure_app(app)
    root = Path(__file__).resolve().parents[2] / ".local/qa"
    root.mkdir(exist_ok=True, parents=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print(out, flush=True)
    store = ProjectStore(out)
    base = store.create("Условная основа")
    ui = Editor(store, base)
    ui.setAttribute(Qt.WA_DontShowOnScreen)
    ui.show()
    app.processEvents()
    a = ui.attributes

    def attribute(code, name, kind, **fields):
        a.new.click()
        choose(a.kind, kind)
        for k, v in dict(code=code, ru=name, definition="Определение " + name, **fields).items():
            a.fields[k].setText(v)

    attribute("FLOW", "Расход", "decimal", low="0", high="150", en="Flow", english="Volume per hour")
    a.save.click()
    assert a.key, ui.notice.text()
    flow = a.key
    before = ui.project
    a.fields["low"].setText("151")
    a.save.click()
    assert "Минимум" in ui.notice.text()
    a.fields["low"].setText("0")
    choose(a.unit, "Па")
    a.save.click()
    assert "несовместима" in ui.notice.text() and store.open(base.id) == before
    attribute("SEQ", "Номер", "asciiDigits", example="001", length="3")
    a.save.click()
    seq = a.key
    attribute("D", "Исполнение", "list", example="003")
    a.values.setPlainText("001 = Основное\n002 = Резервное")
    a.save.click()
    assert "отсутствует" in ui.notice.text()
    a.fields["example"].setText("001")
    a.save.click()
    design = a.key
    assert design, ui.notice.text()
    ui.close()
    raw = read(store, base.id)["attributes"]
    assert raw[flow]["high"] == "150" and raw[flow]["unit"] == "м³/ч"
    assert raw[seq]["example"] == "001" and raw[seq]["kind"] == "asciiDigits"
    assert raw[design]["values"] == {"001": "Основное", "002": "Резервное"}
    ui = Editor(store, store.open(base.id))
    ui.setAttribute(Qt.WA_DontShowOnScreen)
    ui.show()
    a = ui.attributes
    a.items.setCurrentRow(a.keys.index(flow))
    assert a.fields["english"].text() == "Volume per hour"
    assert a.fields["definition"].text() == "Определение Расход"
    assert ui.grab().save(str(out / "attributes.png"))
    ui.close()
    print("12 OK")

    def editor(p):
        ui = Editor(store, store.open(p.id))
        ui.setAttribute(Qt.WA_DontShowOnScreen)
        ui.show()
        app.processEvents()
        return ui

    first, second = store.create("Условный А"), store.create("Условный Б")
    for p in (first, second):
        ui = editor(p)
        i = ui.inheritance
        ui.tabs.setCurrentWidget(i)
        choose(i.source, base.id)
        i.attach.click()
        assert flow in ui.model.layers, ui.notice.text()
        ui.close()
    original = read(store, first.id)
    ui = editor(second)
    a = ui.attributes
    a.items.setCurrentRow(a.keys.index(flow))
    choose(a.level, "customer")
    a.fields["high"].setText("120")
    a.save.click()
    assert "основание" in ui.notice.text()
    a.reason.setText("Предел заказчика")
    a.save.click()
    choose(a.level, "project")
    a.fields["high"].setText("100")
    a.reason.setText("Лимит линии")
    a.save.click()
    ui.close()
    ui = editor(second)
    i = ui.inheritance
    ui.tabs.setCurrentWidget(i)
    choose(i.attr, flow)
    assert all(x in i.chain.toPlainText() for x in ("150", "120", "100", "Лимит линии"))
    for level, expected in (("project", "120"), ("customer", "150")):
        choose(i.layer, level)
        i.reset.click()
        assert read(store, second.id)["attributes"][flow]["high"] == expected
    assert read(store, first.id) == original == read(store, second.id)
    ui.close()

    print("13 OK")

    ui = editor(first)
    s = ui.schedule
    ui.tabs.setCurrentWidget(s)

    def add(group, name):
        s.inputs[group].setText(name)
        s.add[group].click()
        assert s.options[group].currentText() == name, ui.notice.text()
        return s.options[group].currentData()

    feed, rd, supply = (add("stages", x) for x in ("FEED", "РД", "Поставка"))
    choose(s.attr, flow)
    for stage, discipline, source in ((feed, "Технология", "Расчёт"), (rd, "Механика", "Паспорт")):
        choose(s.options["stages"], stage)
        add("disciplines", discipline)
        add("sources", source)
        s.save.click()
    s.remove.click()
    assert "FLOW" in ui.notice.text() and "РД" in ui.notice.text()
    ui.close()
    ui = editor(first)
    assert ui.schedule.rows.count() == 2
    data = read(store, first.id)
    assert len(data["stages"]) == 3
    for stage, expected in ((feed, ("Технология", "Расчёт")), (rd, ("Механика", "Паспорт"))):
        row = data["assignments"][flow + "/" + stage]
        assert (data["disciplines"][row["discipline"]], data["sources"][row["source"]]) == expected
    ui.close()

    print("14 OK")

    with store.edit_classes(store.open(first.id)) as writer:
        pump = writer.create("tag", "P", "Насос").id
        motor = writer.create("tag", "M", "Двигатель").id
        tank = writer.create("tag", "T", "Резервуар").id
    ui = editor(first)
    mat = ui.matrix
    ui.tabs.setCurrentWidget(mat)

    def select(obj, stage, attr=flow):
        choose(mat.stage, stage)
        mat.table.setCurrentCell(list(mat.rows).index(obj), list(mat.columns).index(attr))

    cases = [(pump, feed, "optional"), (pump, rd, "required"),
             (motor, rd, "notApplicable"), (tank, rd, "undetermined")]
    select(pump, supply)
    mat.reason.setText("Нет назначения")
    mat.save.click()
    assert "дисциплину" in ui.notice.text()
    for obj, stage, state in cases:
        select(obj, stage)
        choose(mat.state, state)
        mat.reason.setText("Решение " + state)
        mat.save.click()
    ui.close()
    ui = editor(first)
    mat = ui.matrix
    ui.tabs.setCurrentWidget(mat)
    rules = read(store, first.id)["requirements"]
    assert len(rules) == 4
    for obj, stage, state in cases:
        select(obj, stage)
        assert "Проект · Решение " + state in mat.info.text()
        assert rules["/".join((obj, flow, stage))]["state"] == state
    ui.close()

    print("15 OK")

    ui = editor(first)
    mat = ui.matrix
    ui.tabs.setCurrentWidget(mat)

    def bulk(confirm, replace=False):
        select(pump, feed)
        mat.table.item(list(mat.rows).index(motor), list(mat.columns).index(flow)).setSelected(True)
        choose(mat.state, "required")
        mat.reason.setText("Испытание группы")
        mat.replace.setChecked(replace)
        report = []

        def inspect():
            dialog = app.activeModalWidget()
            report.append(dialog.findChild(QPlainTextEdit).toPlainText())
            label = "Подтвердить" if confirm else "Отмена"
            next(b for b in dialog.findChildren(QPushButton) if b.text() == label).click()
        QTimer.singleShot(0, inspect)
        mat.preview.click()
        assert len(report[0].splitlines()) == (1 if replace else 2), report
        assert "Насос" in report[0] and ("Двигатель" in report[0]) != replace
        assert ("без изменений" in report[0]) != replace

    before = read(store, first.id)
    bulk(False)
    assert read(store, first.id) == before
    bulk(True)
    key = "/".join((motor, flow, feed))
    before["requirements"][key] = dict(local=False, reason="Испытание группы", state="required")
    assert read(store, first.id) == before
    bulk(True, True)
    before["requirements"]["/".join((pump, flow, feed))] = before["requirements"][key]
    ui.close()
    assert read(store, first.id) == before

    print("16 OK")

    with store.edit_classes(store.open(first.id)) as writer:
        passport = writer.create("document", "PASS", "Паспорт насоса").id
        equipment = writer.create("equipment", "P", "Агрегат").id
    ui = editor(first)
    d = ui.documents
    ui.tabs.setCurrentWidget(d)
    choose(d.obj, pump)
    choose(d.doc, passport)
    choose(d.stage, supply)
    d.reason.setText("Условия поставки")
    d.save.click()
    assert d.rows.count() == 1, ui.notice.text()
    current = store.open(first.id)
    assert d.doc.findData(equipment) == -1
    try:
        with store.edit_standard(current) as model:
            model.require_document(pump, equipment, supply, d.discipline.currentData(), "Ошибка роли")
    except ProjectError as exc:
        assert "класс документа" in str(exc)
    else:
        raise AssertionError("Accepted equipment as document")
    ui.close()
    assert store.open(first.id) == current
    assert list(read(store, first.id)["documents"]) == ["/".join((pump, passport, supply))]
    draft = Draft(store, current)
    draft.setAttribute(Qt.WA_DontShowOnScreen)
    draft.show()
    for key in (pump, passport):
        draft.reload(key)
        observed = []

        def verify():
            dialog = app.activeModalWidget()
            rows = dialog.documents.rows
            if rows.count():
                observed.extend([dialog.documents.focus.currentData(), rows.item(0).text()])
            dialog.close()
        QTimer.singleShot(0, verify)
        draft.docs.click()
        assert observed[0] == key
        assert all(x in observed[1] for x in ("Насос", "Паспорт насоса", "Поставка", "Условия поставки"))
    draft.close()

    print("17 OK")


if __name__ == "__main__":
    run()
