"""Check the release UI adapter against the pinned projection, including page boundaries."""
import re
import unittest
from pathlib import Path

from src.i18n import using_language
from src.model.graph import RELATIONS
from src.ru_ui import MESSAGES
from src.server.relationships import query
from tests.fixtures.release13.graph_fixture import build_graph_inputs, load


class Relationships(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.model, cls.catalog = build_graph_inputs()
        cls.expected = load("graph_expected.json")

    def ask(self, **fields):
        return query(self.model, self.catalog, self.data["id"], self.data["revision"],
                     self.data["state"], fields)

    def test_every_fixture_node_and_edge(self):
        expected = self.expected["projection"]
        nodes, edges = {}, {}
        for root in expected["nodes"]:
            page = self.ask(root=root["id"])
            self.assertEqual(page["nodes"][0], root)
            nodes[root["id"]] = root
            edges.update((edge["id"], edge) for edge in page["edges"])
        self.assertEqual(list(nodes.values()), expected["nodes"])
        self.assertCountEqual(list(edges.values()), expected["edges"])
        self.assertEqual((len(nodes), len(edges)), (44, 53))

    def test_large_neighbourhood(self):
        seen = []
        for offset in (0, 24, 48):
            data = self.ask(root="class/T-PUMP", depth="8", offset=str(offset))
            self.assertEqual(data["total"], 51)
            self.assertEqual("edge_limit" in data["reasons"], offset < 48)
            ids = {n["id"] for n in data["nodes"]}
            for row in data["edges"]:
                self.assertTrue({row["from"], row["to"]} <= ids)
                seen.append(row["id"])
        self.assertEqual(len(set(seen)), len(seen))
        self.assertEqual(len(seen), 51)

    def test_paths_and_reverse(self):
        expected = self.expected["queries"]
        actual = self.ask(root="class/E-PUMP", direction="in", type="installation")
        self.assertEqual(actual["edges"], expected["reverse_installation"]["edges"])
        path = expected["path_shortest_between_taxonomies"]
        args = dict(root=path["nodes"][0], target=path["nodes"][-1])
        result = self.ask(**args)
        self.assertEqual([n["id"] for n in result["nodes"]], path["nodes"])
        self.assertEqual([e["id"] for e in result["edges"]], path["edges"])
        self.assertEqual(self.ask(**args, direction="out")["reasons"], ["no_path"])
        self.assertEqual(self.ask(root="class/T-PUMP", direction="in", target="class/T-CHILD")
                         ["edges"][0]["type"], "class_parent")

    def test_language_is_presentation_only(self):
        en = self.ask(root="class/T-CHILD", find="PUMP")
        with using_language("ru"):
            ru = self.ask(root="class/T-CHILD", find="PUMP")
            for invalid in (dict(root="missing"), dict(target="gone"), dict(type="none"),
                            dict(depth="0"), dict(offset="-1"), dict(direction="wrong")):
                with self.assertRaisesRegex(ValueError, "Проверьте узел"):
                    self.ask(**invalid)
        self.assertNotEqual(en.pop("types"), ru.pop("types"))
        self.assertEqual(en, ru)
        for relation in RELATIONS.values():
            if relation["projected"]:
                self.assertIn(relation["forward"], MESSAGES)
        source = (Path(__file__).parents[2] / "src/server/relationships.js").read_text("utf8")
        self.assertNotRegex(source, r">[A-Za-zА-Яа-яЁё ]+[a-zа-яё]<")
        for key in re.findall(r"\[\[t:([^\]]+)\]\]", source):
            self.assertIn(key, MESSAGES)
