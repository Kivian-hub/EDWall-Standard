"""Destination settings are independent of engineering definitions."""
from src.i18n import tr
import hashlib
import re
import json

from src.model.classes import require_text
from src.model.expressions import UNIVERSAL, parse

DESTINATIONS = {
    "SQL": 'PostgreSQL stores the expression. The client checks full matches.',
    "Synapse": 'The basic format requires ECMAScript expressions of up to 2048 characters.',
}
DIALECTS = ("Soma-1", "Soma-1 без альтернатив", "ECMAScript")


def profile_label(key):
    """Keep the stored exchange identifier independent of its translated label."""
    return tr("Basic format") if key == "Synapse" else key


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def value_id(attr, code):
    return attr + ":" + code


def targets(model, catalog):
    rows = {"Classes/" + c.id: f"{c.role} · {c.code} · {c.name}" for c in catalog.classes}
    for key, a in model.attributes.items():
        rows["Attributes/" + key] = tr('Attribute · {0} · {1}').format(a.code, a.ru)
        if a.unit:
            rows["Units/" + a.unit] = tr('Unit · {0}').format(a.unit)
        if a.values:
            rows["Lists/" + key] = tr('Dictionary · ') + a.code
            for code, title in a.values.items():
                rows["ListValues/" + value_id(key, code)] = f"{a.code} · {code} · {title}"
    return rows


def settings(mappings, dialect=DIALECTS[0], limit=32767):
    if dialect not in DIALECTS or type(limit) is not int or not 1 <= limit <= 32767:
        raise ValueError(tr('Check dialect and expression length.'))
    for name in mappings.values():
        require_text(field_name=name)
    return dict(mappings=dict(mappings), dialect=dialect, limit=limit)


def check_profile(model, catalog, destination):
    pending = [model.attributes[k].code for k, chain in model.layers.items()
               if chain["base"].get("unresolved") and model.attributes[k].kind != "list"]
    pending.extend(model.attributes[k].code for k, source in model.basis.get("copies",{}).items()
                   if k in model.attributes and source.get("unresolved") and model.attributes[k].kind != "list")
    if pending:
        raise ValueError(tr('Check dictionaries CFIHOS without exact reference ({0}). Open «Attributes» → «Resolve lists». ').format(len(pending)) + ", ".join(sorted(pending)[:3]))
    if destination not in DESTINATIONS or destination not in model.profiles:
        raise ValueError(tr('Configure profile {0}.').format(profile_label(destination)))
    config = checked_settings(model, destination)
    missing = config["mappings"].keys() - targets(model, catalog).keys()
    if missing:
        raise ValueError(tr('{0} · remove obsolete mapping {1}.').format(profile_label(destination), min(missing)))
    evaluated = list(model.resolved_masks(catalog))
    for _, _, _, message in mask_errors(model, catalog, destination, config, evaluated):
        raise ValueError(message)
    masks = {}
    for obj, rule, owner, mask in evaluated:
        masks.setdefault(obj, (rule, owner, mask))
    return masks


def checked_settings(model, destination):
    config = settings(**model.profiles[destination])
    if config["dialect"] == "ECMAScript":
        if destination != "Synapse" or config["limit"] > 2048:
            raise ValueError(tr('The basic format supports ECMAScript up to 2048 characters.'))
    return config


def mask_errors(model, catalog, destination, config, masks):
    names = {c.id: c.code for c in catalog.classes}
    for key, rule, _, mask in masks:
        length = 2
        for i, fragment in enumerate(mask.fragments, 1):
            context = tr('{0} · {1} · {2} · block {3}').format(profile_label(destination), names[key], model.rules[rule]['name'], i)
            if config["dialect"] == "ECMAScript":
                # Judge the exported form, not the typed one: canonical ranges travel, raw shorthands do not.
                portable = fragment.expression.replace(UNIVERSAL, "")
                if re.search(r"\\(?![tnvfr])[a-zA-Z0-9]|(?<!\\)\.|[\U00010000-\U0010ffff]", portable):
                    yield key, rule, i, context + tr(' · use explicit ranges for ECMAScript.')
            length += len(fragment.expression)
            if config["dialect"] == DIALECTS[1] and len(parse(fragment.source)) > 1:
                yield key, rule, i, context + tr(' · profile does not support alternatives.')
            if length > config["limit"]:
                yield key, rule, i, context + tr(' · limit exceeded {0} chars.').format(config['limit'])
                break
