"""Personal selection reports from published snapshots, outside the standard exchange tables."""
import csv
import io

from src.adapters.revisions import publication
from src.i18n import tr
from src.model.profiles import profile_label
from src.model.registers import FIELDS
from src.model.requirement_preview import effective_cell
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
            title, detail = profile_label(uid), model.profiles[uid]["dialect"]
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
    return render(rows, "Favourites", COLUMNS, len(keys), data["format"])


def render(rows, title, columns, count, fmt, folder=None):
    if fmt == "CSV":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL if title == "Matrix" else csv.QUOTE_MINIMAL)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([csv_text(v) for v in row])
        return stream.getvalue().encode("utf-8-sig")
    if fmt != "XLSX":
        raise ValueError(tr("Choose Excel or CSV."))
    import xlsxwriter
    output = io.BytesIO()
    options = {"constant_memory":True, "tmpdir":str(folder)} if folder else {"in_memory":True}
    with xlsxwriter.Workbook(output, options) as book:
        sheet = book.add_worksheet(title)
        style = book.add_format({"bold":True,"bg_color":"#1647B8","font_color":"#FFFFFF"})
        sheet.freeze_panes(1, 0)
        sheet.set_column(0, len(columns)-1, 20)
        if title == "Favourites":
            sheet.set_column(5, 5, 43)
            sheet.set_column(9, 9, 32)
            sheet.set_column(11, 11, 52)
        else:
            sheet.set_column(7, 7, 48)
            sheet.set_column(8, 9, 36)
            sheet.set_landscape()
            sheet.fit_to_pages(1, 0)
            sheet.repeat_rows(0)
        sheet.write_row(0, 0, columns, style)
        for i, row in enumerate(rows, 1):
            for j, value in enumerate(row):
                if len(value.encode("utf-16-le")) > 65534 or sheet.write_string(i, j, value):
                    raise ValueError(tr("Selection exceeds Excel limits. Choose CSV."))
        sheet.autofilter(0, 0, count, len(columns)-1)
    return output.getvalue()


def matrix(store, key, data, folder):
    """Read effective values in the exact class and attribute order of the filtered grid."""
    import json
    from src.model.tagging import ancestors
    model, catalog = store.read_standard(key), store.read_classes(key)
    classes = {c.id:c for c in catalog.classes}
    stage = data["stage"]

    def selected(field, available):
        values = json.loads(data[field])
        if (not isinstance(values, list) or not values or
                any(not isinstance(v, str) or v not in available for v in values) or
                len(set(values)) != len(values)):
            raise ValueError(tr("Invalid matrix selection."))
        return values

    objects = selected("objects", classes)
    attributes = selected("attributes", model.attributes)
    if stage not in model.stages:
        raise ValueError(tr("Invalid matrix selection."))
    count = len(objects)*len(attributes)
    if count > 1048575:
        raise ValueError(tr("Narrow the matrix to 1,048,575 rows per report."))

    def rows():
        for obj in objects:
            chain = ancestors(catalog,obj) if model.basis.get("propagate") else [obj]
            for attr in attributes:
                suffix = attr+"/"+stage
                owner, cell = effective_cell(model, chain, attr, stage)
                assignment = model.assignments.get(suffix, {})
                yield (classes[obj].code, model.attributes[attr].code, model.stages[stage],
                       cell.get("state",""), classes[owner].code if owner else "",
                       model.sources.get(assignment.get("source"),""),
                       model.disciplines.get(assignment.get("discipline"),""),
                       cell.get("reason",""), obj, attr, classes[obj].role, owner, stage)

    columns = ("Class","Attribute","Stage","State","Owner","Source","Discipline","Reason",
               "class_id","attribute_id","role","owner_id","stage_id")
    raw = render(rows(),"Matrix",columns,count,data["format"],folder)
    return raw.removesuffix(b"\r\n") if data["format"] == "CSV" else raw
