"""The one definition of a style (ADR-005, ADR-006): the token contract every style sets, the
contrast pairs it must pass, the typed registry and its error. Brand knows nothing of decks."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

COLOR = "color"
FONT = "fontFamily"

# Every token is required: the CSS custom property the engine reads, and its type.
TOKENS: dict[str, str] = {
    "--bg": COLOR,  # slide background
    "--surface": COLOR,  # page surface behind the slides
    "--text": COLOR,
    "--muted": COLOR,
    "--accent": COLOR,  # marks and rules: the progress bar
    "--accent-text": COLOR,  # accent used as text: the cover kicker
    "--track": COLOR,  # hairline and progress track
    "--font-display": FONT,
    "--font-body": FONT,
    "--font-mono": FONT,  # code, kickers and counters
}

# (foreground, background, required ratio): WCAG 1.4.3 for text, ADR-008 for the accent mark.
CONTRAST_PAIRS: tuple[tuple[str, str, float], ...] = (
    ("--text", "--bg", 4.5),
    ("--muted", "--bg", 4.5),
    ("--accent-text", "--bg", 4.5),
    ("--text", "--surface", 4.5),
    ("--muted", "--surface", 4.5),
    ("--accent-text", "--surface", 4.5),  # the card tag
    ("--accent", "--bg", 3.0),
)


@dataclass(frozen=True)
class Scrim:
    """A translucent backing laid over a picture, and the colour of the marks on it."""

    backing: str
    alpha: float
    mark: str


# The engine's one scrim (ADR-008): marks on a picture lie on it, so they read on a
# light and on a dark poster. Not a style token yet; a later styles issue may make it one.
SCRIM = Scrim(backing="#000000", alpha=0.6, mark="#FFFFFF")
# The engine custom properties a layout may read besides TOKENS, set from SCRIM.
SCRIM_TOKENS = ("--scrim", "--scrim-mark")

Mode = Literal["light", "dark"]
MODES: tuple[Mode, ...] = ("light", "dark")


class StyleError(Exception):
    """A style registry that cannot be used; the message names the style and the token, or
    the family and the missing variant."""


class Reader(Protocol):
    def read_text(self, path: Path) -> str: ...


@dataclass(frozen=True)
class Style:
    name: str
    tokens: Mapping[str, str]


@dataclass(frozen=True)
class Family:
    name: str
    label: str
    light: str
    dark: str


@dataclass(frozen=True)
class StyleRegistry:
    """Families in registry order, styles keyed by name, and the style a deck starts in."""

    families: tuple[Family, ...]
    styles: Mapping[str, Style]
    default: str

    def names(self) -> list[str]:
        return sorted(self.styles)

    def get(self, name: str) -> Style:
        return self.styles[name]

    def family_of(self, name: str) -> tuple[Family, Mode]:
        for family in self.families:
            for mode in MODES:
                if getattr(family, mode) == name:
                    return family, mode
        raise KeyError(name)
