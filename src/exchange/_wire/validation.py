# EDWall contributors, Apache-2.0. Adapted for in-package exchange.
"""Strict offline reader for the closed vocabulary of the bundled schemas."""
import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).with_name("schemas")
PROFILES = json.loads((ROOT / "profiles.json").read_bytes())["kinds"]
SCHEMAS = {p.name.split(".")[0]: json.loads(p.read_bytes()) for p in ROOT.glob("*.schema.json")}
LOGICAL = {p.name.split(".")[0]: json.loads(p.read_bytes()) for p in (ROOT / "logical").glob("*.json")}
DECIMAL = r"-?(0|[1-9][0-9]*)(\.[0-9]+)?"
UTC = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
MIB = 1024 ** 2


class ContractError(ValueError):
    def __init__(self, code="INVALID_PACKAGE", locator="package", expected="valid contract"):
        self.code = code
        self.locator = locator
        self.expected = expected
        self.retryable = code in {"REVISION_UNAVAILABLE", "STALE_REVISION"}
        self.action = "Restore the pinned input" if self.retryable else "Check the source and resubmit"
        super().__init__(f"{code} at {locator}: expected {expected}")


def require(ok, locator, expected="valid contract", code="INVALID_PACKAGE"):
    if not ok:
        raise ContractError(code, locator, expected)


def limit(value, maximum, at):
    require(value <= maximum, at, f"at most {maximum}, observed {value}", "INPUT_LIMIT")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def utc(value, at):
    require(isinstance(value, str) and re.fullmatch(UTC, value), at, "UTC seconds")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ContractError(locator=at, expected="calendar time") from None


def dump(value):
    try:
        return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    except (ValueError, TypeError, RecursionError):
        raise ContractError(locator="JSON") from None


def _pairs(items):
    obj = dict(items)
    require(len(obj) == len(items), "JSON", "unique keys")
    return obj


def _number(token):
    result = float(token)
    require(math.isfinite(result), "JSON", "finite number")
    return result


def parse(data):
    try:
        value = json.loads(data.decode("utf8"), object_pairs_hook=_pairs,
                           parse_float=_number, parse_constant=_number)
        # Reject unpaired surrogates even when escaped in the original JSON.
        json.dumps(value, ensure_ascii=False).encode()
        return value
    except ContractError:
        raise
    except (ValueError, RecursionError, OverflowError):
        raise ContractError(locator="JSON", expected="strict UTF-8 JSON") from None


_TYPES = {"integer": int, "array": list, "string": str, "object": dict,
          "null": type(None), "boolean": bool}


def validate(value, schema, at="payload"):
    if "$ref" in schema:
        schema = SCHEMAS["manifest"]["definitions"][schema["$ref"].split("/")[-1]]
    if "anyOf" in schema:
        for item in schema["anyOf"]:
            try:
                validate(value, item, at)
                return
            except ContractError as exc:
                if exc.code != "INVALID_PACKAGE":
                    raise
        raise ContractError(locator=at)
    if "const" in schema:
        require(value == schema["const"], at)
    if "enum" in schema:
        require(value in schema["enum"], at)
    if "type" not in schema:
        return
    require(type(value) is _TYPES[schema["type"]], at, schema["type"])
    if type(value) is dict:
        props = schema.get("properties", {})
        require(value.keys() >= set(schema.get("required", ())), at, "required fields")
        require(schema.get("additionalProperties", True) or value.keys() <= props.keys(), at, "known fields")
        require(len(value) >= schema.get("minProperties", 0), at)
        for key, child in props.items():
            if key in value:
                validate(value[key], child, at + "." + key)
        if "if" in schema:
            partial = value["completeness"] == "partial"
            require(bool(value["limitations"]) == partial, "limitations", "reasons only for partial")
    elif type(value) is list:
        limit(len(value), 2_000_000, at)
        require(len(value) >= schema.get("minItems", 0), at)
        if schema.get("uniqueItems"):
            require(len({json.dumps(x, sort_keys=True) for x in value}) == len(value), at, "unique items")
        for index, child in enumerate(value):
            validate(child, schema["items"], f"{at}[{index}]")
    elif type(value) is str:
        require(len(value) >= schema.get("minLength", 0), at)
        if "maxLength" in schema:
            limit(len(value), schema["maxLength"], at)
        if "pattern" in schema:
            require(re.fullmatch(schema["pattern"], value), at, schema["pattern"])
            if schema["pattern"] == "^" + UTC + "$":
                utc(value, at)
    elif type(value) is int:
        require(schema.get("minimum", value) <= value <= schema.get("maximum", value), at)
