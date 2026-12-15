"""Compare successive generations of a local attribute library by stable identity."""
from dataclasses import asdict

from src.model.standard import Attribute


def retire(model, key, successor=None):
    if key not in model.attributes or key in model.layers:
        raise ValueError("Выберите собственный атрибут.")
    if (any(b.attribute == key for b in model.blocks.values())
            or any(k.split("/")[1] == key for k in (*model.bindings, *model.requirements))
            or any(k.startswith(key + "/") for k in model.assignments)
            or any(key in k for p in model.profiles.values() for k in p["mappings"])
            or key in model.successors.values()):
        raise ValueError("Сначала снимите ссылки на " + model.attributes[key].code)
    if successor:
        if successor == key or successor not in model.attributes:
            raise ValueError("Выберите другую замену.")
        model.successors[key] = successor
    del model.attributes[key]


def compare(model, source, incoming):
    if model.basis.get("id") != source.id or source.generation <= model.basis["version"]:
        raise ValueError("Для подключённой основы нет новой редакции.")
    rows = []
    for key, chain in model.layers.items():
        old = Attribute(**chain["base"]["value"])
        new = incoming.attributes.get(key)
        if new == old:
            continue
        if new:
            fields = [f"{k} {v!r} → {getattr(new, k)!r}" for k, v in asdict(old).items()
                      if v != getattr(new, k)]
            text = "Изменение " + old.code + " · " + ", ".join(fields)
        elif key in incoming.successors:
            text = "Замена " + old.code + " → " + incoming.attributes[incoming.successors[key]].code
        else:
            text = "Отмена " + old.code
        if len(chain) > 1 or any(b.attribute == key for b in model.blocks.values()):
            text += " · конфликт с проектным правилом"
        rows.append(text)
    for key, attr in incoming.attributes.items():
        if key not in model.layers:
            rows.append(f"Добавление {attr.code} · {attr.ru}")
    return rows


def upgrade(model, source, incoming, keep, catalog):
    compare(model, source, incoming)
    for key in list(model.layers):
        if key not in incoming.attributes:
            if keep and len(model.layers[key]) > 1:
                raise ValueError("У отменённого атрибута есть отклонение. Снимите его или примите основу.")
            del model.layers[key]
            retire(model, key)
    for key, attr in incoming.attributes.items():
        if key in model.attributes and key not in model.layers:
            raise ValueError("Конфликт идентификатора " + key)
        row = dict(value=asdict(attr), reason=source.name)
        chain = model.layers.setdefault(key, {})
        if chain.get("base", {}).get("value") != row["value"] and not keep:
            chain.clear()
        chain["base"] = row
        active = next(chain[k] for k in ("project", "customer", "base") if k in chain)
        model.attributes[key] = Attribute(**active["value"])
    if len({a.code for a in model.attributes.values()}) != len(model.attributes):
        raise ValueError("Код из основы уже используется в проекте.")
    model.basis = dict(id=source.id, name=source.name, version=source.generation)
    model.validate_classes(catalog)
    model.resolved(catalog)
