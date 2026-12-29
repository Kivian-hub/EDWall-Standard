"""Keep the verified runtime intact while preparing its standalone distribution."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import build_portable as builder


class PortableBuildTest(unittest.TestCase):
    def library(self, missing=None):
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            for name in (
                "ctypes/macholib/fetch_macholib", "ctypes/macholib/fetch_macholib.bat",
                "ctypes/macholib/README.ctypes", "tomllib/mypy.ini", "_pyrepl/mypy.ini",
                "site-packages/README.txt", "site-packages/", "pyodide/py.typed",
                "ctypes/macholib/dyld.py", "other/README.txt", "other/mypy.ini",
            ):
                if name != missing:
                    archive.writestr(ZipInfo(name), b"" if name.endswith("/") else name.encode(), ZIP_DEFLATED)
        return stream.getvalue()

    def test_exact_omissions_retain_credits_code_and_directory(self):
        first, credits = builder.distribution_library(self.library())
        self.assertEqual(credits, "ctypes/macholib/README.ctypes")
        self.assertEqual(builder.distribution_library(self.library()), (first, credits))
        with ZipFile(BytesIO(first)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), [
                "site-packages/", "pyodide/py.typed", "ctypes/macholib/dyld.py",
                "other/README.txt", "other/mypy.ini",
            ])
            for name in archive.namelist():
                self.assertEqual(archive.read(name), b"" if name.endswith("/") else name.encode())

    def test_changed_library_layout_requires_review(self):
        with self.assertRaisesRegex(ValueError, "layout"):
            builder.distribution_library(self.library(missing="ctypes/macholib/README.ctypes"))

    def test_invalid_inputs_stop_before_repackaging_and_keep_existing_output(self):
        with TemporaryDirectory() as root, patch.object(builder, "distribution_library") as repack:
            folder = Path(root)
            output = folder / "previous.html"
            output.write_bytes(b"previous")
            for name in (*builder.PYODIDE_FILES, "LICENSE"):
                (folder / name).write_bytes(b"unverified")
            with self.assertRaisesRegex(ValueError, "Unexpected offline runtime input"):
                builder.build(output, folder, folder)
            repack.assert_not_called()
            self.assertEqual(output.read_bytes(), b"previous")
