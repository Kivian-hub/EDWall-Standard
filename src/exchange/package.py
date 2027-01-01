"""Whole, published standards only. All file formats share these rows."""
from src.i18n import tr
import json

from src.adapters.revisions import publication
from src.exchange.contract import EDWALL, EDWALL_PROFILE, specification, EXTENDED, VERSION, schema_rows, validate
from src.model.profiles import check_profile, digest, settings, value_id
from src.exchange.synapse import mask_assignment_issues
from src.model.standard import LEVELS, number
from src.server.cancel import checkpoint


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def bound(value):
    if not value:
        return None
    num = number(value)
    if abs(num.adjusted()) > 32765:
        raise ValueError(tr('Number exponent outside exchange limits.'))
    return format(num, "f")


class Package:
    def __init__(self, snapshot, destination, version=VERSION):
        self.snapshot = snapshot
        self.model = snapshot.model
        self.version = version
        self.tables = specification(version)["tables"]
        if (version == EDWALL) != (destination == EDWALL_PROFILE):
            raise ValueError(tr('Select EDWall-3D schema 1.1.0 for this destination.'))
        if version != EDWALL:
            from src.exchange.evidence import unsupported_policies
            issues = mask_assignment_issues(self.model, snapshot.catalog, version)
            issues.extend(unsupported_policies(self.model, snapshot.catalog))
            if issues:
                raise ValueError("\n".join(issues))
        if version == VERSION and any(c.role == "general" for c in snapshot.catalog.classes):
            raise ValueError(tr("General classes require an extended schema."))
        if version == VERSION and self.model.definitions.keys() - {"policy"}:
            raise ValueError(tr('Schema 1.0.0 does not support additional definitions: ') +
                             ", ".join(sorted(self.model.definitions.keys() - {"policy"})))
        self.destination = destination
        if version == EDWALL:
            mappings = self.model.profiles.get("Synapse", {}).get("mappings", {})
            self.config = settings(mappings, "ECMAScript", 2048)
        else:
            self.masks = check_profile(self.model, snapshot.catalog, destination)
            self.config = settings(**self.model.profiles[destination])
        if version == EXTENDED and (destination != "Synapse" or self.config["dialect"] != "ECMAScript"):
            raise ValueError(tr("Select ECMAScript and a limit of at most 2048 characters in Profiles."))
        self.revision = snapshot.event.revision
        self.key = digest([snapshot.checksum, destination, version])
        self.rows = {name: [] for name in self.tables}
        self.roles = {c.id: c.role for c in snapshot.catalog.classes}

    def add(self, table, **values):
        spec = self.tables[table]["columns"]
        if "layer_id" in spec:
            values.setdefault("layer_id", "project")
        self.rows[table].append(dict.fromkeys(spec) | values | {"package_id": self.key})

    def layer(self, key, level, name, version, parent=None, checksum=None):
        self.add("Sources", id=key, name=name, version=version, checksum=checksum)
        self.add("Layers", id=key, name=name, level=level, source_id=key, parent_id=parent)

    def change(self, table, key, field, old, new, base, layer, author, reason):
        self.add("Overrides", id=digest([table, key, field, base, layer]), target_table=table,
                 target_id=key, field=field, old_value=old, new_value=new, base_layer_id=base,
                 layer_id=layer, author=author or "Not specified", reason=reason)

    def classes(self):
        cat = self.snapshot.catalog
        sources = {}

        def origin(record):
            o = record.origin
            if o.source == "PROJECT" and o.version == "DRAFT":
                return "project"
            key = digest([o.source, o.version, o.record_id])
            if key not in sources:
                self.layer(key, "base", o.source + " · " + o.record_id, o.version)
                sources[key] = o
            return key

        for c in cat.classes:
            checkpoint()
            layer = origin(c)
            self.add("Classes", id=c.id, role=c.role, code=c.code, name=c.name,
                     status="active", layer_id=layer)
            self.copied("Classes", c.id, c.code)
            if c.change:
                self.change("Classes", c.id, "name", c.original_name, c.name, layer,
                            "project", c.change.author, c.change.reason)
        for child, parent in cat.parents:
            self.add("Hierarchy", id=child, role=self.roles[child], parent_id=parent, child_id=child)
        for link in cat.installations:
            self.add("Relations", id=link.id, from_id=link.tag_id, from_role="tag",
                     to_id=link.equipment_id, to_role="equipment", relation="installed",
                     layer_id=origin(link))

    def copied(self, table, key, code):
        row = self.model.basis.get("copies", {}).get(key)
        if row:
            source = "copy-" + row["uid"]
            self.layer(source, "base", "CFIHOS · " + row["uid"], row["version"], checksum=row["checksum"])
            field = "code" if table == "Classes" else "format"
            self.change(table, key, field, row["code"] if field=="code" else compact(dict(code=row["code"])),
                        code, source, "project", row["author"], "Independent copy from CFIHOS")

    def attributes(self):
        units = {}
        for key, a in self.model.attributes.items():
            checkpoint()
            chain = self.model.layers.get(key, {})
            layer = "project"
            previous = None
            for level in LEVELS:
                if level not in chain:
                    continue
                row = chain[level]
                current = row["value"]
                if previous is not None:
                    for field, attr in (("ru", "name"), ("definition", "definition"),
                                        ("low", "minimum"), ("high", "maximum"),
                                        ("length", "length"), ("unit", "unit_id")):
                        if previous[field] != current[field]:
                            self.change("Attributes", key, attr, previous[field] or None,
                                        current[field] or None, layer, level,
                                        row.get("author"), row["reason"])
                    # Retain the original closed lists, type and translations too.
                    self.change("Attributes", key, "format", compact(previous), compact(current),
                                layer, level, row.get("author"), row["reason"])
                previous, layer = current, level
            if a.unit and a.unit not in units:
                self.add("Units", id=a.unit, symbol=a.unit, name=a.quantity, layer_id=layer)
                units[a.unit] = a.quantity
            if a.values:
                self.add("Lists", id=key, name=a.code, closed=True, layer_id=layer)
                for code, title in a.values.items():
                    self.add("ListValues", id=value_id(key, code), list_id=key, code=code,
                             name=title, status="active", layer_id=layer)
            fmt = dict(code=a.code, kind=a.kind, example=a.example)
            self.copied("Attributes", key, compact(fmt))
            if "datatype" in chain.get("base", {}):
                native = {k: chain["base"][k] for k in ("datatype", "width", "dimension", "picklist")}
                fmt["cfihos"] = native
            restored_quantity = units.get(a.unit, "")
            if not restored_quantity and "cfihos" in fmt:
                restored_quantity = "CFIHOS · " + (fmt["cfihos"]["dimension"] or "Number")
            if self.version != VERSION and a.kind == "decimal" and a.quantity != restored_quantity:
                fmt["quantity"] = a.quantity
            self.add("Attributes", id=key, name=a.ru, definition=a.definition, format=compact(fmt),
                     data_type="decimal" if a.kind == "decimal" else "text",
                     length=int(a.length) if a.length else None, minimum=bound(a.low),
                     maximum=bound(a.high), unit_id=a.unit or None, list_id=key if a.values else None,
                     status="active", layer_id=layer)
            for lang, name, definition in (("ru", a.ru, a.definition), ("en", a.en, a.english)):
                if name or definition:
                    self.add("Translations", id=key + lang, target_table="Attributes", target_id=key,
                             language=lang, name=name, definition=definition, layer_id=layer)

    def expanded(self, rows):
        if not self.model.basis.get("propagate"):
            return rows
        by_class = {}
        for key, row in rows.items():
            obj, rest = key.split("/", 1)
            by_class.setdefault(obj, {})[rest] = row
        result = rows.copy()
        parents = dict(self.snapshot.catalog.parents)
        for child in parents:
            owner = parents[child]
            while owner:
                for suffix, row in by_class.get(owner, {}).items():
                    result.setdefault(child + "/" + suffix, dict(row, inherited=owner))
                owner = parents.get(owner)
        return result

    def requirements(self):
        m = self.model
        for key, name in m.stages.items():
            self.add("Stages", id=key, name=name)
        for key, name in m.disciplines.items():
            self.add("Disciplines", id=key, name=name)
        if any("/".join(k.split("/")[1:]) not in m.assignments for k in m.requirements):
            self.add("Disciplines", id="@unassigned", name="Not assigned")
        for key, row in self.expanded(m.requirements).items():
            obj, attr, stage = key.split("/")
            assignment = row.get("assignment", m.assignments.get(attr + "/" + stage, {}))
            self.add("Requirements", id=key, class_id=obj, role=self.roles[obj],
                     attribute_id=attr, stage_id=stage, state=row["state"],
                     discipline_id=assignment.get("discipline", "@unassigned"),
                     data_source=m.sources.get(assignment.get("source")),
                     format=compact({**row.get("rdl", row.get("copied", {})), "inherited": row.get("inherited")})
                     if "rdl" in row or "copied" in row or "inherited" in row else None)
            self.change("Requirements", key, "state", None, row["state"], "project", "project",
                        row.get("author"), row["reason"])
        if m.bindings:
            self.add("Stages", id="@tag", name="Tagging · outside stages")
            self.add("Disciplines", id="@tag", name="Tagging")
        for key, row in m.bindings.items():
            obj, attr = key.split("/")
            codes = row["codes"]
            self.add("Requirements", id=key, class_id=obj, role=self.roles[obj],
                     attribute_id=attr, stage_id="@tag", discipline_id="@tag",
                     state="required" if row["enabled"] else "notApplicable",
                     fixed_value=codes[0] if len(codes) == 1 else None, format=compact(row))
        for key, row in self.expanded(m.documents).items():
            obj, doc, stage = key.split("/")
            self.add("DocumentRequirements", id=key, class_id=obj, role=self.roles[obj],
                     document_id=doc, stage_id=stage, state=row["state"], condition=compact(row))

    def rules(self):
        m = self.model
        for key, item in m.rules.items():
            self.add("Rules", id=key, name=item["name"])
            for i, block in enumerate(item["order"], 1):
                self.add("RuleBlocks", id=f"{key}/{i}", rule_id=key, position=i, block_id=block)
        for key, b in m.blocks.items():
            self.add("Blocks", id=key, name=b.name, attribute_id=b.attribute or None, regex=b.regex or None)
        if self.version == EDWALL:
            from src.exchange.edwall import projected_masks
            positions = {}
            masks, limitations = projected_masks(m, self.snapshot.catalog)
            for obj, rule, owner, mask in masks:
                position = positions[obj] = positions.get(obj, 0) + 1
                issue = limitations.get((obj, rule))
                self.add("ClassRules", id=f"{obj}/{rule}", class_id=obj, role=self.roles[obj], rule_id=rule,
                         assigned_at_id=owner, position=position, expression=None if issue else mask.expression,
                         limitation=issue, dialect="ECMAScript", match_mode="full", case_sensitive=True)
        else:
            for obj, (rule, owner, mask) in self.masks.items():
                self.add("ClassRules", id=obj, class_id=obj, role=self.roles[obj], rule_id=rule,
                         assigned_at_id=owner, expression=mask.expression, dialect=self.config["dialect"],
                         match_mode="full", case_sensitive=True)
        for target, name in self.config["mappings"].items():
            table, key = target.split("/", 1)
            self.add("Mappings", id=target, target_table=table, target_id=key, external_name=name)

    def assemble(self):
        checkpoint()
        basis = self.model.basis if self.model.basis.get("id") else {}
        self.layer("base", "base", (basis["name"] + " · " + basis["id"]) if basis else "Local base",
                   str(basis.get("version", self.revision)), checksum=digest({k: v["base"] for k, v in self.model.layers.items()}) if basis else None)
        parent = "base"
        if any("corporate" in chain for chain in self.model.layers.values()):
            self.layer("corporate", "corporate", "Corporate", self.revision, parent)
            parent = "corporate"
        self.layer("customer", "customer", "Customer", self.revision, parent)
        self.layer("project", "project", self.snapshot.project, self.revision, "customer",
                   self.snapshot.checksum)
        self.classes()
        checkpoint()
        self.attributes()
        checkpoint()
        self.requirements()
        checkpoint()
        self.rules()
        checkpoint()
        if self.version == EXTENDED:
            from src.exchange.extended import project
            for table, rows in project(self.model, self.snapshot.catalog, self.config["limit"]).items():
                checkpoint()
                for row in rows:
                    self.add(table, **row)
        if self.version == EDWALL:
            from src.exchange.edwall import snapshot_rows
            for row in snapshot_rows(self.snapshot):
                self.add("StandardSnapshot", **row)
        self.rows["Schema"] = list(schema_rows(self.key, self.version))
        for table in self.tables:
            self.add("Manifest", project_id=self.snapshot.project, revision=self.revision,
                     table_name=table, schema_version=self.version, profile=self.destination,
                     profile_version="2" if self.version == EXTENDED else "1" if self.config["dialect"] == "ECMAScript" else digest(self.config),
                     row_count=len(self.tables) if table == "Manifest" else len(self.rows[table]))
        if self.version in (EXTENDED, EDWALL):
            from src.exchange.extended import fingerprint
            self.key = fingerprint(self.rows)
            for rows in self.rows.values():
                for row in rows:
                    row["package_id"] = self.key
        checkpoint()
        validate(self.rows)
        return self.rows


def package(store, project, revision, destination, version=VERSION):
    return Package(publication(store, project, revision), destination, version).assemble()
