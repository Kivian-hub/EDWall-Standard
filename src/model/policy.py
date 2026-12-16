"""Built-in project validation policy. Hard model invariants cannot be disabled."""
from src.i18n import tr
from src.model.diagnostics import diagnose
from src.model import extensions, naming
from src.model.registers import kind

DEFAULT = dict(translation="hint", pending="suggestion", units="warning",
               numbering="warning", configuration="warning")
LEVELS = ("error", "warning", "suggestion", "hint", "off")


def settings(model):
    policy = DEFAULT | model.definitions.get("policy", {})
    if policy.keys() != DEFAULT.keys() or any(v not in LEVELS for v in policy.values()):
        raise ValueError(tr("Invalid validation policy."))
    return policy


def edit(model, data):
    if data.get("reset") == "yes":
        model.definitions.pop("policy", None)
    else:
        model.definitions["policy"] = {k:data[k] for k in DEFAULT}
        settings(model)
    return ""


def numbering(model, catalog):
    templates = naming.assignments(model, catalog)
    for obj, items in templates.items():
        if not any(i["purpose"]!="None" for i in items):
            yield obj, tr("All naming templates are inactive.")


def configuration(model, catalog):
    tabs = extensions.validate(model, catalog)
    saved = {(r["Target"][6:],r["Instance"]) for k,r in model.definitions.items() if kind(k)=="formdata"}
    required = {r["Layout"] for k,r in model.definitions.items() if kind(k)=="field"
                and r.get("Required")=="true" and not r.get("Initial")}
    schemas = {model.definitions[k]["Schema"] for k in required}
    for obj, instances in tabs.items():
        for inst in instances:
            row = model.definitions[inst]
            if row["Schema"] in schemas and (obj,inst) not in saved:
                yield obj, row["Id"] + " · " + tr("A required field is empty.")


MODULES = dict(numbering=numbering, configuration=configuration)


def evaluate(model, catalog):
    policy = settings(model)
    rows = []
    for row in diagnose(model, catalog):
        if row["severity"] != "error":
            key = {"en":"translation","state":"pending","unit":"units"}.get(row["field"])
            if key:
                row["severity"] = policy[key]
        if row["severity"] != "off":
            rows.append(row)
    for key, validator in MODULES.items():
        if policy[key] == "off":
            continue
        for obj, message in validator(model, catalog):
            rows.append(dict(group="classes",key=obj,obj=obj,field=key,message=message,severity=policy[key]))
    return sorted(rows, key=lambda row: LEVELS.index(row["severity"]))
