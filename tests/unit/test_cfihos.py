"""Small synthetic OOXML parts. No original library is needed in Git."""

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.adapters.cfihos import PROFILE, verify

ROOT = Path(__file__).resolve().parents[2]
RID = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def fixture(header="code", declared="code", value="001", version="2.0.0"):
    parts = {
        "xl/workbook.xml": f"""<workbook xmlns:r="{RID}"><sheets>
            <sheet name="Cover and Index" r:id="s1"/><sheet name="Guidance" r:id="s2"/>
            <sheet name="demo" r:id="s3"/></sheets></workbook>""",
        "xl/_rels/workbook.xml.rels": """<Relationships>
            <Relationship Id="s1" Target="worksheets/cover.xml"/>
            <Relationship Id="s2" Target="worksheets/notes.xml"/>
            <Relationship Id="s3" Target="worksheets/roles.xml"/></Relationships>""",
        "xl/sharedStrings.xml": f"""<sst><si><t>Extended Reference Data Library (C-ST-001)</t></si>
            <si><t>{version}</t></si><si><t>{header}</t></si><si><t>status</t></si>
            <si><t>TERMINATED</t></si><si><t>{value}</t></si></sst>""",
        "xl/worksheets/cover.xml": """<worksheet><sheetData>
            <row r="3"><c r="D3" t="s"><v>0</v></c></row>
            <row r="4"><c r="F4" t="s"><v>1</v></c></row></sheetData></worksheet>""",
        "xl/worksheets/notes.xml": "<worksheet/>",
        "xl/worksheets/roles.xml": f"""<worksheet xmlns:r="{RID}"><sheetData>
            <row r="1"><c r="A1" t="s"><v>2</v></c><c r="B1" t="s"><v>2</v></c>
            <c r="C1" t="s"><v>3</v></c></row>
            <row r="2"><c r="B2" t="s"><v>5</v></c><c r="C2" t="s"><v>4</v></c></row>
            <row r="3"><c r="B3"/></row></sheetData>
            <tableParts><tablePart r:id="t1"/></tableParts></worksheet>""",
        "xl/worksheets/_rels/roles.xml.rels": """<Relationships>
            <Relationship Id="t1" Target="../tables/demo.xml"/></Relationships>""",
        "xl/tables/demo.xml": f"""<table displayName="Roles" ref="B1:C4"><tableColumns>
            <tableColumn name="{declared}"/><tableColumn name="status"/></tableColumns></table>""",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, xml in parts.items():
            archive.writestr(zipfile.ZipInfo(name), xml)
    return buffer.getvalue()


class PreflightTests(unittest.TestCase):
    def setUp(self):
        qa = ROOT / ".local" / "qa" / "08"
        qa.mkdir(exist_ok=True, parents=True)
        folder = tempfile.TemporaryDirectory(dir=qa)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "demo.xlsx"
        self.file.write_bytes(fixture())
        self.profile = {
            "files": {"C-ST-001": {"file": self.file.name, "version": "2.0.0",
                                   "sha256": hashlib.sha256(self.file.read_bytes()).hexdigest()}},
            "tables": {"demo": {"table": "Roles", "range": "B1:C4", "rows": 1, "terminated": 1,
                                "fields": [["code", "code", None], ["status", "status", None]]}},
        }

    def test_uses_table_bounds_and_retains_terminated(self):
        result = verify(self.folder, self.profile)
        self.assertEqual((result["demo"]["rows"], result["demo"]["terminated"]), (1, 1))
        self.assertEqual(list(self.folder.iterdir()), [self.file])

    def test_reports_actual_or_declared_header_before_digest(self):
        for change in ({"header": "wrong"}, {"declared": "wrong"}, {"header": "wrong", "declared": "wrong"}):
            with self.subTest(change=change):
                self.file.write_bytes(fixture(**change))
                with self.assertRaisesRegex(ValueError, "demo.*B1.*code.*wrong"):
                    verify(self.folder, self.profile)

    def test_other_release_fails_before_digest(self):
        self.file.write_bytes(fixture(version="1.5"))
        with self.assertRaisesRegex(ValueError, "F4.*2.0.0.*1.5"):
            verify(self.folder, self.profile)

    def test_changed_data_without_header_change_fails_digest(self):
        self.file.write_bytes(fixture(value="002"))
        with self.assertRaisesRegex(ValueError, "C-ST-001.*SHA-256"):
            verify(self.folder, self.profile)

    def test_missing_and_corrupt_files_are_rejected(self):
        self.file.unlink()
        with self.assertRaisesRegex(ValueError, "demo.xlsx"):
            verify(self.folder, self.profile)
        self.file.write_bytes(b"not a workbook")
        with self.assertRaisesRegex(ValueError, "C-ST-001"):
            verify(self.folder, self.profile)

    def test_support_file_digest_is_checked(self):
        reference = self.folder / "dictionary.xlsx"
        reference.write_bytes(b"changed")
        self.profile["files"]["C-DM-002"] = {"file": reference.name, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "C-DM-002.*SHA-256"):
            verify(self.folder, self.profile)


class DistributionProfileTests(unittest.TestCase):
    def test_all_source_fields_have_unambiguous_rules(self):
        spec = json.loads(PROFILE.read_text(encoding="utf-8"))
        self.assertEqual(set(spec["files"]), {"C-ST-001", "C-SP-001", "C-DM-001", "C-DM-002"})
        for source in spec["files"].values():
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
        tables = list(spec["tables"].values())
        self.assertEqual(len({t["table"] for t in tables}), 40)
        self.assertEqual(sum(len(t["fields"]) for t in tables), 416)
        self.assertEqual(sum(t["rows"] for t in tables), 56877)
        self.assertEqual(sum(t["terminated"] for t in tables), 4581)
        for t in tables:
            with self.subTest(table=t["table"]):
                names = [f[0] for f in t["fields"]]
                self.assertIn("status", names)
                self.assertEqual(len(set(names)), len(names))
                for name, rule, usage in t["fields"]:
                    self.assertTrue(name.strip())
                    self.assertIn(rule, {"timestamp", "code", "text", "provenance", "status", "cfihos_id",
                                         "ref_name", "name", "yes_no", "ref_id", "integer_text",
                                         "parent", "master_id", "datatype", "source_format"})
                    self.assertIn(usage, (None, "identifier", "mandatory", "optional"))
