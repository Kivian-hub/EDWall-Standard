"""Personal selection reports from published snapshots, outside the Synapse contract."""
import csv
import io

from src.adapters.revisions import publication
from src.i18n import tr
from src.model.registers import FIELDS
from src.server.favourites import favourites

COLUMNS = ("report", "project_id", "revision", "list", "position", "record_id", "available",
           "role", "code", "name", "unit", "detail")


def records(snapshot, name, keys):
    model = snapshot.model
    classes = {c.id:c for c in snapshot.catalog.classes}
    for position, key in enumerate(keys, 1):
        group, _, uid = key.partition("/")
        role = code = title = unit = detail = ""
        available = True
        if group == "classes" and uid in classes:
            cls = classes[uid]
            role, code, title = cls.role, cls.code, cls.name
        elif group == "attributes" and uid in model.attributes:
            a = model.attributes[uid]
            code, title, unit, detail = a.code, a.ru, a.unit, a.definition
        elif group in ("stages", "disciplines", "sources") and uid in getattr(model, group):
            title = getattr(model, group)[uid]
        elif group == "blocks" and uid in model.blocks:
            block = model.blocks[uid]
            title, detail = block.name, block.regex or block.attribute
        elif group == "rules" and uid in model.rules:
            rule = model.rules[uid]
            title, detail = rule["name"], " / ".join(rule["order"])
        elif group == "profiles" and uid in model.profiles:
            title, detail = uid, model.profiles[uid]["dialect"]
        elif group in FIELDS and key in model.definitions:
            row = model.definitions[key]
            code, title = row["Id"], row.get("Name", row["Id"])
            detail = row.get("Description", "")
        elif key == "standard/":
            title = snapshot.project
        else:
            available = False
        yield ("Favourites", snapshot.project, snapshot.event.revision, name, str(position), key,
               "yes" if available else "no", role, code, title, unit, detail)


def csv_text(value):
    # Prevent spreadsheet programs from executing user-supplied text as a formula.
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def report(office, user, project, data):
    state = favourites(office.db, user, project, {})
    if state["version"] != data["version"]:
        raise ValueError(tr("Favourites changed in another window. Refresh the model."))
    keys = state["lists"].get(data["list"])
    if not keys:
        raise ValueError(tr("Choose a non-empty favourites list."))
    snapshot = publication(office.store, project, data["revision"])
    rows = records(snapshot, data["list"], keys)
    if data["format"] == "CSV":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow([csv_text(v) for v in row])
        return stream.getvalue().encode("utf-8-sig")
    if data["format"] != "XLSX":
        raise ValueError(tr("Choose Excel or CSV."))
    import xlsxwriter
    output = io.BytesIO()
    with xlsxwriter.Workbook(output, {"in_memory":True}) as book:
        sheet = book.add_worksheet("Favourites")
        style = book.add_format({"bold":True,"bg_color":"#1647B8","font_color":"#FFFFFF"})
        sheet.freeze_panes(1, 0)
        sheet.set_column(0, len(COLUMNS)-1, 20)
        sheet.set_column(5, 5, 43)
        sheet.set_column(9, 9, 32)
        sheet.set_column(11, 11, 52)
        sheet.write_row(0, 0, COLUMNS, style)
        for i, row in enumerate(rows, 1):
            for j, value in enumerate(row):
                if len(value.encode("utf-16-le")) > 65534 or sheet.write_string(i, j, value):
                    raise ValueError(tr("Selection exceeds Excel limits. Choose CSV."))
        sheet.autofilter(0, 0, len(keys), len(COLUMNS)-1)
    return output.getvalue()
