"""ST-03 migration of legacy ``Attribute.unit``/``Attribute.quantity`` strings to stable unit IDs.

The migration never changes the model: legacy strings stay the stored source of truth and
the registry is a derived, deterministic layer. Re-running on the same or a later revision
reuses identifiers, so references stay stable across revisions.
"""
import hashlib
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from src.model.standard import UNITS
from src.model.units import (
    PropertyUnitSpec, QuantityKind, Unit, UnitError, UnitRegistry,
)

# Quantity -> (kind id, code, EN, dimension, semantic, base symbol,
#              [(unit id, code, symbol, EN, RU, scale, offset)])
_CATALOGUE = {
    "Расход": ("Q-FLOW", "FLOW", "Volume flow", "L^3 T^-1", "flow", "м³/ч", [
        ("U-M3H", "M3H", "м³/ч", "Cubic metre per hour", "Кубометр в час", "1", "0"),
        ("U-LS", "LS", "л/с", "Litre per second", "Литр в секунду", "18/5", "0")]),
    "Давление": ("Q-PRESSURE", "PRESSURE", "Pressure", "M L^-1 T^-2", "pressure", "Па", [
        ("U-PA", "PA", "Па", "Pascal", "Паскаль", "1", "0"),
        ("U-KPA", "KPA", "кПа", "Kilopascal", "Килопаскаль", "1000", "0"),
        ("U-MPA", "MPA", "МПа", "Megapascal", "Мегапаскаль", "1000000", "0")]),
    "Длина": ("Q-LENGTH", "LENGTH", "Length", "L", "length", "м", [
        ("U-M", "M", "м", "Metre", "Метр", "1", "0"),
        ("U-MM", "MM", "мм", "Millimetre", "Миллиметр", "1/1000", "0")]),
    "Масса": ("Q-MASS", "MASS", "Mass", "M", "mass", "кг", [
        ("U-KG", "KG", "кг", "Kilogram", "Килограмм", "1", "0"),
        ("U-T", "T", "т", "Tonne", "Тонна", "1000", "0")]),
    "Температура": ("Q-TEMP-ABS", "TEMP_ABS", "Absolute temperature", "Theta",
                    "absolute_temperature", "K", [
        ("U-K-ABS", "K_ABS", "K", "Kelvin (absolute)", "Кельвин (абсолютная)", "1", "0"),
        ("U-C-ABS", "C_ABS", "°C", "Degree Celsius (absolute)",
         "Градус Цельсия (абсолютная)", "1", "273.15")]),
}
_RU_NAMES = {"Q-FLOW": "Объёмный расход", "Q-PRESSURE": "Давление", "Q-LENGTH": "Длина",
             "Q-MASS": "Масса", "Q-TEMP-ABS": "Абсолютная температура"}


def _digest(*parts):
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:10]


def canonical_decimal(text):
    """Canonical decimal text for a legacy number (comma accepted, no exponent)."""
    raw = str(text).strip().replace(",", ".")
    if len(raw) > 256:
        raise UnitError("INVALID_VALUE", repr(text))
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise UnitError("INVALID_VALUE", repr(text)) from None
    if not value.is_finite() or abs(value.as_tuple().exponent) > 1000:
        raise UnitError("INVALID_VALUE", repr(text))
    result = format(value, "f")
    return "0" if result.lstrip("-").strip("0.") == "" and result.startswith("-") else result


def legacy_kind_id(quantity, symbol):
    return "Q-LEGACY-" + _digest(quantity, symbol)


def legacy_unit_id(quantity, symbol):
    return "U-LEGACY-" + _digest(quantity, symbol)


@dataclass
class MigrationResult:
    registry: UnitRegistry
    entries: list = field(default_factory=list)

    def counts(self):
        counts = {}
        for entry in self.entries:
            counts[entry["status"]] = counts.get(entry["status"], 0) + 1
        return dict(sorted(counts.items()))

    def report(self):
        return dict(version=self.registry.version, counts=self.counts(),
                    entries=self.entries)


def _ensure_catalogue(registry, quantity):
    kind_id, code, name_en, dim, semantic, base_symbol, units = _CATALOGUE[quantity]
    base_id = next(u[0] for u in units if u[2] == base_symbol)
    if kind_id not in registry.kinds:
        registry.add_kind(QuantityKind(
            id=kind_id, code=code, name_en=name_en, name_ru=_RU_NAMES[kind_id],
            dimension=dim, base_unit_id=base_id, semantic=semantic, origin="LEGACY-1.2"))
    for uid, ucode, symbol, en, ru, scale, offset in units:
        if uid not in registry.units:
            registry.add_unit(Unit(uid, ucode, symbol, en, ru, kind_id, dim, scale, offset,
                                   semantic=semantic, origin="LEGACY-1.2"))
    return kind_id, {u[2]: u[0] for u in units}


def conversion_catalogue():
    """Explicit conversion only. Temperature intervals have no absolute offset."""
    registry = UnitRegistry("1")
    for quantity in _CATALOGUE:
        _ensure_catalogue(registry, quantity)
    registry.add_kind(QuantityKind("Q-TEMP-DELTA", "TEMP_DELTA", "Temperature difference",
                                   "Разность температур", "Theta", "U-K-DELTA", "temperature_delta"))
    for uid, code, symbol in (("U-C-DELTA", "C_DELTA", "Δ°C"), ("U-K-DELTA", "K_DELTA", "ΔK")):
        registry.add_unit(Unit(uid, code, symbol, symbol, symbol, "Q-TEMP-DELTA", "Theta"))
    return registry


def _ensure_legacy(registry, quantity, symbol):
    kind_id, unit_id = legacy_kind_id(quantity, symbol), legacy_unit_id(quantity, symbol)
    if kind_id not in registry.kinds:
        label = quantity or "Legacy quantity"
        registry.add_kind(QuantityKind(
            id=kind_id, code="L" + kind_id[-10:], name_en=label, name_ru=label,
            dimension="1", base_unit_id=unit_id, semantic="legacy:" + kind_id[-10:],
            scope="legacy", origin="LEGACY-1.2"))
    if unit_id not in registry.units:
        registry.add_unit(Unit(unit_id, "L" + unit_id[-10:], symbol, symbol, symbol, kind_id,
                               "1", "1", "0", semantic="legacy:" + kind_id[-10:],
                               scope="legacy", origin="LEGACY-1.2"))
    return kind_id, unit_id


def migrate(model, registry=None):
    """Derive stable IDs, property specs and stored example values; ``model`` is untouched."""
    before = model.encode()
    registry = registry if registry is not None else UnitRegistry("1")
    result = MigrationResult(registry)
    for key in sorted(model.attributes):
        attr = model.attributes[key]
        entry = dict(key=key, code=attr.code, quantity=attr.quantity, unit=attr.unit)
        result.entries.append(entry)
        if attr.kind != "decimal" or not attr.unit:
            entry.update(status="skipped",
                         reason="not numeric" if attr.kind != "decimal" else "no unit")
            continue
        try:
            if attr.quantity in _CATALOGUE and attr.unit in {
                    u[2] for u in _CATALOGUE[attr.quantity][6]}:
                kind_id, by_symbol = _ensure_catalogue(registry, attr.quantity)
                allowed, preferred, route = tuple(by_symbol.values()), by_symbol[attr.unit], \
                    "catalogue"
            else:
                kind_id, preferred = _ensure_legacy(registry, attr.quantity, attr.unit)
                allowed, route = (preferred,), "legacy"
            existing = registry.properties_by_attribute.get(attr.code)
            if existing is not None:
                if existing.preferred_unit_id != preferred:
                    entry.update(status="drift", reason="preferred unit differs from registry",
                                 unit_id=preferred, registered_unit_id=existing.preferred_unit_id)
                else:
                    entry.update(status="unchanged", unit_id=preferred, kind_id=kind_id,
                                 property_id=existing.id)
                continue
            spec = PropertyUnitSpec(
                id="P-" + key, attribute_code=attr.code, quantity_kind_id=kind_id,
                allowed_units=allowed, preferred_unit_id=preferred,
                minimum=canonical_decimal(attr.low) if attr.low else "",
                maximum=canonical_decimal(attr.high) if attr.high else "",
                conversion_version=registry.version)
            registry.add_property(spec)
            entry.update(status="migrated", route=route, unit_id=preferred, kind_id=kind_id,
                         property_id=spec.id)
            if attr.example:
                record = registry.store_value("V-" + key + "-example", attr.code,
                                              canonical_decimal(attr.example), preferred)
                entry["value_id"] = record.id
        except UnitError as error:
            entry.update(status="failed", reason=f"{error.code}: {error}")
    if model.encode() != before:  # pragma: no cover - defensive
        raise RuntimeError("migration changed the model")
    return result


def verify(model, registry):
    """Return refusals for attributes whose legacy strings disagree with the registry."""
    issues = []
    for key, attr in sorted(model.attributes.items()):
        if attr.kind != "decimal" or not attr.unit:
            continue
        spec = registry.properties_by_attribute.get(attr.code)
        if spec is None:
            issues.append(dict(attribute=attr.code, code="UNMIGRATED"))
            continue
        unit = registry.units.get(spec.preferred_unit_id)
        if unit is None or unit.symbol != attr.unit:
            issues.append(dict(attribute=attr.code, code="UNIT_MISMATCH"))
        for name, text in (("minimum", attr.low), ("maximum", attr.high)):
            if text and getattr(spec, name) != canonical_decimal(text):
                issues.append(dict(attribute=attr.code, code="RANGE_MISMATCH", field=name))
    return issues
