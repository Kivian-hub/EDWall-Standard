"""Hand-over of the migrated unit dictionaries to a receiver (CSV folder or XLSX workbook).

The legacy exchange packages 1.0.0/2.0.0 are left byte-identical; the unit tables travel as a
companion units/1.0.0 set and are checked against the model on import.
"""
from src.exchange.units import export_rows, import_rows, read_csv, read_xlsx, write_csv, write_xlsx
from src.model.unit_migration import verify


def write(registry, target, form):
    if form == "csv":
        return write_csv(registry, target)
    if form == "xlsx":
        return write_xlsx(registry, target)
    raise ValueError("form must be csv or xlsx")


def read(source, form, model=None):
    """Read the tables; with ``model`` refuse a set that disagrees with its attributes."""
    if form == "csv":
        registry = read_csv(source)
    elif form == "xlsx":
        registry = read_xlsx(source)
    else:
        raise ValueError("form must be csv or xlsx")
    if model is not None:
        issues = verify(model, registry)
        if issues:
            raise ValueError("unit tables disagree with the model: "
                             + "; ".join(f"{i['attribute']} {i['code']}" for i in issues))
    return registry


def same(left, right):
    return export_rows(left) == export_rows(right)


__all__ = ("import_rows", "read", "same", "write")
