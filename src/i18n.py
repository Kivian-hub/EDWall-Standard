"""Translate interface literals only. Request threads never share a selected language."""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from src.ru_ui import MESSAGES

LANGUAGES = {"en": "English", "ru": "Русский"}
_current = ContextVar("soma_language", default="en")


def language():
    return _current.get()


def select_language(code):
    return _current.set(code if code in LANGUAGES else "en")


@contextmanager
def using_language(code):
    previous = select_language(code)
    try:
        yield
    finally:
        _current.reset(previous)


def tr(message):
    return MESSAGES.get(message, message) if language() == "ru" else message


def labels(messages):
    return {key: tr(value) for key, value in messages.items()}


def preference(folder: Path):
    try:
        value = (folder / "language.txt").read_text("ascii").strip()
    except (OSError, UnicodeError):
        return "en"
    return value if value in LANGUAGES else "en"


def save_language(folder: Path, code):
    if code not in LANGUAGES:
        raise ValueError(code)
    (folder / "language.txt").write_text(code, encoding="ascii")
