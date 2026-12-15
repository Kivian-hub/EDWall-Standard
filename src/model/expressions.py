"""Bounded tag fragments. Parse once, never backtrack over the full user pattern."""
import re
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Atom:
    pattern: re.Pattern
    low: int
    high: int
    sample: str


TOKEN = re.compile(r"(\\.|\[(?:\\.|[^\\\]])+\]|[^\\\[\](){}?*+|^$])"
                   r"([?*+]|\{[0-9]{1,4}(?:,[0-9]{0,4})?\})?")
LIMIT = 512


@lru_cache(maxsize=512)
def parse(text):
    if not text or len(text) > 2048:
        raise ValueError("Нужен фрагмент длиной от 1 до 2048 знаков.")
    branches = [[]]
    pos = 0
    while pos < len(text):
        if text[pos] == "|" and branches[-1]:
            branches.append([])
            pos += 1
            continue
        token = TOKEN.match(text, pos)
        if not token:
            raise ValueError(f"Проверьте фрагмент с позиции {pos+1}. Группы и якоря недоступны.")
        raw, count = token.groups()
        if raw.startswith("\\") and raw[1].isalnum() and raw[1] not in "dDsSwW":
            raise ValueError(f"Не поддерживается {raw}.")
        try:
            pattern = re.compile(raw)
        except (re.error, ValueError) as exc:
            raise ValueError(f"Ошибка фрагмента {raw} · {exc}") from exc
        if count and count.startswith("{"):
            start, comma, end = count[1:-1].partition(",")
            lo, hi = int(start), int(end or LIMIT) if comma else int(start)
        else:
            lo, hi = {None: (1, 1), "?": (0, 1), "*": (0, LIMIT), "+": (1, LIMIT)}[count]
        if not lo <= hi <= LIMIT:
            raise ValueError("Проверьте границы повторения (0…512).")
        sample = next((c for c in "A01a- " + raw + "Я9Z_" if pattern.fullmatch(c)), None)
        if sample is None:
            raise ValueError(f"Для {raw} не удалось построить образец.")
        branches[-1].append(Atom(pattern, lo, hi, sample * (lo or min(1, hi))))
        pos = token.end()
    if not branches[-1]:
        raise ValueError("Пустая альтернатива.")
    return tuple(tuple(branch) for branch in branches)


@dataclass(frozen=True)
class Fragment:
    source: str
    sample: str = ""

    @property
    def expression(self):
        if len(parse(self.source)) > 1 or self.source.startswith("{"):
            return "(?:" + self.source + ")"
        return self.source

    @property
    def example(self):
        return self.sample or "".join(a.sample for a in parse(self.source)[0])


@dataclass(frozen=True)
class Mask:
    fragments: tuple[Fragment, ...]

    @property
    def expression(self):
        return "^" + "".join(f.expression for f in self.fragments) + "$"

    @property
    def example(self):
        return "".join(f.example for f in self.fragments)
