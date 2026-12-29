"""Read-only applicability and value preview. A check never approves a delivery."""
from src.i18n import tr
from src.model import permissible, registers
from src.model.evidence import validate_policy
from src.model.standard import Standard
from src.model.tagging import ancestors
from src.model.unit_migration import canonical_decimal, migrate
from src.model.units import UnitError


def effective_cell(model, chain, attr, stage):
    """Use exactly the same nearest-owner rule in reports and previews."""
    suffix = "/" + attr + "/" + stage
    scope = chain if model.basis.get("propagate") else chain[:1]
    owner = next((obj for obj in scope if obj + suffix in model.requirements), "")
    return owner, model.requirements.get(owner + suffix, {}) if owner else {}


def _objects(text):
    # Each row is one occurrence. Empty values represent an object awaiting data.
    if len(text) > 32768:
        raise ValueError(tr("Use at most 200 rows and 32768 characters."))
    records = {}
    for line, row in enumerate(text.splitlines(), 1):
        if not row:
            continue
        if line > 200:
            raise ValueError(tr("Use at most 200 rows and 32768 characters."))
        parts = row.split("\t")
        if not 2 <= len(parts) <= 4 or not all(p.strip() for p in parts[:2]):
            raise ValueError(tr("Check the object and class columns on line {0}.").format(line))
        obj, code, value, unit = parts + [""] * (4 - len(parts))
        record = records.setdefault(obj, dict(id=obj, code=code, values=[], status="error"))
        if code != record["code"]:
            raise ValueError(tr("Conflicting classes on line {0}.").format(line))
        if value or unit:
            record["values"].append((value, unit))
    return list(records.values())


def preview(model, catalog, attr, stage, text):
    """Evaluate bounded TSV samples against one attribute and project stage."""
    if attr not in model.attributes or stage not in model.stages or stage == model.basis.get("stage"):
        raise ValueError(tr("Select attribute and stage."))
    records = _objects(text)
    classes = {}
    for row in catalog.classes:
        classes.setdefault(row.code, []).append(row.id)
    roles = {c.id: c.role for c in catalog.classes}
    codes = registers.catalogue(model.definitions)[0]
    field = model.attributes[attr]
    source = model.assignments.get(attr + "/" + stage, {}).get("source")
    # The migration reads attributes only. Avoid serializing the entire project per preview.
    registry = migrate(Standard(attributes={attr: field})).registry if field.kind == "decimal" else None
    spec = registry.properties_by_attribute.get(field.code) if registry else None
    units = {registry.units[k].symbol: k for k in spec.allowed_units} if spec else {}
    # Preserve the legacy top-level alias for old clients. Policies belong to rows.
    result = dict(attribute=attr, stage=stage, valueKind=field.kind, source=model.sources.get(source, ""),
                  units=list(units), evidence=field.kind, rows=records, applicable=[])
    memo = {}
    for item in records:
        values = item.pop("values")
        item["count"] = len(values)
        matches = classes.get(item["code"], [])
        if len(matches) != 1:
            item["detail"] = tr("Unknown or ambiguous class code.")
            continue
        obj = matches[0]
        chain = ancestors(catalog, obj, memo)
        owner, cell = effective_cell(model, chain, attr, stage)
        state = cell.get("state", "undetermined")
        item.update(owner=owner, state=state, reason=cell.get("reason", ""))
        if state == "notApplicable":
            item["status"] = "excluded"
            continue
        if state not in ("required", "optional"):
            item["status"] = "unknown"
            continue
        result["applicable"].append(item["id"])
        item["criticality"] = "blocking" if state == "required" else "advisory"
        item["evidence"] = ""
        if "evidencePolicy" in cell:
            item.update(validate_policy(cell["evidencePolicy"], state))
        definition = next((model.definitions["property/" + k + "/" + attr] for k in chain
                           if "property/" + k + "/" + attr in model.definitions),
                          model.definitions.get("attribute/" + attr))
        minimum = max(int(state == "required"), int(definition["minimum"]) if definition else 0)
        maximum = definition["maximum"] if definition else "1"
        item.update(minimum=minimum, maximum=maximum)
        if not result["source"] or field.kind == "decimal" and not spec:
            item["detail"] = tr("Missing rule source or unit definition.")
            continue
        if definition and (definition.get("validation") == "Association" or definition.get("measure")):
            item["detail"] = tr("This check requires a reference or measure resolver.")
            continue
        binding = next((model.bindings[k + "/" + attr] for k in chain if k + "/" + attr in model.bindings), {})
        if not binding.get("enabled", True) or (field.kind == "fixedByClass" and not binding.get("codes")):
            item["detail"] = tr("For {0} no class format or code.").format(field.code)
            continue
        if not values:
            item["status"] = "missing" if minimum else "optionalEmpty"
            continue
        if len(values) < minimum or maximum != "unbounded" and len(values) > int(maximum):
            item.update(status="invalid", detail=tr("Invalid occurrence count."))
            continue
        normalized = []
        try:
            for value, unit in values:
                if spec:
                    if unit not in units:
                        raise ValueError(tr("Unit incompatible with physical quantity."))
                    converted = registry.store_value("preview-" + str(len(registry.values)),
                                                     field.code, canonical_decimal(value), units[unit])
                    value = converted.normalized_value
                elif unit:
                    raise ValueError(tr("Range and unit require a number."))
                if binding.get("codes") and value not in binding["codes"]:
                    raise ValueError(tr("Code missing from dictionary."))
                field.check(value)
                normalized.append(value)
            if definition:
                permissible.check(registers.resolved(definition, codes), roles, normalized)
        except UnitError as error:
            if error.code == "OUT_OF_RANGE":
                item.update(status="invalid", detail=tr("Value outside range."))
            elif error.code in ("INVALID_VALUE", "NONFINITE_VALUE"):
                item.update(status="invalid", detail=tr("Enter a finite number."))
            else:
                item.update(status="error", detail=tr("Check the unit definition and conversion precision."))
        except ValueError as error:
            item.update(status="invalid", detail=str(error))
        else:
            item["status"] = "checked"
    return result
