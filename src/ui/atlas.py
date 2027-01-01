"""Apply the bundled interface role colors to the existing Qt controls."""
from functools import lru_cache
from pathlib import Path
import re

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


@lru_cache(maxsize=6)
def tokens(scheme, appearance="atlas"):
    source = (Path(__file__).resolve().parents[1] / "server/atlas-tokens.css").read_text("utf-8")
    rules = re.findall(r"(:root[^{}]+)\{([^{}]+)\}", source)
    values = {}
    for selector, declarations in rules:
        family = re.search(r"data-interface=(\w+)", selector)
        if family and family[1] != appearance:
            continue
        if selector.endswith("[data-density=compact]") or ("data-theme=dark" in selector and scheme != "dark"):
            continue
        values.update(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,8})\b", declarations))
    return values


# Existing style colours are assigned semantic roles so both palettes use the same QSS.
ROLES = {
    "ink": "182641 334a70 384d6a",
    "muted": "586986 74819a 697996 485e7d 425d80 516482 415776 456080",
    "wash": "f5f7fb f5f8fc eef2f9 eef3fa ebeff5 f7f9fc eaf0fa edf3ff eff4ff",
    "sheet": "f3f6fb f4f9ff",
    "surface": "ffffff",
    "line": "dce3ee e1e6ef dae2ee edf0f6 e0e7f2 e3ecfc",
    "rule": "cdd7e5 c6d1e0 b5c4da 8098bb",
    "tint": "e1ebff e2ebfc dce8ff e4edff e5eeff",
    "accent": "2454d6 1a43b5 15378f",
    "link": "193faa 1647b8 1849bc 194dcf 153c95",
    "focus": "4777ed 142e73 3565e0 95b2f5",
    "bad": "b22938 ae3027",
    "warn": "906008",
    "good": "13705f",
    "tone": "c7dbff dfecff",
    "dim": "6086ee 5880e6",
}
LEGACY_ROLES = {"#" + color: role for role, colors in ROLES.items() for color in colors.split()}


def color(value):
    app = QApplication.instance()
    theme = getattr(app, "atlas_theme", None)
    return theme.colors.get(LEGACY_ROLES.get(value.lower(), value), value) if theme else value


def _stylesheet(source):
    app = QApplication.instance()
    theme = getattr(app, "atlas_theme", None)
    if not theme or not theme.colors:
        return source
    source = re.sub(r"#[0-9a-fA-F]{6}\b", lambda item: color(item[0]), source)
    source = re.sub(r"(?<![-\w])color:\s*white\b", "color:" + theme.colors["on"], source)
    source = re.sub(r":\s*white\b", ":" + theme.colors["surface"], source)
    # Inline declarations cannot be followed by a selector in Qt stylesheets.
    # Keep widget-local overrides intact. The parent styles the title.
    if "{" not in source:
        return source
    if theme.density == "compact":
        source += (
            "\nQPushButton { height: 30px; padding: 0 10px; }"
            "\nQLineEdit, QPlainTextEdit { padding: 5px 8px; }"
            "\nQLineEdit:focus, QPlainTextEdit:focus { padding: 4px 7px; }"
        )
    if theme.appearance == "studio":
        focus = theme.colors["focus"]
        return source + (
            '\nQLabel#title { font-weight: 650; font-size: 21px; }'
            f'\nQPushButton:focus, QLineEdit:focus, QListWidget:focus {{ border: 3px solid {focus}; }}'
        )
    if theme.appearance == "eims":
        return source + '\nQLabel#title { font-family: "Segoe UI"; font-weight: 600; }'
    source += '\nQLabel#title { font-family: "Georgia", "Times New Roman"; font-weight: 400; }'
    return re.sub(r"border-radius:\s*[0-9]+px", "border-radius:1px", source)


def apply_style(widget, source):
    widget.atlas_source_style = source
    widget.setStyleSheet(_stylesheet(source))


class Theme:
    def __init__(self, app, root):
        self.app = app
        self.settings = QSettings(str(root / "appearance.ini"), QSettings.Format.IniFormat) if root is not None else None
        self.appearance = self.settings.value("appearance", "atlas") if self.settings else "atlas"
        self.mode = self.settings.value("theme", "system") if self.settings else "system"
        if self.appearance not in ("eims", "atlas", "studio"):
            self.appearance = "atlas"
        if self.mode not in ("light", "dark", "system"):
            self.mode = "system"
        self.density = "compact" if self.settings and self.settings.value("density") == "compact" else "regular"
        self.colors = {}
        app.styleHints().colorSchemeChanged.connect(self.apply)

    def configure(self, *, appearance=None, mode=None, density=None):
        if appearance is not None:
            self.appearance = appearance if appearance in ("studio", "eims") else "atlas"
        if density is not None:
            self.density = "compact" if density == "compact" else "regular"
        if mode is not None:
            self.mode = mode if mode in ("light", "dark") else "system"
        if self.settings:
            self.settings.setValue("appearance", self.appearance)
            self.settings.setValue("theme", self.mode)
            self.settings.setValue("density", self.density)
            self.settings.sync()
        self.apply()

    def apply(self):
        system = self.app.styleHints().colorScheme()
        scheme = ("dark" if system == Qt.ColorScheme.Dark else "light") if self.mode == "system" else self.mode
        self.colors = tokens(scheme, self.appearance)
        palette = QPalette()
        mappings = {
            "Window": "paper", "WindowText": "ink", "Base": "surface",
            "AlternateBase": "wash", "Text": "ink", "Button": "surface",
            "ButtonText": "ink", "Highlight": "accent", "HighlightedText": "on",
            "ToolTipBase": "ink", "ToolTipText": "paper", "Link": "link",
            "LinkVisited": "active", "PlaceholderText": "muted",
        }
        for role, token in mappings.items():
            palette.setColor(getattr(QPalette.ColorRole, role), QColor(self.colors[token]))
        for role in ("WindowText", "Text", "ButtonText"):
            palette.setColor(QPalette.ColorGroup.Disabled, getattr(QPalette.ColorRole, role), QColor(self.colors["muted"]))
        self.app.setPalette(palette)
        for widget in self.app.allWidgets():
            source = getattr(widget, "atlas_source_style", None)
            if source is not None:
                widget.setStyleSheet(_stylesheet(source))
            refresh_image = getattr(widget, "atlas_refresh_image", None)
            if refresh_image is not None:
                refresh_image()
            widget.update()
