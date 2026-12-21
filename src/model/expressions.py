"""Bounded tag fragments. Parse once, never backtrack over the full user pattern."""
from src.i18n import tr
import re
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Atom:
    pattern: re.Pattern
    low: int
    high: int
    sample: str

    # The exported form must repeat exactly the bounds inspect enforces.
    @property
    def expression(self):
        raw = self.pattern.pattern
        if self.low == self.high == 1:
            return raw
        if (self.low, self.high) == (0, 1):
            return raw + "?"
        if self.low == self.high:
            return raw + "{%d}" % self.low
        return raw + "{%d,%d}" % (self.low, self.high)


TOKEN = re.compile(r"(\\.|\[(?:\\.|[^\\\]])+\]|[^\\\[\](){}?*+|^$])"
                   r"([?*+]|\{[0-9]{1,4}(?:,[0-9]{0,4})?\})?")
LIMIT = 512

# Python and ECMAScript disagree on \d, \w and \s, so every fragment is reduced
# to explicit ASCII ranges before it is compiled, sampled or exported.
SPACE = r"\t\n\v\f\r "
RANGES = {"d": "0-9", "w": "A-Za-z0-9_", "s": SPACE}


def expand_class(raw):
    body = raw[1:-1]
    out = []
    pos = 0
    if body.startswith("^"):
        out.append("^")
        pos = 1
    while pos < len(body):
        if body[pos] == "\\" and pos + 1 < len(body):
            letter = body[pos + 1]
            if letter in RANGES:
                out.append(RANGES[letter])
            elif letter in "DWS":
                raise ValueError(tr('Negated shorthand inside a class is not portable: {0}.').format(raw))
            else:
                out.append(body[pos:pos + 2])
            pos += 2
            continue
        out.append(body[pos])
        pos += 1
    return "[" + "".join(out) + "]"


# The only shorthand pair kept verbatim: it means "any character" in both engines.
UNIVERSAL = r"[\s\S]"


def canonical(raw):
    if raw in (r"[\s\S]", r"[\S\s]"):
        return UNIVERSAL
    if raw.startswith("\\") and raw[1] in "dDwWsS":
        ranges = RANGES[raw[1].lower()]
        return "[^" + ranges + "]" if raw[1].isupper() else "[" + ranges + "]"
    if raw.startswith("["):
        return expand_class(raw)
    return raw


@lru_cache(maxsize=512)
def parse(text):
    if not text or len(text) > 2048:
        raise ValueError(tr('Fragment length must be from 1 to 2048 chars.'))
    branches = [[]]
    pos = 0
    while pos < len(text):
        if text[pos] == "|" and branches[-1]:
            branches.append([])
            pos += 1
            continue
        token = TOKEN.match(text, pos)
        if not token:
            raise ValueError(tr('Check fragment at position {0}. Groups and anchors are unavailable.').format(pos + 1))
        raw, count = token.groups()
        if raw.startswith("\\") and raw[1].isalnum() and raw[1] not in "dDsSwW":
            raise ValueError(tr('Unsupported {0}.').format(raw))
        raw = canonical(raw)
        try:
            pattern = re.compile(raw)
        except (re.error, ValueError) as exc:
            raise ValueError(tr('Fragment error {0} · {1}').format(raw, exc)) from exc
        if count and count.startswith("{"):
            start, comma, end = count[1:-1].partition(",")
            lo, hi = int(start), int(end or LIMIT) if comma else int(start)
        else:
            lo, hi = {None: (1, 1), "?": (0, 1), "*": (0, LIMIT), "+": (1, LIMIT)}[count]
        if not lo <= hi <= LIMIT:
            raise ValueError(tr('Check repetition bounds (0…512).'))
        sample = next((c for c in "A01a- " + raw + "Я9Z_" if pattern.fullmatch(c)), None)
        if sample is None:
            raise ValueError(tr('For {0} cannot generate sample.').format(raw))
        branches[-1].append(Atom(pattern, lo, hi, sample * (lo or min(1, hi))))
        pos = token.end()
    if not branches[-1]:
        raise ValueError(tr('Empty alternative.'))
    return tuple(tuple(branch) for branch in branches)


@dataclass(frozen=True)
class Fragment:
    source: str
    sample: str = ""

    @property
    def expression(self):
        branches = ["".join(a.expression for a in branch) for branch in parse(self.source)]
        text = "|".join(branches)
        return "(?:" + text + ")" if len(branches) > 1 else text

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

    def inspect(self, text):
        """Count distinct block boundaries, saturating at two parses."""
        if len(text) > LIMIT:
            raise ValueError(tr('Maximum test length 512 chars.'))
        budget = 50000
        ways = {0: 1}
        farthest = 0
        failed = 1
        expected = ""
        for i, part in enumerate(self.fragments, 1):
            following = {}
            for start, count in ways.items():
                ends = set()
                for branch in parse(part.source):
                    offsets = {start}
                    for atom in branch:
                        steps = set()
                        for offset in offsets:
                            pos = offset
                            budget -= 1
                            while pos-offset < atom.high and pos < len(text) and atom.pattern.fullmatch(text[pos]):
                                pos += 1
                                budget -= 1
                            if budget < 0:
                                raise ValueError(tr('Too many possible matches. Refine repetitions.'))
                            steps.update(range(offset + atom.low, pos + 1))
                            if pos >= farthest and pos-offset < atom.high:
                                farthest, failed, expected = pos, i, atom.pattern.pattern
                        offsets = steps
                        if not offsets:
                            break
                    ends.update(offsets)
                for end in ends:
                    following[end] = min(2, following.get(end, 0) + count)
            ways = following
            if not ways:
                break
        if len(text) in ways:
            return tr('Ambiguous block boundaries') if ways[len(text)] > 1 else tr('Matches')
        pos = max(ways, default=-1)
        if pos >= farthest:
            farthest = pos
            failed = len(self.fragments)
        prefix = tr('Block {0} · position {1} · ').format(failed, farthest + 1)
        if farthest == len(text):
            return prefix + tr('missing characters, expected {0}').format(expected)
        char = text[farthest]
        if "А" <= char <= "я" or char in "Ёё":
            return prefix + tr('Cyrillic «{0}» (U+{1:04X})').format(char, ord(char))
        if char.swapcase() != char and re.fullmatch(expected, char.swapcase()):
            return prefix + tr('incorrect case «{0}»').format(char)
        if pos >= farthest:
            return prefix + tr('extra character {0!r}').format(char)
        return prefix + tr('extra or incorrect character {0!r}, expected {1}').format(char, expected)
