"""Project class identities. Source identifiers are independent of Soma keys."""
from src.i18n import tr

from dataclasses import dataclass

ROLE_NAMES = {"tag": "Functional position", "equipment": "Equipment",
              "document": "Document", "general": "General"}


class ClassError(ValueError):
    """Invalid identity, conflicting origin or incompatible reference."""


def require_text(**fields):
    for field, value in fields.items():
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ClassError(tr('Field «{0}» must contain non-empty text.').format(tr(field)))


@dataclass(frozen=True)
class Origin:
    source: str
    version: str
    record_id: str

    def __post_init__(self):
        require_text(source=self.source, revision=self.version, identifier=self.record_id)


@dataclass(frozen=True)
class NameChange:
    name: str
    author: str
    reason: str
    changed_at: str

    def __post_init__(self):
        require_text(name=self.name, author=self.author, reason=self.reason)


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
        if self.role not in ROLE_NAMES:
            raise ClassError(tr('Unknown class role: {0!r}.').format(self.role))
        require_text(code=self.code, name=self.original_name)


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
    parents: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class LibraryClass:
    uid: str
    role: str
    code: str
    name: str
    status: str
    sheet: str
    row: int
    parent: str | None = None
    ru: str = ""
    definition: str = ""
    common: str = ""
    common_row: int = 0
    short_code: str = ""

    @property
    def title(self):
        return self.ru or self.name

    @property
    def archived(self):
        return self.status == "TERMINATED"


def search_text(value):
    return " ".join(value.casefold().replace("ё", "е").split())


class ClassIndex:
    def __init__(self, entries):
        self.items = {entry.uid: entry for entry in entries}
        self.terms = {uid: tuple(search_text(v) for v in (c.code, c.name, c.ru, c.short_code) if v)
                      for uid, c in self.items.items()}

    def find(self, query, role="", include_archived=False):
        needle = search_text(query)
        hits = []
        for uid, item in self.items.items():
            if (role and item.role != role) or (item.archived and not include_archived):
                continue
            terms = self.terms[uid]
            if not needle or any(needle in s for s in terms):
                priority = 0 if not needle or needle in terms else 1 if any(s.startswith(needle) for s in terms) else 2
                hits.append((priority, item.archived, item.title.casefold(), item.role != "tag", uid))
        return [self.items[row[-1]] for row in sorted(hits)]

    def ancestors(self, uid):
        seen = {uid}
        result = []
        parent = self.items[uid].parent
        while parent:
            if parent in seen or parent not in self.items:
                raise ClassError(tr('Invalid class hierarchy.'))
            seen.add(parent)
            result.append(self.items[parent])
            parent = result[-1].parent
        return result[::-1]
