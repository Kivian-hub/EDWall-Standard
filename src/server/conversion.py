"""Preview an explicit conversion without editing any project or display unit."""
from src.i18n import language, tr
from src.model.unit_migration import conversion_catalogue
from src.model.units import UnitError, format_display, parse_display


def preview(data):
    registry = conversion_catalogue()
    locale = language()
    if "value" not in data:
        return {"options": {u.id: f"{u.symbol} · {u.name_ru if locale == 'ru' else u.name_en}"
                            for u in registry.units.values()}}
    raw = data["value"].strip()
    try:
        if len(raw) > 80:
            raise UnitError("INVALID_VALUE", "")
        parse_display(raw, locale)
        result = registry.convert(raw.replace(",", "."), data["source"], data["target"])
    except UnitError as exc:
        if exc.code == "INVALID_VALUE":
            raise ValueError(tr("Enter a decimal number, e.g. 1.5.")) from None
        if exc.code == "IMPLICIT_ROUNDING":
            raise ValueError(tr("No exact decimal result. Select another unit.")) from None
        raise ValueError(tr("Select compatible units of the same quantity.")) from None
    return dict(value=format_display(result.value, locale), formula=result.formula,
                symbol=registry.units[result.unit_id].symbol, version=result.conversion_version)
