"""Project-local reusable blocks and ordered occurrences."""
from dataclasses import dataclass, field
from uuid import uuid4

from src.model.classes import require_text


@dataclass(frozen=True)
class Block:
    name: str
    attribute: str = ""
    regex: str = ""

    def __post_init__(self):
        require_text(блок=self.name)
        if not isinstance(self.attribute, str) or not isinstance(self.regex, str) or (
                bool(self.attribute) == bool(self.regex)):
            raise ValueError(f"{self.name} · нужен ровно один источник блока.")
        if self.attribute:
            require_text(атрибут=self.attribute)
        if "\0" in self.regex:
            raise ValueError("Недопустимый символ в выражении.")


@dataclass
class Tagging:
    blocks: dict[str, Block] = field(default_factory=dict)
    rules: dict = field(default_factory=dict)

    def save_block(self, block, key=None):
        if key is not None and key not in self.blocks:
            raise ValueError("Блок отсутствует.")
        if block.attribute and block.attribute not in self.attributes:
            raise ValueError(f"{block.name} · атрибут отсутствует.")
        key = key or uuid4().hex
        self.blocks[key] = block
        return key

    def save_rule(self, name, order, key=None):
        require_text(маска=name)
        if key is not None and key not in self.rules:
            raise ValueError("Маска отсутствует.")
        if not order or any(b not in self.blocks for b in order):
            raise ValueError(f"{name} · нужны ссылки на существующие блоки.")
        if any(r["name"] == name and k != key for k, r in self.rules.items()):
            raise ValueError("Название маски уже используется.")
        key = key or uuid4().hex
        self.rules[key] = dict(name=name, order=list(order))
        return key

    def validate_tags(self, catalog):
        for key, block in list(self.blocks.items()):
            self.save_block(block, key)
        for key, rule in list(self.rules.items()):
            self.save_rule(rule["name"], rule["order"], key)
