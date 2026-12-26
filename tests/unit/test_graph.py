"""ST-02 graph projection contract, queries, versions, permissions and refusals."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import quote

from src.adapters.projects import ProjectStore
from src.i18n import using_language
from src.model.graph import (
    CATEGORIES, CONTRACT, GraphError, RelationEditor, RELATIONS, find_path,
    neighbors, project, relation_registry,
)
from tests.fixtures.release13.graph_fixture import load, projected, build_graph_inputs


def canonical(graph):
    return hashlib.sha256(
        json.dumps(graph, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class GraphContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data, model, catalog = build_graph_inputs()
        cls.data, cls.model, cls.catalog = data, model, catalog
        cls.graph = projected()
        cls.expected = load("graph_expected.json")
        cls.registry = relation_registry()

    def test_parent_index_built_once_for_mask_resolution(self):
        from dataclasses import replace

        class ParentPairs(tuple):
            scans = 0

            def __iter__(self):
                self.scans += 1
                return super().__iter__()

        pairs = ParentPairs(self.catalog.parents)
        catalog = replace(self.catalog, parents=pairs)
        project(self.model, catalog)
        # One scan for class edges, another for the projection-local index.
        self.assertEqual(pairs.scans, 2)

    def test_projection_fixture_exact(self):
        self.assertEqual(self.graph, self.expected["projection"])
        self.assertEqual(self.graph["contract"], CONTRACT)
        self.assertEqual(self.graph["revision"], {
            "project": "ST02-GRAPH", "revision": "R1",
            "checksum": "fixture-st02-graph", "state": "draft"})
        self.assertEqual(len(self.graph["nodes"]), 44)
        self.assertEqual(len(self.graph["edges"]), 53)

    def test_node_and_edge_contract_fields(self):
        node_fields = {"id", "kind", "key", "code", "title", "role", "source",
                       "revision", "status", "layer"}
        edge_fields = {"id", "type", "category", "from", "to", "direction", "role",
                       "reverse_role", "source", "revision", "inherited", "direct",
                       "owner", "cardinality", "stage", "position", "layer", "value"}
        schema = json.loads((Path(__file__).resolve().parents[2]
                             / "schemas/graph/1.0.0/schema.json").read_text("utf-8"))
        self.assertEqual(set(schema["node"]["required"]), node_fields)
        self.assertEqual(set(schema["edge"]["required"]), edge_fields)
        self.assertEqual(schema["contract"], CONTRACT)
        self.assertEqual(schema["categories"], list(CATEGORIES))
        for node in self.graph["nodes"]:
            self.assertEqual(set(node), node_fields)
            self.assertEqual(node["revision"], "R1")
            self.assertEqual(node["id"], f"{node['kind']}/{quote(node['key'], safe='')}")
        for edge in self.graph["edges"]:
            self.assertEqual(set(edge), edge_fields)
            self.assertEqual(edge["revision"], "R1")
            self.assertEqual(edge["direction"], "directed")
            self.assertIn(edge["category"], CATEGORIES)
            self.assertEqual(set(edge["cardinality"]), {"out", "in"})
            self.assertIn(edge["from"], {n["id"] for n in self.graph["nodes"]})
            self.assertIn(edge["to"], {n["id"] for n in self.graph["nodes"]})
        ids = [edge["id"] for edge in self.graph["edges"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_relation_inventory_categories_and_decisions(self):
        mandatory = {
            "class_inheritance", "taxonomy", "functional_physical_document",
            "types_cardinality", "properties_assignments", "dictionaries_units",
            "tag_document_templates", "groups_rules", "code_mappings",
            "external_sources", "versions_compositions",
        }
        self.assertEqual(set(CATEGORIES), mandatory)
        self.assertEqual(set(self.registry), set(RELATIONS))
        projected_types = {key for key, row in self.registry.items() if row["projected"]}
        for category in mandatory:
            self.assertTrue(any(row["category"] == category and row["projected"]
                                for row in self.registry.values()), category)
        for key, row in self.registry.items():
            if not row["projected"]:
                self.assertTrue(row["note"].strip(), key)
            else:
                self.assertEqual(row["direction"], "directed", key)
                self.assertEqual(set(row["cardinality"]), {"out", "in"}, key)
        fixture_types = {edge["type"] for edge in self.graph["edges"]}
        self.assertEqual(fixture_types, projected_types,
                         "every projected relation type must appear in the fixture")

    def test_inherited_and_direct_links(self):
        by_type = {}
        for edge in self.graph["edges"]:
            by_type.setdefault(edge["type"], []).append(edge)
        mask = by_type["mask_assignment"]
        self.assertEqual(len(mask), 2)
        direct = next(edge for edge in mask if edge["from"] == "class/T-PUMP")
        inherited = next(edge for edge in mask if edge["from"] == "class/T-CHILD")
        self.assertFalse(direct["inherited"])
        self.assertTrue(direct["direct"])
        self.assertTrue(inherited["inherited"])
        self.assertFalse(inherited["direct"])
        self.assertEqual(inherited["owner"], "class/T-PUMP")
        self.assertEqual(inherited["revision"], "R1")
        self.assertEqual(inherited["source"], "PROJECT")
        for kind, expected_roles in (
                ("class_parent", ("Parent", "Subclass")),
                ("installation", ("Installed on", "Functional position")),
                ("taxonomy_membership", ("Class", "Taxonomies")),
                ("attribute_copy", ("Copied from", "Copied attributes"))):
            edge = by_type[kind][0]
            self.assertEqual((edge["role"], edge["reverse_role"]), expected_roles)
        repeated = [edge for edge in by_type["rule_block"] if edge["to"] == "block/B-FLOW"]
        self.assertEqual([edge["position"] for edge in repeated], [1, 3])

    def test_queries_match_fixture(self):
        queries = self.expected["queries"]
        reverse = neighbors(self.graph, "class/E-PUMP", depth=1, direction="in",
                            types=["installation"])
        self.assertEqual(reverse, queries["reverse_installation"])
        self.assertEqual([n["id"] for n in reverse["nodes"]],
                         ["class/E-PUMP", "class/T-PUMP"])
        self.assertEqual([e["id"] for e in reverse["edges"]],
                         ["installation:class/T-PUMP->class/E-PUMP"])
        self.assertEqual(reverse["counts"], {"nodes": 2, "nodes_shown": 2,
                                             "edges": 1, "edges_shown": 1})

        taxonomy_types = ["taxonomy_membership", "taxonomy_node_parent", "taxonomy_default"]
        view = neighbors(self.graph, "node/Plant%7CArea", depth=2, direction="both",
                         types=taxonomy_types)
        self.assertEqual(view, queries["taxonomy_view"])
        self.assertIn("node/Team%7CME", [n["id"] for n in view["nodes"]])
        self.assertIn("taxonomy_membership:node/Team%7CME->class/T-PUMP",
                      [e["id"] for e in view["edges"]])
        first = neighbors(self.graph, "node/Plant%7CArea", depth=2, direction="both",
                          types=taxonomy_types, limit=3, offset=0)
        second = neighbors(self.graph, "node/Plant%7CArea", depth=2, direction="both",
                           types=taxonomy_types, limit=3, offset=3)
        self.assertEqual(first, queries["taxonomy_page_1"])
        self.assertEqual(second, queries["taxonomy_page_2"])
        self.assertEqual(first["reasons"], ["node_limit", "depth_limit"])
        self.assertEqual(first["next_offset"], 3)
        self.assertIsNone(second["next_offset"])
        depth = neighbors(self.graph, "class/T-PUMP", depth=1, direction="both",
                          types=["taxonomy_membership", "taxonomy_node_parent"])
        self.assertEqual(depth, queries["depth_limit"])
        self.assertEqual(depth["reasons"], ["depth_limit"])

        path = find_path(self.graph, "class/T-CHILD", "node/Plant%7CArea%7CWater",
                         directed=False)
        self.assertEqual(path, queries["path_undirected"])
        self.assertIsNone(find_path(self.graph, "class/T-CHILD",
                                    "node/Plant%7CArea%7CWater", directed=True))
        cross = find_path(self.graph, "node/Team%7CME", "node/Plant%7CArea%7CWater",
                          directed=False)
        self.assertEqual(cross, queries["path_shortest_between_taxonomies"])
        self.assertEqual(cross["length"], 2)
        self.assertIsNone(find_path(self.graph, "node/Team%7CME", "node/Plant%7CArea%7CWater",
                                    directed=False, max_depth=1))
        self.assertEqual(find_path(self.graph, "node/Team%7CME", "node/Plant%7CArea%7CWater",
                                   directed=False, max_depth=2), cross)
        self.assertEqual(find_path(self.graph, "class/T-PUMP", "class/T-PUMP"),
                         {"nodes": ["class/T-PUMP"], "edges": [], "length": 0})

    def test_query_refusals(self):
        with self.assertRaises(GraphError) as caught:
            neighbors(self.graph, "class/MISSING")
        self.assertEqual(caught.exception.code, "NODE_NOT_FOUND")
        with self.assertRaises(GraphError) as caught:
            neighbors(self.graph, "class/T-PUMP", types=["invented"])
        self.assertEqual(caught.exception.code, "UNKNOWN_RELATION")
        for kwargs in (dict(depth=0), dict(depth=9), dict(direction="up"),
                       dict(limit=-1), dict(offset=-1)):
            with self.assertRaises(GraphError):
                neighbors(self.graph, "class/T-PUMP", **kwargs)
        with self.assertRaises(GraphError) as caught:
            find_path(self.graph, "class/MISSING", "class/T-PUMP")
        self.assertEqual(caught.exception.code, "NODE_NOT_FOUND")
        self.assertIsNone(find_path(self.graph, "class/T-PUMP", "class/T-CHILD",
                                    max_depth=0))
        edge_limited = neighbors(self.graph, "node/Plant%7CArea", depth=2,
                                 direction="both",
                                 types=["taxonomy_membership", "taxonomy_node_parent",
                                        "taxonomy_default"],
                                 limit=100, edge_limit=1)
        self.assertIn("edge_limit", edge_limited["reasons"])
        self.assertEqual(edge_limited["counts"]["edges_shown"], 1)

    def test_versions_and_language_do_not_change_data(self):
        again = project(self.model, self.catalog, project=self.data["id"],
                        revision="R1", checksum=self.data["checksum"],
                        state=self.data["state"])
        self.assertEqual(json.dumps(again, ensure_ascii=False, sort_keys=True),
                         json.dumps(self.graph, ensure_ascii=False, sort_keys=True))
        with using_language("ru"):
            russian = project(self.model, self.catalog, project=self.data["id"],
                              revision="R1", checksum=self.data["checksum"],
                              state=self.data["state"])
        self.assertEqual(json.dumps(russian, ensure_ascii=False, sort_keys=True),
                         json.dumps(self.graph, ensure_ascii=False, sort_keys=True))
        self.assertEqual(canonical(self.graph),
                         self.expected["versions"]["R1"]["projection_sha256"])

        next_revision = self.expected["versions"]["R2"]
        r2 = project(self.model, self.catalog, project=self.data["id"],
                     revision=next_revision["revision"],
                     checksum=next_revision["checksum"], state=next_revision["state"])
        self.assertTrue(all(node["revision"] == "R2" for node in r2["nodes"]))
        self.assertTrue(all(edge["revision"] == "R2" for edge in r2["edges"]))
        r1_keys = {(n["kind"], n["key"]): n for n in self.graph["nodes"]
                   if n["kind"] != "revision"}
        r2_keys = {(n["kind"], n["key"]): n for n in r2["nodes"]
                   if n["kind"] != "revision"}
        self.assertEqual(set(r2_keys), set(r1_keys))
        self.assertEqual([n["key"] for n in r2["nodes"] if n["kind"] == "revision"], ["R2"])
        self.assertEqual(r2["nodes"][[n["id"] for n in r2["nodes"]].index("project/ST02-GRAPH")]["status"],
                         "review")
        self.assertEqual(r2["nodes"][[n["id"] for n in r2["nodes"]].index("revision/R2")]["key"], "R2")
        self.assertEqual({e["type"] for e in r2["edges"]},
                         {e["type"] for e in self.graph["edges"]})

    def test_permission_matrix(self):
        for case in self.expected["permissions"]:
            with self.subTest(case=case):
                editor = RelationEditor(case["role"], case["state"], None, None)
                if case["expected"] == "PERMISSION_DENIED":
                    with self.assertRaises(GraphError) as caught:
                        editor.require_edit()
                    self.assertEqual(caught.exception.code, "PERMISSION_DENIED")
                else:
                    editor.require_edit()
        folder = Path(__file__).resolve().parents[2] / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            store = ProjectStore(temp)
            p = store.create("Permission fixture")
            with store.edit_classes(p) as w:
                pump = w.create("tag", "PUMP", "Pump")
                child = w.create("tag", "CPMP", "Child")
                equip = w.create("equipment", "PUMP", "Unit")
            p = store.open(p.id)
            before = p.generation
            model, catalog = store.read_standard(p.id), store.read_classes(p.id)
            denied = RelationEditor("reader", "draft", model, catalog)
            with self.assertRaises(GraphError), store.edit_classes(p) as w:
                denied.connect(w, child.id, equip.id)
            self.assertEqual(store.open(p.id).generation, before)
            allowed = RelationEditor("editor", "returned", model, catalog)
            with store.edit_classes(store.open(p.id)) as w:
                link = allowed.connect(w, child.id, equip.id)
                self.assertEqual((link.tag_id, link.equipment_id), (child.id, equip.id))
            self.assertEqual(len(store.read_classes(p.id).installations), 1)

    def test_domain_refusals(self):
        folder = Path(__file__).resolve().parents[2] / ".local/tmp"
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            store = ProjectStore(temp)
            p = store.create("Refusal fixture")
            with store.edit_classes(p) as w:
                pump = w.create("tag", "PUMP", "Pump")
                child = w.create("tag", "CPMP", "Child", pump.id)
                equip = w.create("equipment", "PUMP", "Unit")
                w.connect(pump.id, equip.id)
            p = store.open(p.id)
            classes = store.read_classes(p.id).classes
            names = {
                "T-PUMP": next(c.id for c in classes if c.role == "tag" and c.code == "PUMP"),
                "T-CHILD": next(c.id for c in classes if c.role == "tag" and c.code == "CPMP"),
                "E-PUMP": next(c.id for c in classes if c.role == "equipment"),
            }
            for case in self.expected["refusals"]:
                with self.subTest(case=case):
                    p = store.open(p.id)
                    model, catalog = store.read_standard(p.id), store.read_classes(p.id)
                    editor = RelationEditor("editor", "draft", model, catalog)
                    with self.assertRaises(Exception) as caught:
                        with store.edit_classes(p) as w:
                            if case["action"] == "connect":
                                editor.connect(w, names.get(case["tag"], case["tag"]),
                                               names.get(case["equipment"], case["equipment"]))
                            else:
                                editor.set_parent(w, names[case["class"]],
                                                  names[case["parent"]])
                    self.assertIn(case["reason"], str(caught.exception))
