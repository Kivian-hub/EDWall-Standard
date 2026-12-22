"""Compare successive generations of a local attribute library by stable identity."""
from src.i18n import tr
from dataclasses import asdict
from src.model.profiles import value_id

from src.model.standard import LEVELS, Attribute


def retire(model, key, successor=None):
    if key not in model.attributes or key in model.layers:
        raise ValueError(tr('Select local attribute.'))
    mapped = {f"Attributes/{key}", f"Lists/{key}"}
    mapped.update("ListValues/" + value_id(key, code) for code in model.attributes[key].values)
    if (any(b.attribute == key for b in model.blocks.values())
            or any(k.split("/")[1] == key for k in (*model.bindings, *model.requirements))
            or any(k.startswith(key + "/") for k in model.assignments)
            or any(mapped.intersection(p["mappings"]) for p in model.profiles.values())
            or key in model.successors.values()):
        raise ValueError(tr('Remove references first to ') + model.attributes[key].code)
    if successor:
        if successor == key or successor not in model.attributes:
            raise ValueError(tr('Select another replacement.'))
        model.successors[key] = successor
    del model.attributes[key]


def compare(model, source, incoming):
    if model.basis.get("id") != source.id or source.generation <= model.basis["version"]:
        raise ValueError(tr('No new revision for connected base.'))
    rows = []
    for key, chain in model.layers.items():
        old = Attribute(**chain["base"]["value"])
        new = incoming.attributes.get(key)
        if new == old:
            continue
        if new:
            fields = [f"{k} {v!r} → {getattr(new, k)!r}" for k, v in asdict(old).items()
                      if v != getattr(new, k)]
            text = tr('Write ') + old.code + " · " + ", ".join(fields)
        elif key in incoming.successors:
            text = tr('Replacement ') + old.code + " → " + incoming.attributes[incoming.successors[key]].code
        else:
            text = tr('Cancel ') + old.code
        if len(chain) > 1 or any(b.attribute == key for b in model.blocks.values()):
            text += tr(' · project rule conflict')
        rows.append(text)
    for key, attr in incoming.attributes.items():
        if key not in model.layers:
            rows.append(tr('Addition {0} · {1}').format(attr.code, attr.ru))
    return rows


def upgrade(model, source, incoming, keep, catalog):
    compare(model, source, incoming)
    for key in list(model.layers):
        if key not in incoming.attributes:
            if keep and len(model.layers[key]) > 1:
                raise ValueError(tr('Retired attribute has a deviation. Remove it or accept base.'))
            del model.layers[key]
            retire(model, key)
    for key, attr in incoming.attributes.items():
        if key in model.attributes and key not in model.layers:
            raise ValueError(tr('ID conflict ') + key)
        row = dict(value=asdict(attr), reason=source.name)
        chain = model.layers.setdefault(key, {})
        if chain.get("base", {}).get("value") != row["value"] and not keep:
            chain.clear()
        chain["base"] = row
        active = next(chain[k] for k in reversed(LEVELS) if k in chain)
        model.attributes[key] = Attribute(**active["value"])
    if len({a.code.casefold() for a in model.attributes.values()}) != len(model.attributes):
        raise ValueError(tr('Base code already used in project.'))
    model.basis.update(id=source.id, name=source.name, version=source.generation)
    model.validate_classes(catalog)
    model.resolved(catalog)
