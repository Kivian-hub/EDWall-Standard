"""Synthetic search, hierarchy and language checks independent of Qt and the original RDL."""

import unittest


class CatalogTests(unittest.TestCase):
    def setUp(self):
        from src.model import classes
        entry = classes.LibraryClass
        self.index = classes.ClassIndex([
            entry("top", "tag", "ROOT", "class", "STANDARD", "tag class", 2),
            entry("old", "tag", "P", "pump", "TERMINATED", "tag class", 3, "top", "Насос"),
            entry("T", "tag", "001", "centrifugal pump", "STANDARD", "tag class", 4, "old", "Центробежный насос"),
            entry("E", "equipment", "001", "centrifugal pump", "STANDARD", "equipment class", 5,
                  ru="Центробежный насос"),
            entry("D", "document", "002", "pump certificate", "STANDARD", "document type", 6),
        ])

    def test_search_uses_same_identity_in_both_languages_with_role_filter(self):
        for query in ("001", "CENTRIFUGAL Pump", "  центробежный  НАСОС "):
            self.assertEqual([c.uid for c in self.index.find(query, "tag")], ["T"])
            self.assertEqual([c.uid for c in self.index.find(query, "equipment")], ["E"])
        self.assertCountEqual([c.uid for c in self.index.find("001")], ["T", "E"])
        self.assertFalse(self.index.find("missing"))

    def test_missing_translation_does_not_hide_english_name(self):
        doc, = self.index.find("certificate")
        self.assertFalse(doc.ru)
        self.assertEqual(doc.title, "pump certificate")

    def test_history_is_opt_in_but_full_lineage_is_retained(self):
        self.assertNotIn("old", [c.uid for c in self.index.find("pump")])
        self.assertEqual(self.index.find("pump", "tag", True)[0].uid, "old")
        self.assertEqual([c.uid for c in self.index.ancestors("T")], ["top", "old"])
        self.assertEqual(self.index.ancestors("E"), [])
