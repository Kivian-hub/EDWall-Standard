"""Keep both offline editions and their distribution links in sync."""
from pathlib import Path
import unittest
from xml.etree import ElementTree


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
        for product, name in (("Standard", "Standard-Portable"),
                              ("Standard", "Standard-Server"), ("Hub", "Portable")):
            self.assertIn(f"https://github.com/Kivian-hub/EDWall-{product}/releases/latest/"
                          f"download/EDWall-{name}.zip", readme)
        self.assertNotIn("EDWall-Standard-Test", readme)
        for mode in ("light", "dark"):
            banner = ElementTree.parse(ROOT / f"docs/images/banner-{mode}.svg")
            self.assertEqual(banner.getroot().get("aria-label"), "EDWall-Standard")
            self.assertIn("EDWall-Standard", "".join(banner.getroot().itertext()))

    def test_exchange_labels_in_user_guides(self):
        for name in ("README.md", "SUPPORT.md", "docs/PORTABLE.md", "docs/STANDARD.md",
                     "docs/EXPORT.md", "docs/SERVER.md", "docs/DESKTOP.md"):
            with self.subTest(name=name):
                guide = (ROOT / name).read_text("utf-8")
                self.assertNotIn("synapse", guide.lower())
                self.assertRegex(guide, r"Basic format|Базовый формат")

    def test_release_notice_and_limitations(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertEqual(readme.lower().count("early alpha"), 1)
        self.assertEqual(readme.lower().count("ранняя альфа"), 1)
        self.assertIn("tested on synthetic data", readme)
        self.assertIn("протестированная на синтетических данных", readme)
        for name in ("CHANGELOG.md", "SECURITY.md", "SUPPORT.md", "docs/STANDARD.md",
                     "docs/PORTABLE.md", "BUILD-FROM-SOURCE.md"):
            with self.subTest(name=name):
                guide = (ROOT / name).read_text("utf-8").lower()
                self.assertNotRegex(guide, r"\balpha\b|альфа|release candidate|кандидат на выпуск")
                self.assertNotIn("edwall-standard-test/", guide)
        server = (ROOT / "docs/STANDARD.md").read_text("utf-8")
        self.assertIn("unsigned", server)
        self.assertIn("без цифровой подписи", server)
