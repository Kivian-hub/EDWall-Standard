"""Canonical graph projection, navigation and guarded relation editing.

The projection is a read-only view of one project revision. It never
translates project data, never depends on the UI language and never writes to
the project store. Relation changes go through the existing class/register
domain layer after an explicit permission check.
"""
from collections import deque
from urllib.parse import quote

from src.model.standard import LEVELS

CONTRACT = "soma.graph/1"

CATEGORIES = (
    "class_inheritance",
    "taxonomy",
    "functional_physical_document",
    "types_cardinality",
    "properties_assignments",
    "dictionaries_units",
    "tag_document_templates",
    "groups_rules",
    "code_mappings",
    "external_sources",
    "versions_compositions",
)


class GraphError(ValueError):
    """Stable refusal for graph queries, permissions and relation edits."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _r(kind, category, storage, role, reverse, source_kind, target_kind,
       cardinality=("many", "many"), inherited="none", projected=True,
       note=""):
    return dict(type=kind, category=category, storage=storage, direction="directed",
                forward=role, reverse=reverse, from_kind=source_kind, to_kind=target_kind,
                cardinality={"out": cardinality[0], "in": cardinality[1]},
                inheritance=inherited, projected=projected, note=note)


# Inventory of relation-like data found in the 9fa9e3b model and class store.
# Supported relations are projected; every other found relation has an explicit
# decision and reason below.
RELATIONS = {
    "version_revision": _r("version_revision", "versions_compositions", "project revision",
                           "Revision", "Project", "project", "revision", ("one", "many")),
    "project_base": _r("project_base", "versions_compositions", "model.basis",
                       "Base", "Project", "revision", "external_source", ("many", "one")),
    "attribute_successor": _r("attribute_successor", "versions_compositions", "model.successors",
                              "Replacement", "Replaced by", "attribute", "attribute", ("one", "one")),
    "attribute_layer": _r("attribute_layer", "versions_compositions", "model.layers",
                          "Layer", "Attributes", "attribute", "layer", ("many", "many")),
    "class_parent": _r("class_parent", "class_inheritance", "catalog.parents",
                       "Parent", "Subclass", "class", "class", ("one", "many")),
    "installation": _r("installation", "functional_physical_document", "catalog.installations",
                       "Installed on", "Functional position", "class", "class", ("many", "many"),
                       note="tag class to equipment class; draft pairs are editable"),
    "document_requirement": _r("document_requirement", "functional_physical_document",
                               "model.documents", "Requires document", "Required for",
                               "class", "class", ("many", "many"), inherited="propagate"),
    "association_target": _r("association_target", "types_cardinality",
                             "definitions property.relation/targets", "Association target",
                             "Referenced by", "class", "class", ("many", "many")),
    "taxonomy_membership": _r("taxonomy_membership", "taxonomy", "definitions membership",
                              "Class", "Taxonomies", "taxonomy_node", "class", ("many", "many")),
    "taxonomy_node_parent": _r("taxonomy_node_parent", "taxonomy", "definitions node.Parent",
                               "Parent", "Child node", "taxonomy_node", "taxonomy_node",
                               ("one", "many")),
    "taxonomy_default": _r("taxonomy_default", "taxonomy", "definitions default",
                           "Default for", "Defaults from", "taxonomy_node", "attribute",
                           ("many", "many")),
    "property_assignment": _r("property_assignment", "properties_assignments",
                              "definitions property", "Permissible attribute", "Classes",
                              "class", "attribute", ("many", "many")),
    "requirement": _r("requirement", "properties_assignments", "model.requirements",
                      "Requirement", "Required by class", "class", "attribute",
                      ("many", "many"), inherited="propagate"),
    "tag_binding": _r("tag_binding", "properties_assignments", "model.bindings",
                      "Tag attribute", "Tagged classes", "class", "attribute", ("many", "many")),
    "discipline_assignment": _r("discipline_assignment", "properties_assignments",
                                "model.assignments.discipline", "Discipline", "Attributes",
                                "attribute", "discipline", ("many", "many")),
    "source_assignment": _r("source_assignment", "properties_assignments",
                            "model.assignments.source", "Data source", "Attributes",
                            "attribute", "datasource", ("many", "many")),
    "attribute_measure": _r("attribute_measure", "dictionaries_units",
                            "definitions attribute/property.measure", "Quantity", "Attributes",
                            "attribute", "measure", ("one", "many")),
    "attribute_unit": _r("attribute_unit", "dictionaries_units",
                         "definitions attribute/property.unit", "Unit", "Attributes",
                         "attribute", "unit", ("many", "many")),
    "attribute_unit_symbol": _r("attribute_unit_symbol", "dictionaries_units",
                                "model.attributes.unit legacy symbol", "Legacy unit symbol",
                                "Legacy attributes", "attribute", "unit_symbol", ("many", "many"),
                                note="legacy display string retained for compatibility with migrated unit IDs"),
    "measure_unit": _r("measure_unit", "dictionaries_units", "definitions allowed",
                       "Allowed unit", "Quantity", "measure", "unit", ("many", "many")),
    "attribute_dictionary": _r("attribute_dictionary", "dictionaries_units",
                               "definitions attribute/property.enumeration", "Dictionary",
                               "Attributes", "attribute", "enumeration", ("many", "many")),
    "dictionary_item": _r("dictionary_item", "dictionaries_units", "definitions item.Parent",
                          "Parent dictionary", "Dictionary items", "item", "definition",
                          ("many", "many")),
    "mask_assignment": _r("mask_assignment", "tag_document_templates", "model.nominations",
                          "Mask", "Assigned classes", "class", "rule", ("many", "many"),
                          inherited="nearest"),
    "rule_block": _r("rule_block", "tag_document_templates", "model.rules order",
                     "Block", "Mask occurrences", "rule", "block", ("many", "many")),
    "block_attribute": _r("block_attribute", "tag_document_templates", "model.blocks",
                          "Attribute", "Blocks", "block", "attribute", ("many", "many")),
    "naming_assignment": _r("naming_assignment", "tag_document_templates", "definitions naming",
                            "Naming template", "Classes", "class", "template", ("many", "many"),
                            inherited="nearest"),
    "template_part": _r("template_part", "tag_document_templates", "definitions occurrence.Template",
                        "Occurrence", "Template", "template", "occurrence", ("many", "many")),
    "part_element": _r("part_element", "tag_document_templates", "definitions occurrence.Element",
                       "Element", "Occurrences", "occurrence", "element", ("many", "many")),
    "schema_namespace": _r("schema_namespace", "groups_rules", "definitions schema.Namespace",
                           "Namespace", "Schemas", "schema", "namespace", ("many", "one")),
    "schema_layout": _r("schema_layout", "groups_rules", "definitions layout.Schema",
                        "Layout", "Schema", "layout", "schema", ("many", "one")),
    "layout_field": _r("layout_field", "groups_rules", "definitions field.Layout",
                       "Field", "Layout", "field", "layout", ("many", "one")),
    "instance_schema": _r("instance_schema", "groups_rules", "definitions instance.Schema",
                          "Schema", "Instances", "instance", "schema", ("many", "many")),
    "instance_target": _r("instance_target", "groups_rules", "definitions instance.Target",
                          "Target class", "Instances", "instance", "class", ("many", "one")),
    "configuration_target": _r("configuration_target", "groups_rules",
                               "definitions formdata.Target", "Configured class", "Configurations",
                               "formdata", "class", ("many", "one")),
    "configuration_instance": _r("configuration_instance", "groups_rules",
                                 "definitions formdata.Instance", "Instance", "Configuration",
                                 "formdata", "instance", ("many", "one")),
    "definition_mapping": _r("definition_mapping", "code_mappings", "definitions mapping",
                             "Code", "Mapping", "object", "convention", ("many", "many")),
    "profile_mapping": _r("profile_mapping", "code_mappings", "model.profiles mappings",
                          "External name", "Profile mappings", "profile", "object",
                          ("many", "many")),
    "class_origin": _r("class_origin", "external_sources", "catalog.classes origin",
                       "Origin", "Classes", "class", "external_source", ("many", "many")),
    "attribute_copy": _r("attribute_copy", "external_sources", "model.basis.copies",
                         "Copied from", "Copied attributes", "attribute", "external_source",
                         ("many", "many")),
    # Found relation-like data that is intentionally not an edge.
    "aspect_code": _r("aspect_code", "groups_rules", "definitions.*.GroupId and aspect fields",
                      "Aspect code", "Owner", "definition", "enumeration", projected=False,
                      note="stored as a dictionary code, not a stable record key; displayed as node metadata until a stable aspect reference exists"),
    "diagnostic_issue": _r("diagnostic_issue", "properties_assignments", "model/diagnostics.py",
                           "Finding", "Subject", "standard", "object", projected=False,
                           note="computed on demand; not stored model identity"),
    "rule_history": _r("rule_history", "versions_compositions", "model.rule_history",
                       "Snapshot", "Rule", "rule", "revision", projected=False,
                       note="historical snapshots for comparison, not current graph edges"),
    "server_event": _r("server_event", "versions_compositions", "adapters/projects.py server_edits",
                       "Change", "Project", "revision", "object", projected=False,
                       note="audit trail; revisions are represented by the explicit revision node"),
    "library_link": _r("library_link", "external_sources", "adapters/library.py link",
                       "Library reference", "Referenced by", "library_record", "library_record",
                       projected=False,
                       note="raw CFIHOS library storage belongs to the library browser; imported project references are projected by their own types"),
    "policy_entry": _r("policy_entry", "groups_rules", "definitions policy", "Policy", "Project",
                       "project", "policy", projected=False,
                       note="key-value validation settings, not a project relation"),
    "composition_metadata": _r("composition_metadata", "versions_compositions",
                               "definitions composition/abstract", "Composition", "Member",
                               "revision", "object", projected=False,
                               note="composition build metadata is represented by the revision and layer nodes"),
    "grant_permission": _r("grant_permission", "properties_assignments", "server access.sqlite",
                           "Permission", "Subject", "user", "project", projected=False,
                           note="security metadata outside project model content"),
    "ui_favourite": _r("ui_favourite", "properties_assignments", "server favourites",
                       "Favourite", "User", "user", "node", projected=False,
                       note="personal view state; never part of project data"),
}

for _entry in RELATIONS.values():
    if _entry["category"] not in CATEGORIES:
        raise RuntimeError("Unknown graph category: " + _entry["category"])

DEFINITION_GROUPS = {
    "measure", "unit", "allowed", "enumeration", "item", "taxonomy", "node",
    "membership", "default", "namespace", "schema", "layout", "field",
    "instance", "formdata", "mapping", "convention", "culture", "translation",
    "level", "cycle", "gate", "template", "element", "occurrence", "naming",
    "attribute", "property", "class",
}
EXCLUDED_DEFINITIONS = {"policy", "composition", "abstract"}
NODE_GROUPS = DEFINITION_GROUPS - {"membership", "default", "allowed", "mapping",
                                   "property", "naming"}


def _quote(value):
    return quote(str(value), safe="")


def _node(kind, key, *, code="", title="", role="", source="", revision="",
          status="", layer=""):
    return dict(id=f"{kind}/{_quote(key)}", kind=kind, key=str(key), code=code,
                title=title or code or str(key), role=role, source=source,
                revision=revision, status=status, layer=layer)


def _definition_id(key):
    group, _, rest = key.partition("/")
    return f"{group}/{_quote(rest)}"


def _reference_id(ref):
    if not isinstance(ref, str) or "/" not in ref:
        return None
    group, rest = ref.split("/", 1)
    if group == "class":
        return "class/" + _quote(rest)
    if group == "attribute":
        return "attribute/" + _quote(rest)
    return _definition_id(ref)


class _Builder:
    def __init__(self, model, catalog, project, revision, checksum, state, registry=None):
        self.model, self.catalog = model, catalog
        self.registry = registry
        self.project = project or "local"
        self.revision = revision
        self.checksum = checksum
        self.state = state
        self.nodes = {}
        self.edges = {}

    def add_node(self, node):
        if node["id"] not in self.nodes:
            self.nodes[node["id"]] = node
        return node["id"]

    def add_edge(self, kind, source, target, *, source_name="", inherited=False,
                 direct=True, owner="", stage="", position=None, layer="", value=""):
        if source not in self.nodes or target not in self.nodes:
            return None
        spec = RELATIONS[kind]
        edge_id = f"{kind}:{source}->{target}"
        if stage:
            edge_id += f"@{stage}"
        if position is not None:
            edge_id += f"#{position}"
        if owner and inherited:
            edge_id += f"~{owner}"
        if value and kind == "definition_mapping":
            edge_id += f"={_quote(value)}"
        if edge_id in self.edges:
            return edge_id
        self.edges[edge_id] = dict(
            id=edge_id, type=kind, category=spec["category"],
            **{"from": source}, to=target, direction=spec["direction"],
            role=spec["forward"], reverse_role=spec["reverse"],
            source=source_name or "PROJECT", revision=self.revision,
            inherited=bool(inherited), direct=bool(direct),
            owner=owner or ("" if not inherited else source),
            cardinality=dict(spec["cardinality"]),
            stage=stage or None, position=position, layer=layer or None,
            value=value or None,
        )
        return edge_id

    def node(self, kind, key, **fields):
        fields.setdefault("revision", self.revision)
        return self.add_node(_node(kind, key, **fields))

    def link_stable_unit(self, key, attribute):
        """Connect a legacy attribute to its stable unit and quantity IDs."""
        spec = self.registry.properties_by_attribute.get(attribute.code) if self.registry else None
        if spec is None or spec.preferred_unit_id not in self.registry.units:
            return
        unit = self.registry.units[spec.preferred_unit_id]
        kind = self.registry.kinds[spec.quantity_kind_id]
        measure_id = self.node("measure", kind.id, code=kind.code, title=kind.name_en,
                               source=kind.origin,
                               status="retired" if kind.status != "active" else "")
        for unit_id in spec.allowed_units:
            allowed = self.registry.units[unit_id]
            node_id = self.node("unit", allowed.id, code=allowed.code, title=allowed.symbol,
                                source=allowed.origin,
                                status="retired" if allowed.status != "active" else "")
            self.add_edge("measure_unit", measure_id, node_id, source_name=allowed.origin)
        self.add_edge("attribute_measure", f"attribute/{_quote(key)}", measure_id,
                      source_name="units.properties")
        self.add_edge("attribute_unit", f"attribute/{_quote(key)}", f"unit/{_quote(unit.id)}",
                      source_name="units.properties", value=unit.symbol)

    def build(self):
        self._metadata()
        self._classes()
        self._attributes()
        definitions = self._definitions()
        self._definition_edges(definitions)
        parents = dict(self.catalog.parents)
        self._naming(definitions, parents)
        self._masks(parents)
        self._requirements(parents)
        self._mappings()
        return {
            "contract": CONTRACT,
            "revision": {"project": self.project, "revision": self.revision,
                         "checksum": self.checksum, "state": self.state},
            "nodes": [self.nodes[key] for key in sorted(self.nodes)],
            "edges": [self.edges[key] for key in sorted(self.edges)],
        }

    def _metadata(self):
        m = self.model
        project_id = self.node("project", self.project, code="", title=self.project,
                               source="", status=self.state)
        revision_id = self.node("revision", self.revision, code=self.revision,
                                title=self.revision, source=self.project,
                                status=self.state)
        self.add_edge("version_revision", project_id, revision_id,
                      source_name=self.project, value=self.revision)

        # Terms and project metadata.
        for key, name in sorted(m.stages.items()):
            self.node("stage", key, code=key, title=name)
        for key, name in sorted(m.disciplines.items()):
            self.node("discipline", key, code=key, title=name)
        for key, name in sorted(m.sources.items()):
            self.node("datasource", key, code=key, title=name)
        for key, block in sorted(m.blocks.items()):
            self.node("block", key, code=key, title=block.name)
        for key, rule in sorted(m.rules.items()):
            self.node("rule", key, code=key, title=rule["name"])
        for name in sorted(m.profiles):
            self.node("profile", name, code=name, title=name)

        # Layer and external source nodes.
        basis = m.basis or {}
        if basis.get("id"):
            key = f"{basis['id']}@{basis.get('version', '')}"
            source_id = self.node("external_source", key, code=str(basis.get("version", "")),
                                  title=str(basis.get("name", basis["id"])),
                                  source=str(basis["id"]))
            self.add_edge("project_base", revision_id, source_id, source_name=str(basis["id"]),
                          value=str(basis.get("version", "")))
        used_layers = {"base", "project"}
        for chain in m.layers.values():
            used_layers.update(level for level in chain if level in LEVELS)
        for level in (item for item in LEVELS if item in used_layers):
            if level == "base" and basis:
                source = str(basis.get("id", "local"))
            elif level == "project":
                source = self.project
            else:
                source = level
            self.node("layer", level, code=level, title=level, source=source)

    def _classes(self):
        cat = self.catalog
        # Classes and installations.
        for c in cat.classes:
            changed = c.change is not None
            self.node("class", c.id, code=c.code, title=c.name, role=c.role,
                      source=f"{c.origin.source} {c.origin.version}",
                      status="modified" if changed else
                      "derived" if c.origin.source == "CFIHOS" else "")
        class_by_id = {c.id: c for c in cat.classes}
        for child, parent in cat.parents:
            c = class_by_id.get(child)
            src = f"{c.origin.source} {c.origin.version}" if c else "PROJECT"
            self.add_edge("class_parent", f"class/{_quote(child)}", f"class/{_quote(parent)}",
                          source_name=src)
        for link in cat.installations:
            self.add_edge("installation", f"class/{_quote(link.tag_id)}",
                          f"class/{_quote(link.equipment_id)}",
                          source_name=f"{link.origin.source} {link.origin.version}",
                          value=link.origin.record_id)
        for c in cat.classes:
            if c.origin.source == "PROJECT":
                continue
            key = f"{c.origin.source}@{c.origin.version}"
            node_id = self.node("external_source", key, code=c.origin.version,
                                title=f"{c.origin.source} {c.origin.version}",
                                source=c.origin.source)
            self.add_edge("class_origin", f"class/{_quote(c.id)}", node_id,
                          source_name=c.origin.source, value=c.origin.record_id)

    def _attributes(self):
        m = self.model
        basis = m.basis or {}
        # Attributes.
        for key, a in sorted(m.attributes.items()):
            chain = m.layers.get(key, {})
            active = next((level for level in reversed(LEVELS) if level in chain), "")
            if active:
                source = {"base": str(basis.get("id", "local")),
                          "project": self.project}.get(active, active)
            else:
                source = "PROJECT"
            self.node("attribute", key, code=a.code, title=a.ru, source=source,
                      status="modified" if active and active != "base" else "",
                      layer=active)
            for level in LEVELS:
                if level in chain:
                    row = chain[level]
                    self.add_edge("attribute_layer", f"attribute/{_quote(key)}",
                                  f"layer/{_quote(level)}", source_name=level,
                                  layer=level, value=row.get("reason", ""))
            if a.unit:
                # Legacy display symbol. Stable unit refs are projected from definitions.
                self.node("unit_symbol", a.unit, code=a.unit, title=a.unit,
                          source="LEGACY", status="legacy")
                self.add_edge("attribute_unit_symbol", f"attribute/{_quote(key)}",
                              f"unit_symbol/{_quote(a.unit)}", source_name="model.attributes",
                              value=a.unit)
                self.link_stable_unit(key, a)
            copy = (basis.get("copies") or {}).get(key)
            if copy:
                src_key = f"{copy.get('source', 'CFIHOS')}@{copy.get('version', '')}"
                src_id = self.node("external_source", src_key, code=str(copy.get("version", "")),
                                   title=f"{copy.get('source', 'CFIHOS')} {copy.get('version', '')}",
                                   source=str(copy.get("source", "CFIHOS")))
                self.add_edge("attribute_copy", f"attribute/{_quote(key)}", src_id,
                              source_name=str(copy.get("source", "CFIHOS")),
                              value=str(copy.get("uid", "")))

    def _definitions(self):
        m = self.model
        # Definitions.
        definitions = {}
        for key in sorted(m.definitions):
            row = m.definitions[key]
            if "/" not in key:
                continue
            group = key.split("/", 1)[0]
            if group in EXCLUDED_DEFINITIONS or group not in DEFINITION_GROUPS:
                continue
            definitions[key] = row
            if group not in NODE_GROUPS:
                continue
            status = "retired" if row.get("Obsolete") == "true" else ""
            self.node(group, key.split("/", 1)[1], code=row.get("Id", key),
                      title=row.get("Name") or row.get("Symbol") or row.get("Id") or key,
                      role=row.get("Role", ""), source=row.get("Source", ""), status=status)
        return definitions

    def _definition_edges(self, definitions):
        def target_exists(node_id):
            return node_id is not None and node_id in self.nodes

        for key, row in definitions.items():
            group, rest = key.split("/", 1)
            node_id = _definition_id(key)
            source_name = row.get("Source", "PROJECT") or "PROJECT"
            if group == "node" and row.get("Parent"):
                self.add_edge("taxonomy_node_parent", node_id, _reference_id(row["Parent"]),
                              source_name=source_name)
            if group == "membership":
                target = _reference_id(row.get("Target", ""))
                node = _reference_id(row.get("Node", ""))
                if target_exists(node) and target_exists(target):
                    self.add_edge("taxonomy_membership", node, target, source_name=source_name)
            if group == "default":
                target = _reference_id(row.get("Target", ""))
                node = _reference_id(row.get("Node", ""))
                if target_exists(node) and target_exists(target):
                    value = row.get("Value") or row.get("Unit") or ""
                    self.add_edge("taxonomy_default", node, target, source_name=source_name,
                                  value=value)
            if group == "mapping":
                target = _reference_id(row.get("Target", ""))
                convention = _reference_id(row.get("Convention", ""))
                if target_exists(target) and target_exists(convention):
                    self.add_edge("definition_mapping", target, convention,
                                  source_name=source_name, value=row.get("Code", ""))
            if group in ("attribute", "property"):
                attr_id = rest if group == "attribute" else rest.split("/")[-1]
                attr = f"attribute/{_quote(attr_id)}"
                if not target_exists(attr):
                    continue
                if row.get("measure"):
                    ref = _reference_id(row["measure"])
                    if target_exists(ref):
                        self.add_edge("attribute_measure", attr, ref, source_name=source_name)
                if row.get("unit"):
                    ref = _reference_id(row["unit"])
                    if target_exists(ref):
                        self.add_edge("attribute_unit", attr, ref, source_name=source_name)
                if row.get("enumeration"):
                    ref = _reference_id(row["enumeration"])
                    if target_exists(ref):
                        self.add_edge("attribute_dictionary", attr, ref, source_name=source_name)
            if group == "allowed":
                measure = _reference_id(row.get("Measure", ""))
                unit = _reference_id(row.get("Unit", ""))
                if target_exists(measure) and target_exists(unit):
                    self.add_edge("measure_unit", measure, unit, source_name=source_name)
            if group == "item" and row.get("Parent"):
                parent = _reference_id(row["Parent"])
                if target_exists(parent):
                    self.add_edge("dictionary_item", node_id, parent, source_name=source_name)
            if group == "property":
                owner = rest.split("/")[0]
                attr_id = rest.split("/")[-1]
                class_id, attr = f"class/{_quote(owner)}", f"attribute/{_quote(attr_id)}"
                if target_exists(class_id) and target_exists(attr):
                    self.add_edge("property_assignment", class_id, attr, source_name=source_name)
                    if row.get("relation"):
                        for target in row.get("targets", ()):
                            target_id = f"class/{_quote(target)}"
                            if target_exists(target_id):
                                edge_id = self.add_edge("association_target", class_id, target_id,
                                                        source_name=source_name)
                                if edge_id and edge_id in self.edges:
                                    self.edges[edge_id]["role"] = row["relation"]
                                    self.edges[edge_id]["reverse_role"] = "Referenced by"
            if group == "schema" and row.get("Namespace"):
                parent = _reference_id(row["Namespace"])
                if target_exists(parent):
                    self.add_edge("schema_namespace", node_id, parent, source_name=source_name)
            if group == "layout" and row.get("Schema"):
                parent = _reference_id(row["Schema"])
                if target_exists(parent):
                    self.add_edge("schema_layout", node_id, parent, source_name=source_name)
            if group == "field" and row.get("Layout"):
                parent = _reference_id(row["Layout"])
                if target_exists(parent):
                    self.add_edge("layout_field", node_id, parent, source_name=source_name)
            if group == "instance":
                if row.get("Schema"):
                    parent = _reference_id(row["Schema"])
                    if target_exists(parent):
                        self.add_edge("instance_schema", node_id, parent, source_name=source_name)
                if row.get("Target"):
                    parent = _reference_id(row["Target"])
                    if target_exists(parent):
                        self.add_edge("instance_target", node_id, parent, source_name=source_name)
            if group == "formdata":
                if row.get("Target"):
                    parent = _reference_id(row["Target"])
                    if target_exists(parent):
                        self.add_edge("configuration_target", node_id, parent,
                                      source_name=source_name)
                if row.get("Instance"):
                    parent = _reference_id(row["Instance"])
                    if target_exists(parent):
                        self.add_edge("configuration_instance", node_id, parent,
                                      source_name=source_name)
            if group == "occurrence":
                template = _reference_id(row.get("Template", ""))
                element = _reference_id(row.get("Element", ""))
                if target_exists(template):
                    order = row.get("SortOrder")
                    self.add_edge("template_part", template, node_id, source_name=source_name,
                                  position=order if isinstance(order, int) else None)
                if target_exists(element):
                    self.add_edge("part_element", node_id, element, source_name=source_name)

    def _naming(self, definitions, parents):
        cat = self.catalog
        # Naming assignments: direct links plus nearest inherited links.
        naming_links = {}
        for key, row in definitions.items():
            if key.startswith("naming/"):
                target, template = row.get("Target", ""), row.get("Template", "")
                if target.startswith("class/") and template:
                    naming_links.setdefault(target[6:], {})[template] = key
        for owner, templates in sorted(naming_links.items()):
            for template in sorted(templates):
                template_id = _reference_id(template)
                if template_id in self.nodes:
                    self.add_edge("naming_assignment", f"class/{_quote(owner)}",
                                  template_id, source_name="PROJECT", owner=f"class/{_quote(owner)}")
        for c in cat.classes:
            chain, current = [c.id], c.id
            while current in parents and parents[current] not in chain:
                current = parents[current]
                chain.append(current)
            seen_templates = set()
            for owner in chain:
                for template in sorted(naming_links.get(owner, {})):
                    if template in seen_templates:
                        continue
                    seen_templates.add(template)
                    if owner != c.id:
                        template_id = _reference_id(template)
                        if template_id in self.nodes:
                            self.add_edge("naming_assignment", f"class/{_quote(c.id)}",
                                          template_id, source_name="PROJECT",
                                          inherited=True, direct=False,
                                          owner=f"class/{_quote(owner)}")

    def _masks(self, parents):
        m, cat = self.model, self.catalog
        # Tagging masks and bindings.
        for key, row in sorted(m.bindings.items()):
            owner, attr = key.split("/", 1)
            class_id, attr_id = f"class/{_quote(owner)}", f"attribute/{_quote(attr)}"
            if class_id in self.nodes and attr_id in self.nodes:
                self.add_edge("tag_binding", class_id, attr_id, source_name="PROJECT",
                              value="enabled" if row.get("enabled") else "disabled")
        memo = {"parents": parents}
        for c in cat.classes:
            entries, owner = m.effective_masks(cat, c.id, memo)
            class_id = f"class/{_quote(c.id)}"
            inherited = owner != c.id
            for row in entries:
                rule_id = f"rule/{_quote(row['rule'])}"
                if class_id in self.nodes and rule_id in self.nodes:
                    self.add_edge("mask_assignment", class_id, rule_id, source_name="PROJECT",
                                  inherited=inherited, direct=not inherited, owner=f"class/{_quote(owner)}",
                                  **({} if inherited else {"value": row["reason"]}))
        for key, rule in sorted(m.rules.items()):
            rule_id = f"rule/{_quote(key)}"
            for position, block in enumerate(rule["order"], 1):
                block_id = f"block/{_quote(block)}"
                if rule_id in self.nodes and block_id in self.nodes:
                    self.add_edge("rule_block", rule_id, block_id, source_name="PROJECT",
                                  position=position)
        for key, block in sorted(m.blocks.items()):
            if block.attribute:
                attr_id = f"attribute/{_quote(block.attribute)}"
                if attr_id in self.nodes:
                    self.add_edge("block_attribute", f"block/{_quote(key)}", attr_id,
                                  source_name="PROJECT")

    def _requirements(self, parents):
        m, cat = self.model, self.catalog
        # Requirement matrix and assignments.
        for key, row in sorted(m.assignments.items()):
            attr, stage = key.split("/", 1)
            attr_id = f"attribute/{_quote(attr)}"
            if attr_id not in self.nodes:
                continue
            discipline = f"discipline/{_quote(row['discipline'])}"
            datasource = f"datasource/{_quote(row['source'])}"
            if discipline in self.nodes:
                self.add_edge("discipline_assignment", attr_id, discipline,
                              source_name="PROJECT", stage=stage)
            if datasource in self.nodes:
                self.add_edge("source_assignment", attr_id, datasource,
                              source_name="PROJECT", stage=stage)
        direct_requirements = {}
        for key, row in sorted(m.requirements.items()):
            owner, attr, stage = key.split("/", 2)
            class_id, attr_id = f"class/{_quote(owner)}", f"attribute/{_quote(attr)}"
            if class_id in self.nodes and attr_id in self.nodes:
                direct_requirements[key] = row
                self.add_edge("requirement", class_id, attr_id, source_name="PROJECT",
                              stage=stage, value=row["state"], owner=class_id)
        direct_documents = {}
        for key, row in sorted(m.documents.items()):
            owner, doc, stage = key.split("/", 2)
            class_id, doc_id = f"class/{_quote(owner)}", f"class/{_quote(doc)}"
            if class_id in self.nodes and doc_id in self.nodes:
                direct_documents[key] = row
                self.add_edge("document_requirement", class_id, doc_id, source_name="PROJECT",
                              stage=stage, value=row["state"], owner=class_id)
        if m.basis.get("propagate"):
            by_owner_req, by_owner_doc = {}, {}
            for key, row in direct_requirements.items():
                owner, suffix = key.split("/", 1)
                by_owner_req.setdefault(owner, {})[suffix] = row
            for key, row in direct_documents.items():
                owner, suffix = key.split("/", 1)
                by_owner_doc.setdefault(owner, {})[suffix] = row
            for c in cat.classes:
                chain, current = [c.id], c.id
                while current in parents and parents[current] not in chain:
                    current = parents[current]
                    chain.append(current)
                direct_suffixes = by_owner_req.get(c.id, {})
                seen_req = set()
                for ancestor in chain[1:]:
                    for suffix, row in sorted(by_owner_req.get(ancestor, {}).items()):
                        if suffix in direct_suffixes or suffix in seen_req:
                            continue
                        seen_req.add(suffix)
                        attr = suffix.split("/")[0]
                        stage = suffix.split("/", 1)[1]
                        class_id, attr_id = f"class/{_quote(c.id)}", f"attribute/{_quote(attr)}"
                        if class_id in self.nodes and attr_id in self.nodes:
                            self.add_edge("requirement", class_id, attr_id, source_name="PROJECT",
                                          inherited=True, direct=False, stage=stage,
                                          value=row["state"], owner=f"class/{_quote(ancestor)}")
                direct_suffixes = by_owner_doc.get(c.id, {})
                seen_doc = set()
                for ancestor in chain[1:]:
                    for suffix, row in sorted(by_owner_doc.get(ancestor, {}).items()):
                        if suffix in direct_suffixes or suffix in seen_doc:
                            continue
                        seen_doc.add(suffix)
                        doc = suffix.split("/")[0]
                        stage = suffix.split("/", 1)[1]
                        class_id, doc_id = f"class/{_quote(c.id)}", f"class/{_quote(doc)}"
                        if class_id in self.nodes and doc_id in self.nodes:
                            self.add_edge("document_requirement", class_id, doc_id,
                                          source_name="PROJECT", inherited=True, direct=False,
                                          stage=stage, value=row["state"],
                                          owner=f"class/{_quote(ancestor)}")

    def _mappings(self):
        m = self.model
        # Profile mappings.
        for profile, config in sorted(m.profiles.items()):
            profile_id = f"profile/{_quote(profile)}"
            for target, external_name in sorted(config.get("mappings", {}).items()):
                table, _, ident = target.partition("/")
                node_id = None
                if table == "Classes":
                    node_id = f"class/{_quote(ident)}"
                elif table == "Attributes":
                    node_id = f"attribute/{_quote(ident)}"
                elif table in ("Lists", "ListValues"):
                    attr = ident.split(":")[0] if table == "ListValues" else ident
                    node_id = f"attribute/{_quote(attr)}"
                elif table == "Units":
                    candidate = f"unit/{_quote(ident.split('/', 1)[-1])}"
                    if candidate in self.nodes:
                        node_id = candidate
                    else:
                        match = next((n["id"] for n in self.nodes.values()
                                      if n["kind"] == "unit"
                                      and n["title"] in (ident, ident.split('/', 1)[-1])), None)
                        node_id = match
                if node_id and node_id in self.nodes:
                    self.add_edge("profile_mapping", profile_id, node_id,
                                  source_name="PROJECT", value=external_name)

        # Successors.
        for old, new in sorted(m.successors.items()):
            old_id, new_id = f"attribute/{_quote(old)}", f"attribute/{_quote(new)}"
            if old_id in self.nodes and new_id in self.nodes:
                self.add_edge("attribute_successor", old_id, new_id, source_name="PROJECT")


def project(model, catalog, *, project="", revision="R1", checksum="", state="draft",
            registry=None):
    """Return one deterministic, language-independent graph projection."""
    return _Builder(model, catalog, project, revision, checksum, state, registry).build()


def relation_registry():
    """Return a copy of the stable relation registry for UI and QA."""
    return {key: {**value, "cardinality": dict(value["cardinality"])}
            for key, value in RELATIONS.items()}


def _node_map(graph):
    return {node["id"]: node for node in graph["nodes"]}


def _types(graph, types):
    if types is None:
        return None
    if isinstance(types, str):
        types = [types]
    result = set(types)
    unknown = result - set(RELATIONS)
    if unknown:
        raise GraphError("UNKNOWN_RELATION", ", ".join(sorted(unknown)))
    return result


def neighbors(graph, root, *, depth=1, types=None, direction="both",
              limit=100, offset=0, edge_limit=500):
    """Bounded neighbourhood with deterministic BFS order and truncation facts.

    ``direction`` controls traversal only ("out", "in" or "both"). Returned
    edges are all selected-type edges induced by the returned node page.
    """
    if not isinstance(limit, int) or limit < 0 or not isinstance(offset, int) or offset < 0:
        raise GraphError("INVALID_PAGE", "limit and offset must be non-negative integers")
    if not isinstance(depth, int) or not 1 <= depth <= 8:
        raise GraphError("INVALID_DEPTH", "depth must be from 1 to 8")
    if direction not in ("both", "out", "in"):
        raise GraphError("INVALID_DIRECTION", "direction must be both, out or in")
    nodes = _node_map(graph)
    if root not in nodes:
        raise GraphError("NODE_NOT_FOUND", root)
    wanted = _types(graph, types)
    selected = [edge for edge in graph["edges"]
                if wanted is None or edge["type"] in wanted]
    forward, reverse = {}, {}
    for edge in selected:
        forward.setdefault(edge["from"], []).append(edge)
        reverse.setdefault(edge["to"], []).append(edge)

    order = [root]
    seen = {root}
    level = {root: 0}
    queue = deque([root])
    depth_boundary = False
    while queue:
        current = queue.popleft()
        if level[current] >= depth:
            if direction in ("both", "out") and any(
                    edge["to"] not in seen for edge in forward.get(current, ())):
                depth_boundary = True
            if direction in ("both", "in") and any(
                    edge["from"] not in seen for edge in reverse.get(current, ())):
                depth_boundary = True
            continue
        outgoing = []
        if direction in ("both", "out"):
            outgoing.extend(forward.get(current, ()))
        if direction in ("both", "in"):
            outgoing.extend(reverse.get(current, ()))
        outgoing.sort(key=lambda edge: (edge["type"], edge["id"]))
        for edge in outgoing:
            other = edge["to"] if edge["from"] == current else edge["from"]
            if other not in seen:
                seen.add(other)
                level[other] = level[current] + 1
                order.append(other)
                queue.append(other)
    total_nodes = len(order)
    page = order[offset:offset + limit]
    page_set = set(page)
    all_edges = [edge for edge in selected
                 if edge["from"] in page_set and edge["to"] in page_set]
    shown_edges = all_edges[:edge_limit]
    reasons = []
    if len(page) < total_nodes:
        reasons.append("node_limit")
    if len(shown_edges) < len(all_edges):
        reasons.append("edge_limit")
    if depth_boundary:
        reasons.append("depth_limit")
    return {
        "root": root,
        "depth": depth,
        "direction": direction,
        "nodes": [nodes[key] for key in page],
        "edges": shown_edges,
        "counts": {
            "nodes": total_nodes,
            "nodes_shown": len(page),
            "edges": len(all_edges),
            "edges_shown": len(shown_edges),
        },
        "offset": offset,
        "limit": limit,
        "next_offset": offset + len(page) if offset + len(page) < total_nodes else None,
        "truncated": bool(reasons),
        "reasons": reasons,
    }


def find_path(graph, source, target, *, types=None, directed=True, max_depth=12):
    """Shortest deterministic path; ``None`` when no path exists in the bound."""
    if not isinstance(max_depth, int) or max_depth < 0:
        raise GraphError("INVALID_DEPTH", "max_depth must be a non-negative integer")
    nodes = _node_map(graph)
    for node in (source, target):
        if node not in nodes:
            raise GraphError("NODE_NOT_FOUND", node)
    wanted = _types(graph, types)
    adjacency = {}
    for edge in graph["edges"]:
        if wanted is not None and edge["type"] not in wanted:
            continue
        adjacency.setdefault(edge["from"], []).append((edge["to"], edge["id"]))
        if not directed:
            adjacency.setdefault(edge["to"], []).append((edge["from"], edge["id"]))
    for key in adjacency:
        adjacency[key].sort(key=lambda pair: (pair[1], pair[0]))
    if source == target:
        return {"nodes": [source], "edges": [], "length": 0}
    queue = deque([([source], [])])
    seen = {source}
    while queue:
        path_nodes, path_edges = queue.popleft()
        if len(path_edges) >= max_depth:
            continue
        for nxt, edge_id in adjacency.get(path_nodes[-1], ()):
            if nxt in seen:
                continue
            if nxt == target:
                return {"nodes": [*path_nodes, nxt], "edges": [*path_edges, edge_id],
                        "length": len(path_edges) + 1}
            if len(path_edges) + 1 < max_depth:
                seen.add(nxt)
                queue.append(([*path_nodes, nxt], [*path_edges, edge_id]))
    return None


class RelationEditor:
    """Permission-first wrapper around the existing class/register domain layer."""

    def __init__(self, role, state, model, catalog):
        self.role, self.state = role, state
        self.model, self.catalog = model, catalog

    def require_edit(self):
        if self.role != "editor" or self.state not in ("draft", "returned"):
            raise GraphError("PERMISSION_DENIED",
                             f"role {self.role!r} in state {self.state!r} cannot edit relations")

    def connect(self, writer, tag_id, equipment_id):
        self.require_edit()
        return writer.connect(tag_id, equipment_id)

    def disconnect(self, writer, link_id):
        self.require_edit()
        writer.disconnect(link_id)

    def set_parent(self, writer, class_id, parent_id):
        self.require_edit()
        writer.set_parent(class_id, parent_id)

    def edit_register(self, data):
        self.require_edit()
        from src.model import registers
        key = registers.edit(self.model, data)
        self.model.validate_classes(self.catalog)
        return key
