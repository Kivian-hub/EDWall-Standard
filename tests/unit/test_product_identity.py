"""Keep both offline editions and their distribution links in sync."""
from pathlib import Path
import unittest
from xml.etree import ElementTree

from src.version import PORTABLE_VERSION


ROOT = Path(__file__).resolve().parents[2]


class ProductIdentity(unittest.TestCase):
    def test_editor_and_portable(self):
        shell = (ROOT / "src/server/index.html").read_text("utf-8")
        logo = (ROOT / "docs/images/edwall.svg").read_text("utf-8")
        self.assertIn(logo.split(">", 1)[1].strip(), shell)
        self.assertIn("</svg>EDWall-Standard</strong>", shell)
        self.assertIn("<title>EDWall-Standard", shell)
        portable = (ROOT / "src/portable/portable.js").read_text("utf-8")
        self.assertEqual(portable.count("title: 'EDWall-Standard'"), 2)

    def test_release_links_and_artwork(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn(f"/EDWall-Standard/releases/download/v{PORTABLE_VERSION}/"
                      f"01-EDWall-Standard-{PORTABLE_VERSION}-Portable-and-Source.zip", readme)
        for mode in ("light", "dark"):
            banner = ElementTree.parse(ROOT / f"docs/images/banner-{mode}.svg")
            self.assertEqual(banner.getroot().get("aria-label"), "EDWall-Standard")
            self.assertIn("EDWall-Standard", "".join(banner.getroot().itertext()))
