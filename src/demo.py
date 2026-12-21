"""Synthetic demonstration station shipped with the launcher, built through the public store."""
from dataclasses import replace
from types import SimpleNamespace

from src.adapters.revisions import transition
from src.model.profiles import settings
from src.model.standard import Attribute, Standard
from src.model.tagging import Block


def example(m):
    plant = m.save_attribute(Attribute("UNIT", "Установка", "Код", kind="asciiDigits",
                                       length="4", example="1140"))
    kind = m.save_attribute(Attribute("TYPE", "Тип", "Код", kind="fixedByClass"))
    seq = m.save_attribute(Attribute("SEQ", "Номер", "Номер", kind="asciiDigits",
                                     length="3", example="001"))
    dash = m.save_block(Block("Дефис", regex="-"))
    order = [m.save_block(Block("Установка", plant)), dash, m.save_block(Block("Тип", kind)),
             dash, m.save_block(Block("Номер", seq)), m.save_block(Block("Суффикс", regex="[A-Z]?"))]
    return m.save_rule("Оборудование установки", order), order


def setup_model(m, pump, motor):
    rule, order = example(m)
    for obj, code in ((pump, "UP"), (motor, "EM")):
        for i in (0, 2, 4):
            m.bind(obj, m.blocks[order[i]].attribute, [code] if i == 2 else [])
    return rule, order


def station(store, profiles=True):
    p = store.create("Условная станция", "001")
    with store.edit_classes(p) as w:
        pump = w.create("tag", "PUMP", "Насос").id
        motor = w.create("tag", "MOTOR", "Двигатель").id
        free = w.create("equipment", "PUMP", "Агрегат").id
        doc = w.create("document", "DOC", "Паспорт насоса").id
        child = w.create("tag", "CHILD", "Насос 2", pump).id
        w.connect(pump, free)
    catalog = store.read_classes(p.id)
    base = Standard()
    flow = base.save_attribute(Attribute("FLOW", "Расход", 'Расход, "А"\nм³/ч',
                                         en="Flow", kind="decimal", quantity="Расход",
                                         unit="м³/ч", low="0", high="120.00"))
    with store.edit_standard(store.open(p.id)) as m:
        m.inherit(SimpleNamespace(id="demo", generation=1, name="Условная основа"), base)
        m.override(flow, "project", replace(m.attributes[flow], high="100.00"), "Предел насоса", "Учебный автор")
        rule, order = setup_model(m, pump, motor)
        for obj in (pump, motor):
            m.nominate(catalog, obj, rule, "Общая маска")
        ref = m.save_attribute(Attribute("REF", "=Код", "Список", kind="list",
                                         values={"001": " Образец "}))
        mech = m.add_term("disciplines", "Механика")
        src = m.add_term("sources", "Опросный лист")
        for title, state in (("FEED", "optional"), ("РД", "required")):
            stage = m.add_term("stages", title)
            m.assign(flow, stage, mech, src)
            m.decide("/".join((pump, flow, stage)), state, "Условие проекта", author="Учебный автор")
        m.decide("/".join((free, ref, stage)), "undetermined", "Уточнить")
        delivery = m.add_term("stages", "Поставка")
        m.require_document(pump, doc, delivery, mech, "Поставка с паспортом")
        if profiles:
            m.profiles["SQL"] = settings({"Attributes/" + flow: "SQL_flow"})
            m.profiles["Synapse"] = settings({"Attributes/" + flow: "Synapse_flow",
                                              "Classes/" + pump: "Synapse-T-PUMP"}, "ECMAScript", 2048)
    return store.open(p.id)


def publish(store, p):
    for state in ("review", "approved", "published"):
        p = transition(store, p, state, "Учебный автор", "Проверка")
    return p
