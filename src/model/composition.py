"""Ordered publication overlays and explicit, identity-based three-way decisions."""
from src.i18n import tr

GROUPS = ("classes", "parents", "relations", "attributes", "blocks", "rules", "bindings",
          "nominations", "requirements", "assignments", "documents", "stages", "disciplines",
          "sources", "successors", "definitions")


def engineering(contents):
    rows = {name: contents.get(name, {}) for name in GROUPS}
    rows["definitions"] = {k: v for k, v in rows["definitions"].items()
                           if k not in ("composition", "abstract")}
    # Audit metadata belongs to the source. Compare and materialise the effective name.
    rows["classes"] = {k: dict(v, original_name=(v.get("change") or {}).get("name", v["original_name"]),
                               change=None) for k, v in rows["classes"].items()}
    return rows


def overlay(parts):
    base, owners = {}, {}
    for pin, rows in parts:
        # A root class in a higher part explicitly removes the lower parent.
        for child in rows["classes"].keys() - rows["parents"].keys():
            base.get("parents", {}).pop(child, None)
            owners.get("parents", {}).pop(child, None)
        for group, items in rows.items():
            base.setdefault(group, {}).update(items)
            owners.setdefault(group, {}).update(dict.fromkeys(items, pin["id"]))
    return base, owners


def reconcile(old, incoming, local, owners, choices):
    """Treat record deletion, ordered lists and compound identifiers as atomic decisions."""
    result, rows = {}, []

    def resolve(path, a, b, c, source):
        if a == b == c:
            return c
        if all(isinstance(x, dict) for x in (a, b, c)) and path[-1] not in ("origin", "change"):
            return {k: value for k in sorted(a.keys() | b.keys() | c.keys())
                    if (value := resolve([*path, k], a.get(k), b.get(k), c.get(k), source)) is not None}
        conflict = a != b and a != c and b != c
        choice = choices.get(str(len(rows)), "") if conflict else ""
        if choice not in ("", "project", "base"):
            raise ValueError(tr("Invalid merge decision."))
        use_base = choice == "base" or (not conflict and (c == a or b == c))
        value = b if use_base else c
        rows.append(dict(path=path, old=a, incoming=b, local=c, result=value, conflict=conflict,
                         choice=choice, source=source if use_base else ""))
        return value

    for group in GROUPS:
        a, b, c = [s.get(group, {}) for s in (old, incoming, local)]
        result[group] = {}
        for key in sorted(a.keys() | b.keys() | c.keys()):
            value = resolve([group,key], a.get(key), b.get(key), c.get(key),
                            owners.get(group, {}).get(key, ""))
            if value is not None:
                result[group][key] = value
    return result, rows


def check_links(model, catalog):
    roles = {c.id: c.role for c in catalog.classes}
    parents = dict(catalog.parents)
    for child, parent in parents.items():
        if child not in roles or roles[child] != roles.get(parent):
            raise ValueError(tr("Parent and child must have the same role."))
        seen = set()
        while child in parents:
            if child in seen:
                raise ValueError(tr("Hierarchy cycle: ") + child)
            seen.add(child)
            child = parents[child]
    for key, row in model.assignments.items():
        attribute, stage = key.split("/")
        if (attribute not in model.attributes or stage not in model.stages or
                row["discipline"] not in model.disciplines or row["source"] not in model.sources):
            raise ValueError(tr("Invalid assignment: ") + key)
    for key, row in model.documents.items():
        if row["discipline"] not in model.disciplines:
            raise ValueError(tr("Invalid assignment: ") + key)
    codes = set()
    for attr in model.attributes.values():
        if attr.code.casefold() in codes:
            raise ValueError(tr("Duplicate attribute code: ") + attr.code)
        codes.add(attr.code.casefold())
    model.validate_classes(catalog)
    model.resolved(catalog)
