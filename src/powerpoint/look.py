"""What a drawing may paint with: the chosen style's colour tokens and, per font role, the Office
fallback font that the style names and its metrics (ADR-005, One definition). A drawing names
tokens and text roles; only this module turns them into values, and only from the tokens. Pure."""

from collections.abc import Mapping
from dataclasses import dataclass

from src.styles.colour import over
from src.styles.contract import (
    COLOR,
    FONT_METRICS,
    OPTIONAL_TOKENS,
    TEXT_ROLES,
    TOKENS,
    FontMetrics,
    Gradient,
    TextRole,
)
from src.styles.tokens import ResolvedTokens

# A translucent surface is drawn opaque: its colour composited over the slide background.
_OPACITY_OF = {"--card": "--card-opacity", "--inset": "--inset-opacity"}


@dataclass(frozen=True)
class Font:
    """The font a drawn text names, and the metrics it is measured with."""

    name: str
    metrics: FontMetrics


@dataclass(frozen=True)
class Type:
    """A text role, resolved: its font, sizes and weight."""

    font: Font
    size: float
    min: float
    bold: bool


@dataclass(frozen=True)
class Look:
    """Every colour token as an opaque ``#rrggbb``, the font of each font token, the slide
    background and the type scale by role."""

    colours: Mapping[str, str]
    fonts: Mapping[str, Font]
    background: Gradient
    roles: Mapping[str, TextRole]

    def colour(self, token: str) -> str:
        return self.colours[token]

    def type(self, role: str) -> Type:
        spec = self.roles[role]
        return Type(self.fonts[spec.font], spec.size, spec.min, spec.bold)


def look_of(tokens: ResolvedTokens) -> Look:
    """The look of a style's resolved tokens: each font role names the style's fallback."""
    background = tokens.gradient("--bg-gradient")
    colours = {
        token: tokens.colour(token)
        for token, kind in {**TOKENS, **OPTIONAL_TOKENS}.items()
        if kind == COLOR
    }
    for token, opacity in _OPACITY_OF.items():
        colours[token] = over(
            colours[token], tokens.opacity(opacity), background.stops[0]
        )
    fonts = {}
    for role in ("--font-display", "--font-body", "--font-mono"):
        name = tokens.font(f"{role}-fallback")
        fonts[role] = Font(name, FONT_METRICS[name])
    return Look(colours, fonts, background, TEXT_ROLES)
