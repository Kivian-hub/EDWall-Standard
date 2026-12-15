"""Draft standard kept in one project. Identifiers survive renames."""
import json
import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from src.model.classes import require_text

UNITS = {"Расход": ("м³/ч", "л/с"), "Давление": ("Па", "кПа", "МПа"),
         "Длина": ("мм", "м"), "Масса": ("кг", "т"), "Температура": ("°C", "K")}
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
            if self.unit not in UNITS.get(self.quantity, ()):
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
class Standard:
    attributes: dict[str, Attribute] = field(default_factory=dict)

    def save_attribute(self, attribute, key=None):
        if key and key not in self.attributes:
            raise ValueError("Атрибут отсутствует.")
        if any(a.code == attribute.code and k != key for k, a in self.attributes.items()):
            raise ValueError("Код атрибута уже используется.")
        key = key or uuid4().hex
        self.attributes[key] = attribute
        return key

    def encode(self):
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)

    @classmethod
    def decode(cls, raw):
        data = json.loads(raw)
        data["attributes"] = {k: Attribute(**v) for k, v in data["attributes"].items()}
        return cls(**data)
