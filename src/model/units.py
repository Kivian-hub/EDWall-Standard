"""Controlled quantity/unit model with exact explicit conversion.

Original values keep their unit identifier. Normalisation and conversion use
exact rational arithmetic; rounding is applied only when precision and a
rounding rule are requested explicitly.
"""
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import re
import unicodedata

ROUNDING = ("half_even", "half_up", "half_down", "down", "up")
STATUSES = ("active", "retired")
BASE_DIMENSIONS = ("L", "M", "T", "Theta", "N", "I", "J")
_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_CANONICAL_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")


class UnitError(ValueError):
    """Stable refusal with a machine-readable code."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _require_id(value, field):
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise UnitError("INVALID_IDENTIFIER", f"{field}: {value!r}")
    return value


def _require_text(value, field):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise UnitError("INVALID_TEXT", f"{field}: {value!r}")
    return value


def dimension(text):
    """Canonical dimension signature, for example ``L^3 T^-1``."""
    if not isinstance(text, str):
        raise UnitError("INVALID_DIMENSION", repr(text))
    value = text.strip()
    if not value or value == "1":
        return "1"
    powers = {}
    for token in value.split():
        match = re.fullmatch(r"([A-Za-z]+)(?:\^(-?[0-9]+))?", token)
        if not match or match.group(1) not in BASE_DIMENSIONS:
            raise UnitError("INVALID_DIMENSION", text)
        exponent = int(match.group(2) or "1")
        if exponent == 0:
            continue
        base = match.group(1)
        if base in powers:
            raise UnitError("INVALID_DIMENSION", text)
        powers[base] = exponent
    if not powers:
        return "1"
    return " ".join(f"{base}^{powers[base]}" if powers[base] != 1 else base
                    for base in BASE_DIMENSIONS if base in powers)


def rational(text):
    if isinstance(text, Fraction):
        return text
    if isinstance(text, int) and not isinstance(text, bool):
        return Fraction(text)
    if isinstance(text, Decimal):
        if not text.is_finite():
            raise UnitError("NONFINITE_VALUE", str(text))
        if abs(text.as_tuple().exponent) > 1000:
            raise UnitError("INVALID_VALUE", "decimal exponent exceeds 1000")
        return Fraction(text)
    if not isinstance(text, str) or not text.strip():
        raise UnitError("INVALID_VALUE", repr(text))
    value = text.strip()
    try:
        if "/" in value:
            num, den = value.split("/", 1)
            if not re.fullmatch(r"[+-]?[0-9]+", num) or not re.fullmatch(r"[+-]?[0-9]+", den):
                raise ValueError
            if int(den) == 0:
                raise ValueError
            return Fraction(int(num), int(den))
        return rational(Decimal(value))
    except (ValueError, InvalidOperation, ZeroDivisionError):
        raise UnitError("INVALID_VALUE", repr(text)) from None


def rational_text(value):
    value = rational(value)
    text = fraction_to_decimal(value)
    return text if text is not None else f"{value.numerator}/{value.denominator}"


def fraction_to_decimal(value):
    """Exact finite decimal text, or ``None`` for a repeating fraction."""
    value = rational(value)
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    numerator, denominator = abs(value.numerator), value.denominator
    twos = fives = 0
    rest = denominator
    while rest % 2 == 0:
        twos += 1
        rest //= 2
    while rest % 5 == 0:
        fives += 1
        rest //= 5
    if rest != 1:
        return None
    places = max(twos, fives)
    multiplier = 10 ** places // denominator
    digits = str(numerator * multiplier).rjust(places + 1, "0")
    if places == 0:
        return sign + digits
    whole, frac = digits[:-places], digits[-places:].rstrip("0")
    return sign + whole + ("." + frac if frac else "")


def parse_canonical(text):
    if not isinstance(text, str) or not _CANONICAL_DECIMAL.fullmatch(text):
        raise UnitError("INVALID_VALUE", f"noncanonical decimal {text!r}")
    try:
        return Fraction(Decimal(text))
    except InvalidOperation:
        raise UnitError("INVALID_VALUE", repr(text)) from None


def parse_display(text, locale="en"):
    """Parse screen input. Russian uses a local comma; exchange text uses dot."""
    if not isinstance(text, str):
        raise UnitError("INVALID_VALUE", repr(text))
    if locale.lower().startswith("ru"):
        if not re.fullmatch(r"-?(0|[1-9][0-9]*)(,[0-9]+)?", text):
            raise UnitError("INVALID_VALUE", f"local decimal required: {text!r}")
        return parse_canonical(text.replace(",", "."))
    return parse_canonical(text)


def format_display(text, locale="en"):
    parse_canonical(text)
    return text.replace(".", ",") if locale.lower().startswith("ru") else text


def _round_integer(value, mode):
    if mode not in ROUNDING:
        raise UnitError("INVALID_ROUNDING", str(mode))
    sign = -1 if value < 0 else 1
    scaled = abs(value)
    floor = scaled.numerator // scaled.denominator
    remainder = scaled - floor
    if remainder == 0:
        rounded = floor
    elif mode == "down":
        rounded = floor
    elif mode == "up":
        rounded = floor + 1
    elif remainder * 2 > 1:
        rounded = floor + 1
    elif remainder * 2 < 1:
        rounded = floor
    elif mode == "half_even":
        rounded = floor if floor % 2 == 0 else floor + 1
    elif mode == "half_up":
        rounded = floor + 1
    else:  # half_down
        rounded = floor
    return sign * rounded


def format_fraction(value, precision=None, rounding=None):
    """Return (canonical text, rounded flag). Never rounds implicitly."""
    value = rational(value)
    if precision is None:
        if rounding not in (None, ""):
            raise UnitError("INVALID_ROUNDING", "rounding requires precision")
        text = fraction_to_decimal(value)
        if text is None:
            raise UnitError("IMPLICIT_ROUNDING",
                            "exact value has a repeating decimal; specify precision and rounding")
        return text, False
    if type(precision) is not int or not 0 <= precision <= 30:
        raise UnitError("INVALID_ROUNDING", f"precision {precision!r}")
    if rounding not in ROUNDING:
        raise UnitError("INVALID_ROUNDING", f"unknown rounding rule {rounding!r}")
    units = _round_integer(value * (10 ** precision), rounding)
    rounded = Fraction(units, 10 ** precision)
    sign = "-" if units < 0 else ""
    digits = str(abs(units)).rjust(precision + 1, "0")
    if precision == 0:
        text = sign + digits
    else:
        text = sign + digits[:-precision] + "." + digits[-precision:]
    return text, rounded != value


@dataclass(frozen=True)
class QuantityKind:
    id: str
    code: str
    name_en: str
    name_ru: str
    dimension: str
    base_unit_id: str
    semantic: str = ""
    scope: str = "global"
    origin: str = "SOMA"
    version: str = "1"
    status: str = "active"

    def __post_init__(self):
        _require_id(self.id, "id")
        _require_id(self.code, "code")
        _require_text(self.name_en, "name_en")
        _require_text(self.name_ru, "name_ru")
        _require_text(self.base_unit_id, "base_unit_id")
        object.__setattr__(self, "dimension", dimension(self.dimension))
        if self.status not in STATUSES:
            raise UnitError("INVALID_STATUS", self.status)
        if self.semantic:
            _require_text(self.semantic, "semantic")
        for field in ("scope", "origin", "version"):
            _require_text(getattr(self, field), field)


@dataclass(frozen=True)
class Unit:
    id: str
    code: str
    symbol: str
    name_en: str
    name_ru: str
    quantity_kind_id: str
    dimension: str
    scale: str = "1"
    offset: str = "0"
    semantic: str = ""
    scope: str = "global"
    origin: str = "SOMA"
    version: str = "1"
    status: str = "active"

    def __post_init__(self):
        _require_id(self.id, "id")
        _require_id(self.code, "code")
        _require_text(self.symbol, "symbol")
        _require_text(self.name_en, "name_en")
        _require_text(self.name_ru, "name_ru")
        _require_text(self.quantity_kind_id, "quantity_kind_id")
        object.__setattr__(self, "dimension", dimension(self.dimension))
        scale = rational(self.scale)
        if scale <= 0:
            raise UnitError("INVALID_UNIT", "scale must be positive")
        rational(self.offset)
        object.__setattr__(self, "scale", rational_text(scale))
        object.__setattr__(self, "offset", rational_text(rational(self.offset)))
        if self.status not in STATUSES:
            raise UnitError("INVALID_STATUS", self.status)
        if self.semantic:
            _require_text(self.semantic, "semantic")
        for field in ("scope", "origin", "version"):
            _require_text(getattr(self, field), field)


@dataclass(frozen=True)
class UnitAlias:
    id: str
    alias: str
    unit_id: str
    scope: str = "global"


@dataclass(frozen=True)
class PropertyUnitSpec:
    id: str
    attribute_code: str
    quantity_kind_id: str
    allowed_units: tuple[str, ...]
    preferred_unit_id: str
    minimum: str = ""
    maximum: str = ""
    precision: int | None = None
    rounding: str = ""
    conversion_version: str = "1"
    exception_reason: str = ""

    def __post_init__(self):
        _require_id(self.id, "id")
        _require_text(self.attribute_code, "attribute_code")
        _require_text(self.quantity_kind_id, "quantity_kind_id")
        if not self.allowed_units or len(set(self.allowed_units)) != len(self.allowed_units):
            raise UnitError("INVALID_PROPERTY", "allowed units must be non-empty and unique")
        for unit_id in self.allowed_units:
            _require_text(unit_id, "allowed unit")
        _require_text(self.preferred_unit_id, "preferred_unit_id")
        if self.minimum:
            parse_canonical(self.minimum)
        if self.maximum:
            parse_canonical(self.maximum)
        if self.minimum and self.maximum:
            if parse_canonical(self.minimum) > parse_canonical(self.maximum):
                raise UnitError("INVALID_RANGE", "minimum exceeds maximum")
        if self.precision is not None:
            if type(self.precision) is not int or not 0 <= self.precision <= 30:
                raise UnitError("INVALID_ROUNDING", f"precision {self.precision!r}")
            if self.rounding not in ROUNDING:
                raise UnitError("INVALID_ROUNDING", f"unknown rounding rule {self.rounding!r}")
        elif self.rounding:
            raise UnitError("INVALID_ROUNDING", "rounding requires precision")
        _require_text(self.conversion_version, "conversion_version")


@dataclass(frozen=True)
class ValueRecord:
    id: str
    attribute_code: str
    original_value: str
    original_unit_id: str
    normalized_value: str
    normalized_unit_id: str
    formula: str
    conversion_version: str
    rounded: bool = False


@dataclass(frozen=True)
class ConversionResult:
    original_value: str
    original_unit_id: str
    value: str
    unit_id: str
    formula: str
    exact: str
    rounded: bool
    precision: int | None
    rounding: str
    conversion_version: str


def _alias_key(text):
    return unicodedata.normalize("NFC", text.strip())


class UnitRegistry:
    """Versioned dictionaries, property specifications and stored original values."""

    def __init__(self, version="1"):
        self.version = _require_text(str(version), "version")
        self.kinds = {}
        self.units = {}
        self.aliases = {}
        self.alias_records = {}
        self.properties = {}
        self.properties_by_attribute = {}
        self.values = {}
        self.exceptions = []
        self.revisions = []

    # Dictionaries ---------------------------------------------------------
    def add_kind(self, kind):
        if kind.id in self.kinds:
            raise UnitError("DUPLICATE_ID", kind.id)
        if any(existing.code.casefold() == kind.code.casefold() for existing in self.kinds.values()):
            raise UnitError("DUPLICATE_CODE", kind.code)
        self.kinds[kind.id] = kind
        return kind

    def add_unit(self, unit):
        if unit.id in self.units:
            raise UnitError("DUPLICATE_ID", unit.id)
        if any(existing.code.casefold() == unit.code.casefold() for existing in self.units.values()):
            raise UnitError("DUPLICATE_CODE", unit.code)
        kind = self.kinds.get(unit.quantity_kind_id)
        if kind is None:
            raise UnitError("UNKNOWN_QUANTITY", unit.quantity_kind_id)
        if unit.dimension != kind.dimension:
            raise UnitError("INCOMPATIBLE_DIMENSION",
                            f"{unit.id}: {unit.dimension} != {kind.dimension}")
        semantic = unit.semantic or kind.semantic
        if kind.semantic and semantic != kind.semantic:
            raise UnitError("INCOMPATIBLE_SEMANTIC",
                            f"{unit.id}: {semantic} != {kind.semantic}")
        unit = replace(unit, semantic=semantic)
        for existing in self.units.values():
            if existing.status == "active" and existing.symbol == unit.symbol \
                    and existing.quantity_kind_id == unit.quantity_kind_id:
                raise UnitError("ALIAS_CONFLICT",
                                f"symbol {unit.symbol!r} already maps to {existing.id}")
        self.units[unit.id] = unit
        return unit

    def add_alias(self, alias_id, alias, unit_id, scope="global"):
        _require_id(alias_id, "alias id")
        if alias_id in self.alias_records:
            raise UnitError("DUPLICATE_ID", alias_id)
        unit = self.units.get(unit_id)
        if unit is None:
            raise UnitError("UNKNOWN_UNIT", unit_id)
        key = _alias_key(alias)
        if not key:
            raise UnitError("INVALID_TEXT", "empty alias")
        competing = set(self.aliases.get(key, ()))
        competing.update(other.id for other in self.units.values()
                         if key in (other.code, other.symbol))
        for other_id in sorted(competing):
            other = self.units[other_id]
            if other.id != unit.id and other.status == "active" \
                    and other.quantity_kind_id == unit.quantity_kind_id:
                raise UnitError("ALIAS_CONFLICT",
                                f"{key!r} maps to both {other.id} and {unit.id}")
        self.aliases.setdefault(key, set()).add(unit.id)
        record = UnitAlias(alias_id, key, unit_id, scope)
        self.alias_records[alias_id] = record
        return record

    def add_exception(self, from_kind, to_kind, reason, author=""):
        if from_kind not in self.kinds:
            raise UnitError("UNKNOWN_QUANTITY", from_kind)
        if to_kind not in self.kinds:
            raise UnitError("UNKNOWN_QUANTITY", to_kind)
        if not isinstance(reason, str) or not reason.strip():
            raise UnitError("EXCEPTION_REASON_REQUIRED", "conversion exception requires a reason")
        if self.kinds[from_kind].dimension != self.kinds[to_kind].dimension:
            raise UnitError("INCOMPATIBLE_DIMENSION",
                            f"{from_kind} and {to_kind} dimensions differ")
        if any(e["from_kind"] == from_kind and e["to_kind"] == to_kind
               and e["registry_version"] == self.version for e in self.exceptions):
            raise UnitError("DUPLICATE_ID", f"exception {from_kind}->{to_kind}")
        row = dict(id=f"{from_kind}->{to_kind}@{self.version}",
                   from_kind=from_kind, to_kind=to_kind, reason=reason.strip(),
                   author=author, registry_version=self.version)
        self.exceptions.append(row)
        return row

    def add_property(self, spec):
        if spec.id in self.properties:
            raise UnitError("DUPLICATE_ID", spec.id)
        if spec.attribute_code in self.properties_by_attribute:
            raise UnitError("DUPLICATE_CODE", spec.attribute_code)
        kind = self.kinds.get(spec.quantity_kind_id)
        if kind is None:
            raise UnitError("UNKNOWN_QUANTITY", spec.quantity_kind_id)
        for unit_id in spec.allowed_units:
            unit = self.units.get(unit_id)
            if unit is None:
                raise UnitError("UNKNOWN_UNIT", unit_id)
            if unit.status != "active":
                raise UnitError("UNIT_RETIRED", unit_id)
            if unit.quantity_kind_id != kind.id:
                if not spec.exception_reason.strip():
                    raise UnitError("EXCEPTION_REASON_REQUIRED",
                                    f"{unit_id} does not belong to {kind.id}")
                other = self.kinds.get(unit.quantity_kind_id)
                if other is None or other.dimension != kind.dimension:
                    raise UnitError("INCOMPATIBLE_DIMENSION",
                                    f"{unit_id} cannot be used for {kind.id}")
                pair = (unit.quantity_kind_id, kind.id)
                if not any(e["from_kind"] == pair[0] and e["to_kind"] == pair[1]
                           and e["registry_version"] == self.version for e in self.exceptions):
                    self.add_exception(pair[0], pair[1], spec.exception_reason)
                if not any(e["from_kind"] == kind.id and e["to_kind"] == pair[0]
                           and e["registry_version"] == self.version for e in self.exceptions):
                    self.add_exception(kind.id, pair[0], spec.exception_reason)
        if spec.preferred_unit_id not in spec.allowed_units:
            raise UnitError("PREFERRED_NOT_ALLOWED", spec.preferred_unit_id)
        if spec.conversion_version != self.version:
            raise UnitError("CONVERSION_VERSION_MISMATCH",
                            f"{spec.conversion_version} != {self.version}")
        self.properties[spec.id] = spec
        self.properties_by_attribute[spec.attribute_code] = spec
        return spec

    # Resolution and conversion -------------------------------------------
    def _kind(self, reference):
        kind = self.kinds.get(reference)
        if kind is None:
            kind = next((k for k in self.kinds.values()
                         if k.code == reference or k.id == reference), None)
        if kind is None:
            raise UnitError("UNKNOWN_QUANTITY", str(reference))
        return kind

    def _exception(self, source_kind, target_kind):
        return source_kind.dimension == target_kind.dimension and any(
            e["from_kind"] == source_kind.id and e["to_kind"] == target_kind.id
            and e["reason"].strip() and e["registry_version"] == self.version
            for e in self.exceptions)

    def resolve_unit(self, reference, quantity_kind=None, *, outbound=False):
        if not isinstance(reference, str) or not reference.strip():
            raise UnitError("UNKNOWN_UNIT", repr(reference))
        kind = self._kind(quantity_kind) if quantity_kind is not None else None

        def matches(unit):
            if kind is None or unit.quantity_kind_id == kind.id:
                return True
            other = self.kinds[unit.quantity_kind_id]
            return self._exception(kind, other) if outbound else self._exception(other, kind)

        if reference in self.units:
            unit = self.units[reference]
            if unit.status != "active":
                raise UnitError("UNIT_RETIRED", reference)
            if not matches(unit):
                raise UnitError("INCOMPATIBLE_QUANTITY", f"{unit.id} is not a {kind.id} unit")
            return unit
        key = _alias_key(reference)
        candidates = set(self.aliases.get(key, ()))
        for unit in self.units.values():
            if unit.status == "active" and (unit.code == key or unit.symbol == key):
                candidates.add(unit.id)
        active = [unit for uid in candidates if (unit := self.units[uid]).status == "active"]
        if kind is not None:
            local = [unit for unit in active if unit.quantity_kind_id == kind.id]
            active = local or [unit for unit in active if matches(unit)]
        if not active:
            raise UnitError("UNKNOWN_UNIT", reference)
        if len(active) > 1:
            raise UnitError("AMBIGUOUS_ALIAS",
                            f"{reference!r}: {', '.join(sorted(u.id for u in active))}")
        return active[0]

    def _compatible(self, source, target):
        if source.quantity_kind_id == target.quantity_kind_id:
            return
        source_kind, target_kind = self._kind(source.quantity_kind_id), self._kind(
            target.quantity_kind_id)
        if source_kind.dimension != target_kind.dimension:
            raise UnitError("INCOMPATIBLE_DIMENSION",
                            f"{source.id} ({source_kind.dimension}) -> "
                            f"{target.id} ({target_kind.dimension})")
        if source_kind.semantic != target_kind.semantic:
            code = "INCOMPATIBLE_SEMANTIC"
        else:
            code = "INCOMPATIBLE_QUANTITY"
        if not self._exception(source_kind, target_kind):
            raise UnitError(code, f"{source_kind.id} -> {target_kind.id} without explicit exception")

    def convert(self, value, from_ref, to_ref, *, quantity_kind=None,
                conversion_version=None, precision=None, rounding=None):
        if conversion_version is not None and conversion_version != self.version:
            raise UnitError("CONVERSION_VERSION_MISMATCH",
                            f"{conversion_version} != {self.version}")
        source = self.resolve_unit(from_ref, quantity_kind)
        target = self.resolve_unit(to_ref, quantity_kind, outbound=True)
        self._compatible(source, target)
        if isinstance(value, str):
            value_text = value
            amount = parse_canonical(value)
        else:
            amount = rational(value)
            exact_text = fraction_to_decimal(amount)
            if exact_text is None:
                raise UnitError("INVALID_VALUE", "supply a canonical decimal string")
            value_text = exact_text
        scale_a, offset_a = rational(source.scale), rational(source.offset)
        scale_b, offset_b = rational(target.scale), rational(target.offset)
        exact = (amount * scale_a + offset_a - offset_b) / scale_b
        result_text, rounded = format_fraction(exact, precision, rounding)
        formula = (f"({value_text} {source.code} * {source.scale} + {source.offset}"
                   f" - {target.offset}) / {target.scale} [{target.code}]"
                   f" = {result_text} {target.code}")
        return ConversionResult(original_value=value_text, original_unit_id=source.id,
                                value=result_text, unit_id=target.id, formula=formula,
                                exact=f"{exact.numerator}/{exact.denominator}",
                                rounded=rounded, precision=precision, rounding=rounding or "",
                                conversion_version=self.version)

    def normalize(self, value, unit_ref, *, quantity_kind=None, conversion_version=None,
                  precision=None, rounding=None):
        source = self.resolve_unit(unit_ref, quantity_kind)
        kind = self._kind(source.quantity_kind_id)
        return self.convert(value, source.id, kind.base_unit_id,
                            quantity_kind=kind.id,
                            conversion_version=conversion_version,
                            precision=precision, rounding=rounding)

    # Values ------------------------------------------------------------------
    def store_value(self, value_id, attribute_code, original_value, unit_ref):
        _require_id(value_id, "value id")
        if value_id in self.values:
            raise UnitError("DUPLICATE_ID", value_id)
        spec = self.properties_by_attribute.get(attribute_code)
        if spec is None:
            raise UnitError("UNKNOWN_PROPERTY", attribute_code)
        unit = self.resolve_unit(unit_ref, spec.quantity_kind_id)
        if unit.id not in spec.allowed_units:
            raise UnitError("UNIT_NOT_ALLOWED", f"{unit.id} for {attribute_code}")
        if spec.conversion_version != self.version:
            raise UnitError("CONVERSION_VERSION_MISMATCH",
                            f"{spec.conversion_version} != {self.version}")
        original_text = original_value
        if isinstance(original_value, str):
            amount = parse_canonical(original_value)
        else:
            amount = rational(original_value)
            text = fraction_to_decimal(amount)
            if text is None:
                raise UnitError("INVALID_VALUE", "store a canonical decimal string")
            original_text = text
        preferred = self.resolve_unit(spec.preferred_unit_id, spec.quantity_kind_id)
        # Exact conversion to the preferred unit for validation, then explicit rounding.
        source = unit
        exact = ((amount * rational(source.scale) + rational(source.offset)
                  - rational(preferred.offset)) / rational(preferred.scale))
        if spec.minimum and exact < parse_canonical(spec.minimum):
            raise UnitError("OUT_OF_RANGE", f"{original_text} {source.id} < {spec.minimum}")
        if spec.maximum and exact > parse_canonical(spec.maximum):
            raise UnitError("OUT_OF_RANGE", f"{original_text} {source.id} > {spec.maximum}")
        result = self.convert(original_text, source.id, preferred.id,
                              quantity_kind=spec.quantity_kind_id,
                              conversion_version=spec.conversion_version,
                              precision=spec.precision, rounding=spec.rounding or None)
        record = ValueRecord(id=value_id, attribute_code=attribute_code,
                             original_value=original_text, original_unit_id=source.id,
                             normalized_value=result.value,
                             normalized_unit_id=preferred.id, formula=result.formula,
                             conversion_version=self.version, rounded=result.rounded)
        self.values[value_id] = record
        return record

    def add_value_record(self, record):
        _require_id(record.id, "value id")
        if record.id in self.values:
            raise UnitError("DUPLICATE_ID", record.id)
        if record.original_unit_id not in self.units:
            raise UnitError("UNKNOWN_UNIT", record.original_unit_id)
        if record.normalized_unit_id not in self.units:
            raise UnitError("UNKNOWN_UNIT", record.normalized_unit_id)
        parse_canonical(record.original_value)
        if fraction_to_decimal(rational(record.normalized_value)) is None:
            raise UnitError("INVALID_VALUE", record.normalized_value)
        _require_text(record.formula, "formula")
        _require_text(record.conversion_version, "conversion_version")
        self.values[record.id] = record
        return record

    # Lifecycle and revisions -------------------------------------------------
    def _unit_uses(self, unit_id):
        uses = []
        for kind in self.kinds.values():
            if kind.base_unit_id == unit_id:
                uses.append(f"quantity {kind.id} base")
        for spec in self.properties.values():
            if unit_id in spec.allowed_units or spec.preferred_unit_id == unit_id:
                uses.append(f"property {spec.id}")
        for record in self.values.values():
            if unit_id in (record.original_unit_id, record.normalized_unit_id):
                uses.append(f"value {record.id}")
        return uses

    def delete_unit(self, unit_id, *, force=False):
        if unit_id not in self.units:
            raise UnitError("UNKNOWN_UNIT", unit_id)
        uses = self._unit_uses(unit_id)
        if uses and not force:
            raise UnitError("UNIT_IN_USE", f"{unit_id}: {', '.join(uses)}")
        del self.units[unit_id]
        for key in list(self.aliases):
            self.aliases[key].discard(unit_id)
            if not self.aliases[key]:
                del self.aliases[key]
        for alias_id in [k for k, r in self.alias_records.items() if r.unit_id == unit_id]:
            del self.alias_records[alias_id]
        return unit_id

    def retire_unit(self, unit_id):
        unit = self.units.get(unit_id)
        if unit is None:
            raise UnitError("UNKNOWN_UNIT", unit_id)
        uses = self._unit_uses(unit_id)
        if uses:
            raise UnitError("UNIT_IN_USE", f"{unit_id}: {', '.join(uses)}")
        self.units[unit_id] = replace(unit, status="retired")
        return self.units[unit_id]

    def revise_unit(self, unit_id, **changes):
        unit = self.units.get(unit_id)
        if unit is None:
            raise UnitError("UNKNOWN_UNIT", unit_id)
        if "id" in changes and changes["id"] != unit_id:
            raise UnitError("IMMUTABLE_ID", "unit identifier cannot change")
        if "quantity_kind_id" in changes and changes["quantity_kind_id"] != unit.quantity_kind_id:
            raise UnitError("IMMUTABLE_ID", "quantity kind cannot change in place")
        changes.pop("id", None)
        changes.pop("quantity_kind_id", None)
        if self._unit_uses(unit_id) and (
                "scale" in changes or "offset" in changes or "dimension" in changes):
            raise UnitError("CONVERSION_VERSION_MISMATCH",
                            "create a new conversion revision before changing scale or offset of a used unit")
        updated = replace(unit, **changes)
        self.units[unit_id] = updated
        self.revisions.append(dict(id=unit_id, version=updated.version,
                                   symbol=updated.symbol))
        return updated

    def clone_revision(self, version):
        """Copy dictionaries and stored IDs into a new conversion version."""
        from copy import deepcopy
        other = deepcopy(self)
        other.version = _require_text(str(version), "version")
        other.exceptions = []
        other.revisions = []
        # Properties pin a conversion version; keep IDs and require explicit repin.
        return other

    def rows(self):
        from src.exchange.units import export_rows
        return export_rows(self)

    def snapshot(self):
        import json
        return json.dumps(self.rows(), ensure_ascii=False, sort_keys=True)

    def display(self, record, locale="en"):
        return format_display(record.normalized_value, locale)

    @classmethod
    def from_rows(cls, tables, *, encoded=False):
        from src.exchange.units import import_rows
        return import_rows(tables, encoded=encoded)
