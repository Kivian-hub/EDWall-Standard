"""Synthetic project created through the same store as Desktop."""
from dataclasses import replace
from types import SimpleNamespace

from src.model.standard import Attribute, Standard
from src.model.profiles import settings
from tests.unit.test_tagging import setup_model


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
