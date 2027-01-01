"""Draft standard kept in one project. Identifiers survive renames."""
from src.i18n import tr
import json
import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from src.model.classes import require_text
from src.model.evidence import for_edit, validate_policy
from src.model.tagging import Block, Tagging

UNITS = {"Расход": ("м³/ч", "л/с"), "Давление": ("Па", "кПа", "МПа"),
         "Длина": ("мм", "м"), "Масса": ("кг", "т"), "Температура": ("°C", "K")}
STATES = {"optional": 'Optional', "required": 'Required',
          "notApplicable": 'Not applicable', "undetermined": 'Undefined'}
KINDS = {"decimal": 'Number', "text": 'Text', "asciiDigits": 'Digits 0–9',
         "fixedByClass": 'Class code', "list": 'Closed list'}
LEVELS = ("base", "corporate", "customer", "project")


def number(value):
    try:
        result = Decimal(value.replace(",", "."))
    except InvalidOperation:
        raise ValueError(tr('Enter a number.')) from None
    if not result.is_finite() or "_" in value:
        raise ValueError(tr('Enter a finite number.'))
    return result


@dataclass(frozen=True)
class Attribute:
    code: str
    ru: str
    definition: str
    en: str = ""
    english: str = ""
    kind: str = "text"
    quantity: str = ""
    unit: str = ""
    low: str = ""
    high: str = ""
    length: str = ""
    values: dict = field(default_factory=dict)
    example: str = ""

    def __post_init__(self):
        require_text(code=self.code, name=self.ru, definition=self.definition)
        if self.kind not in KINDS:
            raise ValueError(tr('Unknown attribute type.'))
        if self.kind == "decimal":
            external = self.quantity.startswith("CFIHOS · ") and self.code.startswith("CFIHOS-")
            custom = self.quantity.startswith(("Проект · ", "Project · ")) and self.unit.strip()
            if not external and not custom and self.unit not in UNITS.get(self.quantity, ()):
                raise ValueError(tr('Unit incompatible with physical quantity.'))
            bounds = [number(v) for v in (self.low, self.high) if v]
            if len(bounds) == 2 and bounds[0] > bounds[1]:
                raise ValueError(tr('Minimum exceeds maximum.'))
        elif any((self.low, self.high, self.unit, self.quantity)):
            raise ValueError(tr('Range and unit require a number.'))
        if self.length and (self.kind not in ("text", "asciiDigits")
                            or not re.fullmatch("[1-9][0-9]{0,3}", self.length)):
            raise ValueError(tr('Text length must be from 1 to 9999.'))
        if bool(self.values) != (self.kind == "list"):
            raise ValueError(tr('Supply codes and names only for a closed list.'))
        for code, title in self.values.items():
            require_text(code=code, value=title)
        if self.example:
            self.check(self.example)

    def check(self, value):
        require_text(value=value)
        if self.kind == "decimal":
            v = number(value)
            if (self.low and v < number(self.low)) or (self.high and v > number(self.high)):
                raise ValueError(tr('Value outside range.'))
        if self.kind == "asciiDigits" and not re.fullmatch("[0-9]+", value):
            raise ValueError(tr('Digits required 0–9.'))
        if self.length and len(value) != int(self.length):
            raise ValueError(tr('Incorrect value length.'))
        if self.values and value not in self.values:
            raise ValueError(tr('Code missing from dictionary.'))


@dataclass
class Standard(Tagging):
    attributes: dict[str, Attribute] = field(default_factory=dict)


    basis: dict = field(default_factory=dict)
    layers: dict = field(default_factory=dict)

    def inherit(self, source, model):
        if self.basis or self.attributes:
            raise ValueError(tr('Select base before adding attributes.'))
        if not model.attributes:
            raise ValueError(tr('Base contains no attributes.'))
        self.basis = dict(id=source.id, version=source.generation, name=source.name)
        self.attributes = model.attributes.copy()
        self.layers = {k: {"base": dict(value=asdict(a), reason=source.name)}
                       for k, a in self.attributes.items()}

    def override(self, key, layer, value, reason, author=''):
        if key not in self.layers or layer not in LEVELS[1:]:
            raise ValueError(tr('Select base attribute and layer.'))
        chain = self.layers[key]
        if value is None:
            chain.pop(layer, None)
        else:
            require_text(reason=reason)
            if value.code != self.attributes[key].code:
                raise ValueError(tr('Inherited attribute code is fixed.'))
            chain[layer] = dict(value=asdict(value), reason=reason)
            if author.strip():
                chain[layer]['author'] = author.strip()
        effective = next(chain[k] for k in reversed(LEVELS) if k in chain)
        self.attributes[key] = Attribute(**effective["value"])
        return key


    stages: dict = field(default_factory=dict)
    disciplines: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    assignments: dict = field(default_factory=dict)

    def add_term(self, group, name):
        require_text(name=name)
        terms = {"stages": self.stages, "disciplines": self.disciplines, "sources": self.sources}[group]
        if name in terms.values():
            raise ValueError(tr('Name already in use.'))
        key = uuid4().hex
        terms[key] = name
        return key

    def assign(self, attr, stage, discipline, source):
        if attr not in self.attributes or stage not in self.stages:
            raise ValueError(tr('Select attribute and stage.'))
        if discipline not in self.disciplines or source not in self.sources:
            raise ValueError(tr('Select discipline and source.'))
        self.assignments[attr + "/" + stage] = dict(discipline=discipline, source=source)

    def stage_usage(self, stage):
        cells = [tr('cell ') + self.attributes[k.split("/")[1]].code + " · " + k[:8]
                 for k in self.requirements if k.endswith("/" + stage)]
        cells.extend(tr('document ') + k.split("/")[1][:8] for k in self.documents if k.endswith("/" + stage))
        return cells + [self.attributes[key.split("/")[0]].code for key in self.assignments
                if key.endswith("/" + stage)]

    def remove_stage(self, stage):
        if stage not in self.stages:
            raise ValueError(tr('Select stage.'))
        used = self.stage_usage(stage)
        if used:
            raise ValueError(tr('{0} used in rules: ').format(self.stages[stage]) + ", ".join(used))
        del self.stages[stage]


    requirements: dict = field(default_factory=dict)

    def decide(self, key, state, reason, local=True, author='', *, evidence=None, criticality=None, catalog=None):
        obj, attr, stage = key.split("/")
        if not obj or attr not in self.attributes or stage not in self.stages or state not in STATES:
            raise ValueError(tr('Check cell and state.'))
        require_text(reason=reason)
        if state in ("optional", "required") and attr + "/" + stage not in self.assignments:
            raise ValueError(tr('Assign discipline and source first on «Stages».'))
        previous = self.requirements.get(key, {})
        if not previous and catalog is not None and self.basis.get("propagate") and evidence is None:
            from src.model.requirement_preview import effective_cell
            from src.model.tagging import ancestors
            _, previous = effective_cell(self, ancestors(catalog, obj), attr, stage)
        policy = for_edit(state, previous.get("evidencePolicy"), evidence, criticality)
        self.requirements[key] = dict(state=state, reason=reason, local=local)
        if "assignment" in previous:
            self.requirements[key]["assignment"] = previous["assignment"]
        if policy:
            self.requirements[key]["evidencePolicy"] = policy
        if author.strip():
            self.requirements[key]['author'] = author.strip()

    def validate_classes(self, catalog):
        self.validate_tags(catalog)
        roles = {c.id: c.role for c in catalog.classes}
        from src.model.permissible import validate
        validate(self, roles)
        from src.model.naming import assignments
        assignments(self, catalog)
        from src.model.extensions import validate as validate_extensions
        validate_extensions(self, catalog)
        for key in self.documents:
            obj, doc, stage = key.split("/")
            if roles.get(obj) not in ("tag", "equipment") or roles.get(doc) != "document":
                raise ValueError(tr('An object class and a document class are required.'))
            if stage not in self.stages:
                raise ValueError(tr('Document requires a stage.'))
        for key, decision in self.requirements.items():
            obj, attr, stage = key.split("/")
            if obj not in roles or attr not in self.attributes or stage not in self.stages:
                raise ValueError(tr('Class or property used in requirements matrix.'))
            if "evidencePolicy" in decision:
                validate_policy(decision["evidencePolicy"], decision["state"])


    def preview(self, keys, state, reason, replace_local=False, *, catalog=None):
        from copy import deepcopy

        trial = deepcopy(self)
        changed, protected = [], []
        for key in dict.fromkeys(keys):
            old = self.requirements.get(key)
            if old and old["local"] and not replace_local:
                protected.append(key)
                continue
            trial.decide(key, state, reason, local=False, catalog=catalog)
            if trial.requirements[key] != old:
                changed.append(key)
        return changed, protected


    documents: dict = field(default_factory=dict)

    def require_document(self, obj, document, stage, discipline, reason):
        if not obj or not document or stage not in self.stages or discipline not in self.disciplines:
            raise ValueError(tr('Select object, document, stage and discipline.'))
        require_text(reason=reason)
        self.documents["/".join((obj, document, stage))] = dict(
            state="required", discipline=discipline, reason=reason)

    def save_attribute(self, attribute, key=None):
        if key in self.layers:
            raise ValueError(tr('Specify layer and reason to edit base.'))
        if key and key not in self.attributes:
            raise ValueError(tr('Missing attribute.'))
        if any(a.code == attribute.code and k != key for k, a in self.attributes.items()):
            raise ValueError(tr('Attribute code already in use.'))
        key = key or uuid4().hex
        self.attributes[key] = attribute
        return key

    successors: dict = field(default_factory=dict)
    profiles: dict = field(default_factory=dict)

    # Version 8 stores extra definition collections with their published revision.
    definitions: dict = field(default_factory=dict)

    def encode(self):
        data = asdict(self)
        if not self.definitions:
            del data["definitions"]
        if not self.successors:
            del data['successors']
        if not self.profiles:
            del data["profiles"]
        if not self.rule_history:
            del data["rule_history"]
        if not self.nominations:
            del data["nominations"]
        if not self.bindings:
            del data["bindings"]
        if not self.blocks and not self.rules:
            del data["blocks"], data["rules"]
        return json.dumps(data, ensure_ascii=False, sort_keys=True)

    @classmethod
    def decode(cls, raw):
        data = json.loads(raw)
        for cell in data.get("requirements", {}).values():
            if "evidencePolicy" in cell:
                validate_policy(cell["evidencePolicy"], cell["state"])
        data["attributes"] = {k: Attribute(**v) for k, v in data["attributes"].items()}
        data["blocks"] = {k: Block(**v) for k, v in data.get("blocks", {}).items()}
        return cls(**data)
