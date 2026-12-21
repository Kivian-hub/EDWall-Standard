"""Independent XLSX read through openpyxl. No writer calls in the reader."""
from openpyxl import load_workbook

from src.exchange.contract import TABLES, columns, decode_cell, validate


def read_xlsx(path):
    book = load_workbook(path, read_only=True, data_only=False)
    try:
        assert book.sheetnames == list(TABLES)
        result = {}
        for sheet in book:
            fields = columns(sheet.title)
            rows = iter(sheet.rows)
            assert [c.value for c in next(rows)] == list(fields)
            result[sheet.title] = []
            for row in rows:
                assert all(c.data_type == "s" for c in row)
                result[sheet.title].append({key: decode_cell(c.value, t) for (key, t), c in
                                            zip(fields.items(), row, strict=True)})
        validate(result)
        return result
    finally:
        book.close()


def verify(ui):
    from pathlib import Path
    from copy import deepcopy
    from src.exchange.files import save

    tab = ui.export
    tab.format.setCurrentIndex(1)
    tab.save.click()
    path = Path(tab.result.text())
    data = read_xlsx(path)
    assert data == tab.data
    assert any(a["name"] == "=Код" for a in data["Attributes"])
    assert data["ListValues"][0]["code"] == "001"
    check = deepcopy(data)
    check["Attributes"][0]["definition"] = "X" * 32768
    failed = path.with_name("limit.xlsx")
    try:
        save(check, failed, "XLSX")
    except ValueError as exc:
        assert "32 767" in str(exc) and "Attributes" in str(exc)
    else:
        raise AssertionError("Missing Excel limit")
    assert not failed.exists()
    check["Attributes"][0]["definition"] = "строка\r\n_х\n_x000D_\rТест"
    assert read_xlsx(save(check, failed, "XLSX")) == check
