"""Project class identities. Source identifiers are independent of Soma keys."""

from dataclasses import dataclass


class ClassError(ValueError):
    """Invalid identity, conflicting origin or incompatible reference."""


def require_text(**fields):
    for field, value in fields.items():
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ClassError(f"Поле «{field}» должно содержать непустой текст.")


@dataclass(frozen=True)
class Origin:
    source: str
    version: str
    record_id: str

    def __post_init__(self):
        require_text(источник=self.source, редакция=self.version, идентификатор=self.record_id)


@dataclass(frozen=True)
class NameChange:
    name: str
    author: str
    reason: str
    changed_at: str

    def __post_init__(self):
        require_text(название=self.name, автор=self.author, основание=self.reason)


@dataclass(frozen=True)
class ClassRecord:
    id: str
    role: str
    code: str
    original_name: str
    origin: Origin
    change: NameChange | None = None

    @property
    def name(self):
        return self.change.name if self.change else self.original_name

    def __post_init__(self):
        if self.role not in ("tag", "equipment", "document"):
            raise ClassError(f"Неизвестная роль класса: {self.role!r}.")
        require_text(код=self.code, название=self.original_name)


@dataclass(frozen=True)
class Installation:
    id: str
    tag_id: str
    equipment_id: str
    origin: Origin


@dataclass(frozen=True)
class ClassCatalog:
    classes: tuple[ClassRecord, ...] = ()
    installations: tuple[Installation, ...] = ()
