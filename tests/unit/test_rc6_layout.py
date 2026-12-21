"""Regression checks for the editor embedded in the offline HTML."""

import re
import unittest

from tools.build_portable import localized_interface


class PortableLayout(unittest.TestCase):
    def test_embedded_styles_preserve_the_first_rule(self):
        # A UTF-8 signature inside a style element invalidates its first selector.
        for locale in ("en", "ru"):
            with self.subTest(locale=locale):
                styles = re.findall(r"<style>(.*?)</style>", localized_interface(locale), re.S)
                self.assertTrue(styles)
                for sheet in styles:
                    self.assertFalse(sheet.lstrip().startswith("\ufeff"))
                self.assertRegex("\n".join(styles), r"\*\s*\{\s*box-sizing:\s*border-box")
