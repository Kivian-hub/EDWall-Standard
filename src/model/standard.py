"""Draft standard kept in one project. Identifiers survive renames."""
import json
import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from src.model.classes import require_text
from src.model.tagging import Block, Tagging

UNITS = {"Расход": ("м³/ч", "л/с"), "Давление": ("Па", "кПа", "МПа"),
         "Длина": ("мм", "м"), "Масса": ("кг", "т"), "Температура": ("°C", "K")}
STATES = {"optional": "Необязательно", "required": "Обязательно",
          "notApplicable": "Не применяется", "undetermined": "Не определено"}
KINDS = {"decimal": "Число", "text": "Текст", "asciiDigits": "Цифры 0–9",
         "fixedByClass": "Код класса", "list": "Закрытый список"}


def number(value):
    try:
        result = Decimal(value.replace(",", "."))
    except InvalidOperation:
        raise ValueError("Введите число.") from None
    if not result.is_finite() or "_" in value:
        raise ValueError("Введите конечное число.")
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
        require_text(код=self.code, название=self.ru, определение=self.definition)
        if self.kind not in KINDS:
            raise ValueError("Неизвестный тип атрибута.")
        if self.kind == "decimal":
            external = self.quantity.startswith("CFIHOS · ") and self.code.startswith("CFIHOS-")
            custom = self.quantity.startswith("Проект · ") and self.unit.strip()
            if not external and not custom and self.unit not in UNITS.get(self.quantity, ()):
                raise ValueError("Единица несовместима с физической величиной.")
            bounds = [number(v) for v in (self.low, self.high) if v]
            if len(bounds) == 2 and bounds[0] > bounds[1]:
                raise ValueError("Минимум превышает максимум.")
        elif any((self.low, self.high, self.unit, self.quantity)):
            raise ValueError("Диапазон и единица допустимы только для числа.")
        if self.length and (self.kind not in ("text", "asciiDigits")
                            or not re.fullmatch("[1-9][0-9]{0,3}", self.length)):
            raise ValueError("Длина текста должна быть от 1 до 9999.")
        if bool(self.values) != (self.kind == "list"):
            raise ValueError("Задайте коды и названия только для закрытого списка.")
        for code, title in self.values.items():
            require_text(код=code, значение=title)
        if self.example:
            self.check(self.example)

    def check(self, value):
        require_text(значение=value)
        if self.kind == "decimal":
            v = number(value)
            if (self.low and v < number(self.low)) or (self.high and v > number(self.high)):
                raise ValueError("Значение вне диапазона.")
        if self.kind == "asciiDigits" and not re.fullmatch("[0-9]+", value):
            raise ValueError("Нужны цифры 0–9.")
        if self.length and len(value) != int(self.length):
            raise ValueError("Неверная длина значения.")
        if self.values and value not in self.values:
            raise ValueError("Код отсутствует в справочнике.")


@dataclass
class Standard(Tagging):
    attributes: dict[str, Attribute] = field(default_factory=dict)


    basis: dict = field(default_factory=dict)
    layers: dict = field(default_factory=dict)

    def inherit(self, source, model):
        if self.basis or self.attributes:
            raise ValueError("Выберите основу до добавления атрибутов.")
        if not model.attributes:
            raise ValueError("В основе нет атрибутов.")
        self.basis = dict(id=source.id, version=source.generation, name=source.name)
        self.attributes = model.attributes.copy()
        self.layers = {k: {"base": dict(value=asdict(a), reason=source.name)}
                       for k, a in self.attributes.items()}

    def override(self, key, layer, value, reason, author=''):
        if key not in self.layers or layer not in ("customer", "project"):
            raise ValueError("Выберите атрибут основы и уровень.")
        chain = self.layers[key]
        if value is None:
            chain.pop(layer, None)
        else:
            require_text(основание=reason)
            if value.code != self.attributes[key].code:
                raise ValueError("Код унаследованного атрибута закреплён.")
            chain[layer] = dict(value=asdict(value), reason=reason)
            if author.strip():
                chain[layer]['author'] = author.strip()
        effective = next(chain[k] for k in ("project", "customer", "base") if k in chain)
        self.attributes[key] = Attribute(**effective["value"])
        return key


    stages: dict = field(default_factory=dict)
    disciplines: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    assignments: dict = field(default_factory=dict)

    def add_term(self, group, name):
        require_text(название=name)
        terms = {"stages": self.stages, "disciplines": self.disciplines, "sources": self.sources}[group]
        if name in terms.values():
            raise ValueError("Такое название уже используется.")
        key = uuid4().hex
        terms[key] = name
        return key

    def assign(self, attr, stage, discipline, source):
        if attr not in self.attributes or stage not in self.stages:
            raise ValueError("Выберите атрибут и стадию.")
        if discipline not in self.disciplines or source not in self.sources:
            raise ValueError("Выберите дисциплину и источник.")
        self.assignments[attr + "/" + stage] = dict(discipline=discipline, source=source)

    def stage_usage(self, stage):
        cells = ["ячейка " + self.attributes[k.split("/")[1]].code + " · " + k[:8]
                 for k in self.requirements if k.endswith("/" + stage)]
        cells.extend("документ " + k.split("/")[1][:8] for k in self.documents if k.endswith("/" + stage))
        return cells + [self.attributes[key.split("/")[0]].code for key in self.assignments
                if key.endswith("/" + stage)]

    def remove_stage(self, stage):
        if stage not in self.stages:
            raise ValueError("Выберите стадию.")
        used = self.stage_usage(stage)
        if used:
            raise ValueError(f"{self.stages[stage]} используется в правилах: " + ", ".join(used))
        del self.stages[stage]


    requirements: dict = field(default_factory=dict)

    def decide(self, key, state, reason, local=True, author=''):
        obj, attr, stage = key.split("/")
        if not obj or attr not in self.attributes or stage not in self.stages or state not in STATES:
            raise ValueError("Проверьте ячейку и состояние.")
        require_text(основание=reason)
        if state in ("optional", "required") and attr + "/" + stage not in self.assignments:
            raise ValueError("Сначала назначьте дисциплину и источник на вкладке «Стадии».")
        self.requirements[key] = dict(state=state, reason=reason, local=local)
        if author.strip():
            self.requirements[key]['author'] = author.strip()

    def validate_classes(self, catalog):
        self.validate_tags(catalog)
        roles = {c.id: c.role for c in catalog.classes}
        for key in self.documents:
            obj, doc, stage = key.split("/")
            if roles.get(obj) not in ("tag", "equipment") or roles.get(doc) != "document":
                raise ValueError("Для требования нужны класс объекта и класс документа.")
            if stage not in self.stages:
                raise ValueError("Для документа нужна стадия.")
        for key in self.requirements:
            obj, attr, stage = key.split("/")
            if obj not in roles or attr not in self.attributes or stage not in self.stages:
                raise ValueError("Класс или свойство используется в матрице требований.")


    def preview(self, keys, state, reason, replace_local=False):
        from copy import deepcopy

        trial = deepcopy(self)
        changed, protected = [], []
        for key in dict.fromkeys(keys):
            old = self.requirements.get(key)
            if old and old["local"] and not replace_local:
                protected.append(key)
                continue
            trial.decide(key, state, reason, local=False)
            if trial.requirements[key] != old:
                changed.append(key)
        return changed, protected


    documents: dict = field(default_factory=dict)

    def require_document(self, obj, document, stage, discipline, reason):
        if not obj or not document or stage not in self.stages or discipline not in self.disciplines:
            raise ValueError("Выберите объект, документ, стадию и дисциплину.")
        require_text(основание=reason)
        self.documents["/".join((obj, document, stage))] = dict(
            state="required", discipline=discipline, reason=reason)

    def save_attribute(self, attribute, key=None):
        if key in self.layers:
            raise ValueError("Для правки основы укажите уровень и основание.")
        if key and key not in self.attributes:
            raise ValueError("Атрибут отсутствует.")
        if any(a.code == attribute.code and k != key for k, a in self.attributes.items()):
            raise ValueError("Код атрибута уже используется.")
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
        data["attributes"] = {k: Attribute(**v) for k, v in data["attributes"].items()}
        data["blocks"] = {k: Block(**v) for k, v in data.get("blocks", {}).items()}
        return cls(**data)
