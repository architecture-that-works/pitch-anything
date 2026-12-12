"""The one definition of a style (ADR-005, ADR-006): the token contract every style sets, the
contrast pairs it must pass, the typed registry and its error. Brand knows nothing of decks."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

COLOR = "color"
FONT = "fontFamily"
GRADIENT = "gradient"  # {stops: two or more #rrggbb, angle: degrees 0-360}
OPACITY = "opacity"  # a number from 0 to 1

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

# Optional tokens: a style may set any of them, and src/brand/tokens.py (resolve_tokens) computes
# the ones it leaves out from the required tokens, so a style that sets none looks as before.
# Every colour is an opaque #rrggbb; translucency is carried only by the two opacity numbers.
OPTIONAL_TOKENS: dict[str, str] = {
    "--bg-gradient": GRADIENT,  # the slide background
    "--card": COLOR,  # a card on the slide, painted at --card-opacity
    "--card-opacity": OPACITY,
    "--card-border": COLOR,
    "--inset": COLOR,  # a surface inside a card, for a number; at --inset-opacity
    "--inset-opacity": OPACITY,
    "--bar-gradient": GRADIENT,  # the one highlighted bar a slide rests on
    "--title": COLOR,
    "--tracker-passed": COLOR,  # progress tracker states
    "--tracker-current": COLOR,
    "--tracker-upcoming": COLOR,
    "--scrim": COLOR,  # the opaque dark surface laid on a picture
    "--scrim-text": COLOR,
    "--scrim-accent": COLOR,
}

# (foreground, surface, required ratio): WCAG 1.4.3 for text, ADR-008 for accent marks and
# tracker states. A pair on --bg, --card or --inset is judged at every --bg-gradient stop, with
# the card and inset composited at their opacity; a pair on --bar-gradient at every bar stop.
CONTRAST_PAIRS: tuple[tuple[str, str, float], ...] = (
    ("--text", "--bg", 4.5),
    ("--muted", "--bg", 4.5),
    ("--accent-text", "--bg", 4.5),
    ("--text", "--surface", 4.5),
    ("--muted", "--surface", 4.5),
    ("--accent-text", "--surface", 4.5),
    ("--accent", "--bg", 3.0),
    ("--text", "--card", 4.5),
    ("--muted", "--card", 4.5),
    ("--accent-text", "--card", 4.5),  # the card tag
    ("--text", "--inset", 4.5),
    ("--title", "--bg", 4.5),
    ("--title", "--card", 4.5),  # the card's own title
    (
        "--bg",
        "--bar-gradient",
        4.5,
    ),  # text on the bar: the contract has no on-accent token
    ("--scrim-text", "--scrim", 4.5),
    ("--scrim-accent", "--scrim", 3.0),
    ("--tracker-passed", "--bg", 3.0),
    ("--tracker-current", "--bg", 3.0),
    ("--tracker-upcoming", "--bg", 3.0),
)

Mode = Literal["light", "dark"]
MODES: tuple[Mode, ...] = ("light", "dark")

# The named places a layout puts a brand pack's marks; never a file name. The page carries a
# slot's mark as the CSS property ``--mark-<slot>`` of each style whose family has it.
MARK_SLOTS: tuple[str, ...] = ("primary", "secondary")
BUILT_IN = "built-in"


class StyleError(Exception):
    """A style registry that cannot be used; the message names the style and the token, or
    the family and the missing variant."""


class Reader(Protocol):
    def read_text(self, path: Path) -> str: ...


@dataclass(frozen=True)
class Gradient:
    """A linear gradient: two or more opaque stops, evenly spaced, at ``angle`` degrees."""

    stops: tuple[str, ...]
    angle: float


@dataclass(frozen=True)
class Style:
    """The required tokens, and the optional tokens the style sets (a colour as ``#rrggbb``,
    an opacity as a float, a gradient as a Gradient). Read both through resolve_tokens."""

    name: str
    tokens: Mapping[str, str]
    optional: Mapping[str, str | float | Gradient] = field(default_factory=dict)


@dataclass(frozen=True)
class Family:
    """A family's light and dark style, where it comes from (``built-in`` or a brand pack's
    name) and its marks: slot -> a ``data:`` URI, inlined so the page stays one file."""

    name: str
    label: str
    light: str
    dark: str
    source: str = BUILT_IN
    marks: Mapping[str, str] = field(default_factory=dict)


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
