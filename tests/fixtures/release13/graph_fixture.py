"""Build the deterministic ST-02 graph fixture without touching a project store."""
import json
from pathlib import Path

from src.model.classes import ClassCatalog, ClassRecord, Installation, Origin
from src.model.standard import Attribute, Standard
from src.model.tagging import Block
from src.model.graph import project
from src.model.units import UnitRegistry, QuantityKind, Unit, PropertyUnitSpec

ROOT = Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def build_graph_inputs():
    data = load("graph_project.json")
    model = Standard()
    model.basis = data["basis"]
    model.attributes = {key: Attribute(**value) for key, value in data["attributes"].items()}
    model.layers = data["layers"]
    model.definitions = data["definitions"]
    model.stages = data["stages"]
    model.disciplines = data["disciplines"]
    model.sources = data["sources"]
    model.assignments = data["assignments"]
    model.requirements = data["requirements"]
    model.documents = data["documents"]
    model.blocks = {key: Block(**value) for key, value in data["blocks"].items()}
    model.rules = data["rules"]
    model.bindings = data["bindings"]
    model.nominations = data["nominations"]
    model.profiles = data["profiles"]
    model.successors = data.get("successors", {})
    classes = tuple(
        ClassRecord(c["id"], c["role"], c["code"], c["name"],
                    Origin(c["source"], c["version"], c["record"]))
        for c in data["classes"])
    installations = tuple(
        Installation(i["id"], i["tag"], i["equipment"],
                     Origin(i["source"], i["version"], i["record"]))
        for i in data["installations"])
    parents = tuple(tuple(pair) for pair in data["parents"])
    catalog = ClassCatalog(classes, installations, parents)
    return data, model, catalog


def projected():
    data, model, catalog = build_graph_inputs()
    return project(model, catalog, project=data["id"], revision=data["revision"],
                   checksum=data["checksum"], state=data["state"])


def unit_fixture():
    """Controlled dictionaries used by conversion and round-trip fixtures."""
    registry = UnitRegistry("1")
    registry.add_kind(QuantityKind(
        id="Q-FLOW", code="FLOW", name_en="Volume flow", name_ru="Объёмный расход",
        dimension="L^3 T^-1", base_unit_id="U-M3H", semantic="flow"))
    registry.add_kind(QuantityKind(
        id="Q-TABS", code="TEMP_ABS", name_en="Absolute temperature", name_ru="Абсолютная температура",
        dimension="Theta", base_unit_id="U-K-ABS", semantic="absolute_temperature"))
    registry.add_kind(QuantityKind(
        id="Q-TDIFF", code="TEMP_DIFF", name_en="Temperature difference", name_ru="Разность температур",
        dimension="Theta", base_unit_id="U-K-DIFF", semantic="temperature_difference"))
    registry.add_kind(QuantityKind(
        id="Q-ENERGY", code="ENERGY", name_en="Energy", name_ru="Энергия",
        dimension="M L^2 T^-2", base_unit_id="U-J", semantic="energy"))
    registry.add_kind(QuantityKind(
        id="Q-TORQUE", code="TORQUE", name_en="Torque", name_ru="Момент силы",
        dimension="M L^2 T^-2", base_unit_id="U-J", semantic="torque"))
    units = [
        Unit("U-M3H", "M3H", "м³/ч", "Cubic metre per hour", "Кубометр в час",
             "Q-FLOW", "L^3 T^-1", "1", "0"),
        Unit("U-LS", "LS", "л/с", "Litre per second", "Литр в секунду",
             "Q-FLOW", "L^3 T^-1", "18/5", "0"),
        Unit("U-M3S", "M3S", "м³/с", "Cubic metre per second", "Кубометр в секунду",
             "Q-FLOW", "L^3 T^-1", "3600", "0"),
        Unit("U-C-ABS", "C_ABS", "°C", "Degree Celsius (absolute)", "Градус Цельсия (абсолютная)",
             "Q-TABS", "Theta", "1", "273.15"),
        Unit("U-K-ABS", "K_ABS", "K", "Kelvin (absolute)", "Кельвин (абсолютная)",
             "Q-TABS", "Theta", "1", "0"),
        Unit("U-C-DIFF", "C_DIFF", "°C", "Degree Celsius (difference)", "Градус Цельсия (разность)",
             "Q-TDIFF", "Theta", "1", "0"),
        Unit("U-K-DIFF", "K_DIFF", "K", "Kelvin (difference)", "Кельвин (разность)",
             "Q-TDIFF", "Theta", "1", "0"),
        Unit("U-J", "J", "Дж", "Joule", "Джоуль",
             "Q-ENERGY", "M L^2 T^-2", "1", "0"),
        Unit("U-KWH", "KWH", "кВт·ч", "Kilowatt hour", "Киловатт-час",
             "Q-ENERGY", "M L^2 T^-2", "3600000", "0"),
    ]
    for unit in units:
        registry.add_unit(unit)
    registry.add_alias("AL-M3H", "m3/h", "U-M3H", "global")
    registry.add_alias("AL-LS", "L/s", "U-LS", "global")
    registry.add_alias("AL-CABS", "degC", "U-C-ABS", "global")
    registry.add_alias("AL-001", "01", "U-M3H", "global")
    registry.add_property(PropertyUnitSpec(
        id="P-FLOW", attribute_code="FLOW", quantity_kind_id="Q-FLOW",
        allowed_units=("U-M3H", "U-LS", "U-M3S"), preferred_unit_id="U-M3H",
        minimum="0", maximum="120", precision=2, rounding="half_up",
        conversion_version="1"))
    registry.add_property(PropertyUnitSpec(
        id="P-TABS", attribute_code="TEMP", quantity_kind_id="Q-TABS",
        allowed_units=("U-C-ABS", "U-K-ABS"), preferred_unit_id="U-C-ABS",
        minimum="-50", maximum="150", precision=1, rounding="half_even",
        conversion_version="1"))
    registry.add_property(PropertyUnitSpec(
        id="P-TDIFF", attribute_code="DELTA_T", quantity_kind_id="Q-TDIFF",
        allowed_units=("U-C-DIFF", "U-K-DIFF"), preferred_unit_id="U-C-DIFF",
        conversion_version="1"))
    registry.add_property(PropertyUnitSpec(
        id="P-TORQUE", attribute_code="TORQUE", quantity_kind_id="Q-TORQUE",
        allowed_units=("U-J", "U-KWH"), preferred_unit_id="U-J",
        conversion_version="1", exception_reason="Synthetic legacy dimension-only report"))
    return registry
