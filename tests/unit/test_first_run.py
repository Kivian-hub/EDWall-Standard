"""Verify the double-click entry point without touching real workspaces."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.server.first_run import start_training


class FirstRun(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.root / "EDWall" / "Standard" / "Training"
        self.enterContext(patch.dict("os.environ", LOCALAPPDATA=str(self.root)))
        self.opened = self.enterContext(patch("os.startfile", create=True))
        self.enterContext(patch("builtins.input", return_value=""))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_first_and_next_start(self):
        for _ in range(2):
            self.assertEqual(start_training(), 0)
        first, second = [c.args[0] for c in self.opened.call_args_list]
        self.assertRegex(first, r"^http://127\.0\.0\.1:\d+/#open=.+")
        self.assertNotEqual(first.split("#")[1], second.split("#")[1])
        self.assertNotIn("#open=", self.output.getvalue())
        self.assertTrue((self.home / "projects").is_dir())

    def test_never_open_team_store(self):
        self.home.mkdir(parents=True)
        marker = self.home / "access.sqlite"
        marker.write_bytes(b"separate")
        self.assertEqual(start_training(), 1)
        self.opened.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"separate")
        self.assertFalse((self.home / "projects").exists())

    def test_missing_profile(self):
        with patch.dict("os.environ", LOCALAPPDATA=""):
            self.assertEqual(start_training(), 1)
        self.opened.assert_not_called()
