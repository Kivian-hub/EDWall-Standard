"""Bounded, read-only views of an authorised project snapshot."""
from src.i18n import tr
from src.model.graph import RELATIONS, find_path, neighbors, project


def query(model, catalog, key, revision, state, data):
    from src.model.unit_migration import migrate
    registry = migrate(model).registry if data.get("units") == "stable" else None
    graph = project(model, catalog, project=key, revision=revision, state=state, registry=registry)
    nodes = {node["id"]: node for node in graph["nodes"]}
    root = data.get("root") or next(iter(nodes))
    kind = data.get("type") or None
    direction = data.get("direction", "both")
    target = data.get("target")
    try:
        start = int(data.get("offset", "0"))
        depth = int(data.get("depth", "1"))
        if start < 0 or direction not in ("both", "out", "in") or not 1 <= depth <= 8:
            raise ValueError
        if target:
            source, end = (target, root) if direction == "in" else (root, target)
            path = find_path(graph, source, end, types=kind, directed=direction != "both")
            order = path["nodes"] if path else [root]
            edges = {e["id"]: e for e in graph["edges"]}
            rows = [edges[i] for i in path["edges"]] if path else []
            if direction == "in":
                order.reverse()
                rows.reverse()
            reasons = [] if path else ["no_path"]
        else:
            # Page edges, not disjoint sets of nodes. Every page retains both
            # endpoints, even for a high-degree root or a repeated mask block.
            view = neighbors(graph, root, direction=direction, depth=depth, types=kind,
                             limit=len(nodes), edge_limit=len(graph["edges"]))
            order = [n["id"] for n in view["nodes"]]
            rank = {node: i for i, node in enumerate(order)}
            rows = sorted(view["edges"], key=lambda e: max(rank[e["from"]], rank[e["to"]]))
            reasons = view["reasons"]
    except ValueError:
        raise ValueError(tr("Check the node, relationship type and depth. Refresh if the model changed.")) from None
    page = rows[start:start + 24]
    included = {root, *(e[k] for e in page for k in ("from", "to"))}
    if target:
        included.add(target)
    if start + len(page) < len(rows):
        reasons.append("edge_limit")
    text = data.get("find", "").strip().casefold()
    matches = [n for n in nodes.values() if text and text in
               " ".join(str(n[k]) for k in ("id", "title", "code")).casefold()]
    types = sorted({e["type"] for e in graph["edges"]})
    return dict(root=root, nodes=[nodes[k] for k in order if k in included],
                edges=page, total=len(rows), reached=len(order), reasons=reasons,
                choices=matches[:30], found=len(matches),
                types={k: tr(RELATIONS[k]["forward"]) for k in types})
