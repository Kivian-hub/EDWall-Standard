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


def station(store, profiles=True, *, flow_name="pump_flow", pump_name="T-PUMP"):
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
            m.profiles["Synapse"] = settings({"Attributes/" + flow: flow_name,
                                              "Classes/" + pump: pump_name}, "ECMAScript", 2048)
    return store.open(p.id)


def publish(store, p):
    for state in ("review", "approved", "published"):
        p = transition(store, p, state, "Учебный автор", "Проверка")
    return p


def sample_plant(store):
    """Create a rich synthetic engineering standard (R1 + R2) for demos and onboarding."""
    p = store.create("North Sea Separator Unit", "DEMO-01", "Synthetic offshore processing unit standard")
    with store.edit_classes(p) as w:
        unit = w.create("tag", "UNIT", "Process Unit").id
        rotating = w.create("tag", "ROT", "Rotating Equipment", unit).id
        pump = w.create("tag", "PUMP", "Centrifugal Pump", rotating).id
        motor = w.create("tag", "MOTOR", "Electric Motor", rotating).id
        compressor = w.create("tag", "COMP", "Gas Compressor", rotating).id
        static = w.create("tag", "STAT", "Static Equipment", unit).id
        vessel = w.create("tag", "VES", "Pressure Vessel", static).id
        exchanger = w.create("tag", "HX", "Heat Exchanger", static).id
        separator = w.create("tag", "SEP", "Three-Phase Separator", static).id
        inst = w.create("tag", "INST", "Instrumentation", unit).id
        pt = w.create("tag", "PT", "Pressure Transmitter", inst).id
        fm = w.create("tag", "FM", "Flow Meter", inst).id
        cv = w.create("tag", "CV", "Control Valve", inst).id

        eq_pump = w.create("equipment", "PUMP-ASSY", "Pump Assembly").id
        eq_motor = w.create("equipment", "MTR-UNIT", "Motor Unit").id
        eq_vessel = w.create("equipment", "VES-SHELL", "Vessel Shell").id
        eq_cv = w.create("equipment", "CV-BODY", "Control Valve Body").id

        doc_ds = w.create("document", "DS", "Equipment Datasheet").id
        doc_pid = w.create("document", "PID", "P&ID Diagram").id
        doc_ga = w.create("document", "GA", "General Arrangement Drawing").id
        doc_om = w.create("document", "OM", "Operating Manual").id

        w.connect(pump, eq_pump)
        w.connect(motor, eq_motor)
        w.connect(vessel, eq_vessel)
        w.connect(cv, eq_cv)

    catalog = store.read_classes(p.id)
    base = Standard()
    flow = base.save_attribute(Attribute(
        "FLOW", "Design flow rate", "Rated volumetric flow rate at operating conditions",
        en="Design flow rate", english="Rated volumetric flow rate at operating conditions",
        kind="decimal", quantity="Расход", unit="м³/ч", low="0", high="2500.00", example="420.50",
    ))
    pressure = base.save_attribute(Attribute(
        "DES_P", "Design pressure", "Maximum allowable working pressure",
        en="Design pressure", english="Maximum allowable working pressure",
        kind="decimal", quantity="Давление", unit="МПа", low="0", high="25.00", example="4.50",
    ))
    temp = base.save_attribute(Attribute(
        "DES_T", "Design temperature", "Maximum continuous operating temperature",
        en="Design temperature", english="Maximum continuous operating temperature",
        kind="decimal", quantity="Температура", unit="°C", low="-40", high="450", example="85",
    ))
    with store.edit_standard(store.open(p.id)) as m:
        m.inherit(SimpleNamespace(id="demo-base", generation=1, name="Corporate Base RDL"), base)
        m.basis["propagate"] = True
        m.override(
            flow, "project",
            replace(m.attributes[flow], high="1200.00", example="350.00"),
            "Separator train limit", "Lead Engineer",
        )
        plant_code = m.save_attribute(Attribute(
            "UNIT", "Unit code", "Four-digit process area code",
            en="Unit code", kind="asciiDigits", length="4", example="2100",
        ))
        tag_type = m.save_attribute(Attribute(
            "TYPE", "Tag type code", "Short equipment type identifier",
            en="Tag type code", kind="fixedByClass",
        ))
        seq = m.save_attribute(Attribute(
            "SEQ", "Sequence number", "Three-digit unique sequence per area",
            en="Sequence number", kind="asciiDigits", length="3", example="001",
        ))
        power = m.save_attribute(Attribute(
            "POWER", "Rated power", "Shaft or electrical rated power",
            en="Rated power", kind="decimal", quantity="Project · Power", unit="kW",
            low="0", high="5000", example="185",
        ))
        diameter = m.save_attribute(Attribute(
            "NOM_D", "Nominal diameter", "Nominal vessel or nozzle diameter",
            en="Nominal diameter", kind="decimal", quantity="Длина", unit="мм",
            low="15", high="6000", example="1800",
        ))
        fluid = m.save_attribute(Attribute(
            "FLUID", "Fluid service", "Primary process medium classification",
            en="Fluid service", kind="list",
            values={"CRU": "Crude oil", "GAS": "Natural gas", "PW": "Produced water", "CHM": "Chemical"},
            example="CRU",
        ))
        material = m.save_attribute(Attribute(
            "MAT", "Body material", "Pressure-retaining material grade",
            en="Body material", kind="list",
            values={"CS": "Carbon steel", "SS316": "Stainless steel 316", "DUP": "Duplex 2205"},
            example="DUP",
        ))
        vendor = m.save_attribute(Attribute(
            "MFG", "Manufacturer", "Approved equipment supplier name",
            en="Manufacturer", kind="text", length="80",
        ))

        dash = m.save_block(Block("Dash", regex="-"))
        b_unit = m.save_block(Block("Unit", plant_code))
        b_type = m.save_block(Block("Type", tag_type))
        b_seq = m.save_block(Block("Sequence", seq))
        b_sfx = m.save_block(Block("Train suffix", regex="[A-Z]?"))
        rule = m.save_rule("Plant equipment tag", [b_unit, dash, b_type, dash, b_seq, b_sfx])

        for cls_id, code in (
            (pump, "P"), (motor, "EM"), (compressor, "K"),
            (vessel, "V"), (exchanger, "E"), (separator, "SEP"),
            (pt, "PT"), (fm, "FT"), (cv, "FV"),
        ):
            m.bind(cls_id, plant_code, [])
            m.bind(cls_id, tag_type, [code])
            m.bind(cls_id, seq, [])
            m.nominate(catalog, cls_id, rule, "Standard plant tag mask")

        disc_mech = m.add_term("disciplines", "Mechanical")
        disc_proc = m.add_term("disciplines", "Process")
        disc_inst = m.add_term("disciplines", "Instrumentation")
        src_ds = m.add_term("sources", "Datasheet")
        src_vnd = m.add_term("sources", "Vendor")
        st_feed = m.add_term("stages", "FEED")
        st_dd = m.add_term("stages", "Detailed Design")
        st_ho = m.add_term("stages", "Handover")

        for st in (st_feed, st_dd, st_ho):
            for attr_id, disc, src in (
                (flow, disc_proc, src_ds),
                (pressure, disc_proc, src_ds),
                (temp, disc_proc, src_ds),
                (fluid, disc_proc, src_ds),
                (power, disc_mech, src_vnd),
                (diameter, disc_mech, src_ds),
                (material, disc_mech, src_vnd),
                (vendor, disc_mech, src_vnd),
            ):
                m.assign(attr_id, st, disc, src)

        for attr_id, feed_state, dd_state, ho_state in (
            (flow, "required", "required", "required"),
            (pressure, "required", "required", "required"),
            (temp, "optional", "required", "required"),
            (fluid, "required", "required", "required"),
            (power, "optional", "required", "required"),
            (material, "optional", "required", "required"),
            (vendor, "notApplicable", "optional", "required"),
        ):
            for st, state in ((st_feed, feed_state), (st_dd, dd_state), (st_ho, ho_state)):
                m.decide("/".join((pump, attr_id, st)), state, "Rotating standard baseline", author="Lead Engineer")

        for cls_id in (vessel, exchanger, separator):
            m.decide("/".join((cls_id, pressure, st_feed)), "required", "Pressure code basis", author="Lead Engineer")
            m.decide("/".join((cls_id, diameter, st_dd)), "required", "Nozzle sizing", author="Lead Engineer")
            m.decide("/".join((cls_id, material, st_dd)), "required", "Corrosion study", author="Lead Engineer")
            m.decide("/".join((cls_id, fluid, st_feed)), "undetermined", "Confirm process fluid", author="Lead Engineer")

        for cls_id in (pt, fm, cv):
            m.decide("/".join((cls_id, pressure, st_dd)), "required", "Instrument range", author="Lead Engineer")
            m.decide("/".join((cls_id, vendor, st_ho)), "required", "Spare parts record", author="Lead Engineer")

        m.require_document(pump, doc_ds, st_feed, disc_mech, "Process datasheet")
        m.require_document(pump, doc_ga, st_dd, disc_mech, "Vendor GA drawing")
        m.require_document(pump, doc_om, st_ho, disc_mech, "Operations manual")
        m.require_document(separator, doc_pid, st_feed, disc_proc, "Separator P&ID")
        m.require_document(cv, doc_ds, st_dd, disc_inst, "Control valve sizing sheet")

        m.profiles["SQL"] = settings({
            "Attributes/" + flow: "SQL_design_flow",
            "Attributes/" + pressure: "SQL_design_pressure",
        })
        m.profiles["Synapse"] = settings({
            "Attributes/" + flow: "design_flow",
            "Attributes/" + pressure: "design_pressure",
            "Classes/" + pump: "T-PUMP",
            "Classes/" + separator: "T-SEP",
        }, "ECMAScript", 2048)

    p = store.open(p.id)
    for state in ("review", "approved", "published"):
        p = transition(store, p, state, "Lead Engineer", "Initial baseline R1")

    with store.edit_standard(p) as m:
        m.decide("/".join((pump, temp, st_feed)), "required", "Required for seal selection", author="Lead Engineer")
        m.decide("/".join((separator, fluid, st_feed)), "required", "Confirmed sour service", author="Lead Engineer")
    p = store.open(p.id)
    for state in ("review", "approved", "published"):
        p = transition(store, p, state, "Lead Engineer", "Updated FEED requirements R2")
    return p
