"""Publish a new path only after the last table has been closed."""
from src.i18n import tr
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from src.exchange.contract import columns, encode_cell, specification, validate, version_of


def records(name, rows, version):
    fields = columns(name, version)
    schema = specification(version)
    yield list(fields)
    for row in rows:
        yield [encode_cell(row[k], kind, schema) for k, kind in fields.items()]


def csv_records(name, rows, version):
    """Avoid publishing a CSV field that the standard reader cannot reopen."""
    limit = min(131072, csv.field_size_limit())
    for line, fields in enumerate(records(name, rows, version), 1):
        for column, text in enumerate(fields, 1):
            if len(text) > limit:
                from src.exchange.inventory import TABLE_LABELS
                where = tr('{0} · row {1}, column {2}').format(tr(TABLE_LABELS[name]), line, column)
                raise ValueError(where + tr(" · CSV supports at most {0} characters per field.").format(limit))
        yield fields


def write_csv(data, path, progress):
    version = version_of(data)
    path.mkdir()
    for n, name in enumerate(data):
        progress(n, name)
        with (path / (name + ".csv")).open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            for i, row in enumerate(csv_records(name, data[name], version)):
                if i and i % 256 == 0:
                    progress(n, name)
                writer.writerow(row)


def write_xlsx(data, path, progress):
    import re
    import zipfile
    import xlsxwriter
    from src.exchange.inventory import TABLE_LABELS

    raw = path.with_suffix(".xlsx")
    version = version_of(data)
    options = {"tmpdir": str(path.parent), "strings_to_formulas": False, "strings_to_urls": False}
    try:
        with xlsxwriter.Workbook(raw, options) as book:
            style = book.add_format({"bold": True, "bg_color": "#1647B8", "font_color": "white"})
            for n, name in enumerate(data):
                progress(n, name)
                title = tr(TABLE_LABELS[name])
                if len(data[name]) > 1048575:
                    raise ValueError(tr('{0} · XLSX supports up to 1 048 575 data rows.').format(title))
                sheet = book.add_worksheet(name)
                sheet.freeze_panes(1, 1)
                width = len(columns(name, version))
                sheet.set_column(0, width - 1, 25)
                sheet.autofilter(0, 0, len(data[name]), width - 1)
                for i, row in enumerate(records(name, data[name], version)):
                    if i and i % 256 == 0:
                        progress(n, name)
                    for j, value in enumerate(row):
                        where = tr('{0} · row {1}, column {2}').format(title, i + 1, j + 1)
                        if len(value.encode("utf-16-le")) > 65534:
                            raise ValueError(where + tr(' · XLSX supports up to 32 767 characters per cell.'))
                        if re.search(r"[\0-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", value):
                            raise ValueError(where + tr(' · This character cannot be saved in XLSX.'))
                        if sheet.write_string(i, j, value, style if not i else None):
                            raise ValueError(where + tr(' · text write error.'))
    except xlsxwriter.exceptions.XlsxWriterException as exc:
        raise ValueError(tr('Could not save the workbook. Check the destination and try again.')) from exc

    # Preserve CR independently of LF, including in readers that do not unescape
    # Excel's _x000D_. Skip escaped literal sequences, e.g. _x005F_x000D_.
    with zipfile.ZipFile(raw) as source, zipfile.ZipFile(path, "x") as target:
        for part in source.infolist():
            content = source.read(part)
            if part.filename == "xl/sharedStrings.xml":
                content = re.sub(rb"(?:_x[0-9a-fA-F]{4})*_x000D_",
                                 lambda m: b"&#13;" if m[0] == b"_x000D_" else m[0], content)
            target.writestr(part, content)


def save(data, path, fmt, progress=lambda n, name: None):
    validate(data)
    path = Path(path)
    writer = {"CSV": write_csv, "XLSX": write_xlsx}[fmt]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(tr('Already exists {0}').format(path))
    with TemporaryDirectory(dir=path.parent, prefix=".pending-") as folder:
        pending = Path(folder) / "payload"
        writer(data, pending, progress)
        progress(len(data), tr('Finishing'))
        pending.rename(path)
    return path
