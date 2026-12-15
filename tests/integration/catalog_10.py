"""Verify the real imported library, including role-specific navigation."""

import unittest

from src.adapters.library import LIBRARY, open_library


class RealCatalogTests(unittest.TestCase):
    def test_all_cards_including_withdrawn_rows(self):
        from collections import Counter
        from src.adapters.catalog import read_card, read_index
        with open_library(LIBRARY) as db:
            index = read_index(db)
            totals = Counter()
            for item in index.items.values():
                totals[item.role] += 1
                if item.ru:
                    matches = index.find(item.ru, item.role, True)
                    self.assertIn(item.uid, [match.uid for match in matches])
                card = read_card(db, index, item.uid, True)
                for rows in (card.properties, card.relations, card.documents):
                    for row in rows:
                        # The UI searches all three fields together.
                        if not all(isinstance(v, str) for v in (*row.cells, row.source, row.detail)):
                            self.fail(f"Invalid display field in {item.code}: {row}")
                        if row.target:
                            self.assertIn(row.target, index.items)
            self.assertEqual(totals, {"tag": 961, "equipment": 942, "document": 457})

    def test_pump(self):
        from src.adapters.catalog import read_card, read_index
        with open_library(LIBRARY) as db:
            index = read_index(db)
            self.assertEqual(len(index.items), 2360)
            self.assertEqual(len(index.find("")), 2009)
            tag, unit = index.find("CFIHOS-30000521")
            self.assertEqual((tag.role, unit.role), ("tag", "equipment"))
            for query in ("Центробежный насос", "centrifugal pump", tag.code):
                self.assertEqual(index.find(query, "tag")[0].uid, tag.uid)
                self.assertEqual(index.find(query, "equipment")[0].uid, unit.uid)
            self.assertEqual([x.name for x in index.ancestors(tag.uid)],
                             ["class", "mechanical equipment class", "pump"])
            self.assertEqual((tag.sheet, tag.row, unit.row), ("tag class", 509, 503))
            self.assertFalse(index.find("beam clamp")[0].ru)
            self.assertEqual(index.find("70000292")[0].name, "piping and instrumentation diagram")
            card = read_card(db, index, tag.uid)
            self.assertEqual(len(card.properties), 260)
            self.assertEqual(len(read_card(db, index, tag.uid, True).properties), 269)
            self.assertEqual(len(read_card(db, index, unit.uid).properties), 137)
            self.assertIn(unit.uid, [row.target for row in card.relations])
            flow, = [row for row in card.properties if row.cells[0] == "rated volume flow rate"]
            self.assertIn("cubic metre per hour", flow.cells)
            self.assertIn("802", flow.source)
            self.assertEqual(len(card.documents), 132)
            self.assertEqual(sum("S-615:2023" in r.cells[1] for r in card.documents), 68)
            self.assertTrue(all(index.items[r.target].role == "document" for r in card.documents))
            doc = read_card(db, index, card.documents[0].target)
            self.assertTrue(doc.documents)
            for item in index.items.values():
                self.assertTrue(all(p.role == item.role for p in index.ancestors(item.uid)))


if __name__ == "__main__":
    unittest.main()
