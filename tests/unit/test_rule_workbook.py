from io import BytesIO
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from src.exchange.rule_report import _check_workbook


class WorkbookInputTests(unittest.TestCase):
    def test_combined_member_budget(self):
        raw = BytesIO()
        with ZipFile(raw, "w", compression=ZIP_DEFLATED) as book:
            book.writestr("xl/workbook.xml", b"1234")
            book.writestr("xl/worksheets/sheet1.xml", b"12345")
        _check_workbook(raw.getvalue(), budget=9)
        with self.assertRaises(ValueError):
            _check_workbook(raw.getvalue(), budget=8)
