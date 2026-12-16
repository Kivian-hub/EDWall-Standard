"""Destination settings are independent of engineering definitions."""
import hashlib
import re
import json

from src.model.classes import require_text
from src.model.expressions import parse

DESTINATIONS = {
    "SQL": "PostgreSQL хранит выражение. Полное совпадение проверяет клиент.",
    "Synapse": "Импорт стандарта Synapse 1 требует ECMAScript, до 2048 знаков. Soma-1 сохраняет прежний формат.",
}
DIALECTS = ("Soma-1", "Soma-1 без альтернатив", "ECMAScript")


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def value_id(attr, code):
    return attr + ":" + code


def targets(model, catalog):
    rows = {"Classes/" + c.id: f"{c.role} · {c.code} · {c.name}" for c in catalog.classes}
    for key, a in model.attributes.items():
        rows["Attributes/" + key] = f"Атрибут · {a.code} · {a.ru}"
        if a.unit:
            rows["Units/" + a.unit] = f"Единица · {a.unit}"
        if a.values:
            rows["Lists/" + key] = "Справочник · " + a.code
            for code, title in a.values.items():
                rows["ListValues/" + value_id(key, code)] = f"{a.code} · {code} · {title}"
    return rows


def settings(mappings, dialect=DIALECTS[0], limit=32767):
    if dialect not in DIALECTS or type(limit) is not int or not 1 <= limit <= 32767:
        raise ValueError("Проверьте диалект и длину выражения.")
    for name in mappings.values():
        require_text(имя=name)
    return dict(mappings=dict(mappings), dialect=dialect, limit=limit)


def check_profile(model, catalog, destination):
    pending = [model.attributes[k].code for k, chain in model.layers.items()
               if chain["base"].get("unresolved") and model.attributes[k].kind != "list"]
    pending.extend(model.attributes[k].code for k, source in model.basis.get("copies",{}).items()
                   if k in model.attributes and source.get("unresolved") and model.attributes[k].kind != "list")
    if pending:
        raise ValueError(f"Уточните справочники CFIHOS без точной ссылки ({len(pending)}). "
                         "Откройте «Атрибуты» → «Уточнить справочники». " + ", ".join(sorted(pending)[:3]))
    if destination not in DESTINATIONS or destination not in model.profiles:
        raise ValueError(f"Настройте профиль {destination}.")
    config = checked_settings(model, destination)
    missing = config["mappings"].keys() - targets(model, catalog).keys()
    if missing:
        raise ValueError(f"{destination} · удалите устаревшее сопоставление {min(missing)}.")
    masks = model.resolved(catalog)
    for _, _, _, message in mask_errors(model, catalog, destination, config, masks):
        raise ValueError(message)
    return masks


def checked_settings(model, destination):
    config = settings(**model.profiles[destination])
    if config["dialect"] == "ECMAScript":
        if destination != "Synapse" or config["limit"] > 2048:
            raise ValueError("ECMAScript доступен для Synapse с пределом до 2048 знаков.")
    return config


def mask_errors(model, catalog, destination, config, masks):
    names = {c.id: c.code for c in catalog.classes}
    for key, (rule, owner, mask) in masks.items():
        length = 2
        for i, fragment in enumerate(mask.fragments, 1):
            context = f"{destination} · {names[key]} · {model.rules[rule]['name']} · блок {i}"
            if config["dialect"] == "ECMAScript":
                # Only the shared subset. Unicode shorthands and dot differ across engines.
                if re.search(r"\\[a-zA-Z0-9]|(?<!\\)\.|[\U00010000-\U0010ffff]", fragment.source):
                    yield key, rule, i, context + " · используйте явные диапазоны для ECMAScript."
            length += len(fragment.expression)
            if config["dialect"] == DIALECTS[1] and len(parse(fragment.source)) > 1:
                yield key, rule, i, context + " · профиль не поддерживает альтернативы."
            if length > config["limit"]:
                yield key, rule, i, context + f" · превышен предел {config['limit']} знаков."
                break
