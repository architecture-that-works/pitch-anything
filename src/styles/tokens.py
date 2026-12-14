"""The one resolution of a style's tokens (ADR-005, One definition). Pure.

``resolve_tokens`` is the only place the default of an optional token is computed. Each
default gives the role the look it had before the token existed, so a style that sets no
optional token renders exactly as before. The HTML page, the contrast check and every later
export (the PowerPoint export included) read ``ResolvedTokens`` and never compute a value of
their own. A gradient is always a ``Gradient`` (stops and angle), never a picture, so an export
can draw it as a native gradient.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from src.styles.colour import contrast_ratio, luminance, over
from src.styles.contract import (
    KIND_HUES,
    OFFICE_FALLBACK,
    OPTIONAL_TOKENS,
    STATUS_HUES,
    TOKENS,
    Gradient,
    Style,
)

# How strongly a kind's hue tints the background of its fill, at most, and the steps the edge
# and the fill move in until they pass their contrast pair.
KIND_TINT = 0.2
_STEPS = 20


@dataclass(frozen=True)
class ResolvedTokens:
    """Every contract token, required then optional, in contract order."""

    values: Mapping[str, str | float | Gradient]

    def colour(self, token: str) -> str:
        return cast(str, self.values[token])

    def font(self, token: str) -> str:
        return cast(str, self.values[token])

    def opacity(self, token: str) -> float:
        return cast(float, self.values[token])

    def gradient(self, token: str) -> Gradient:
        return cast(Gradient, self.values[token])


def resolve_tokens(style: Style) -> ResolvedTokens:
    """The style's required tokens, its optional tokens, and the default of every optional
    token it leaves out, computed from the required tokens."""
    t, chosen = style.tokens, style.optional
    values: dict[str, str | float | Gradient] = dict(t)

    def pick(token: str, default: str | float | Gradient) -> None:
        values[token] = chosen.get(token, default)

    darker, lighter = sorted((t["--bg"], t["--text"]), key=luminance)
    pick("--bg-gradient", Gradient((t["--bg"], t["--bg"]), 180.0))
    pick("--card", t["--surface"])
    pick("--card-opacity", 1.0)
    pick("--card-border", t["--track"])
    pick("--inset", values["--card"])
    pick("--inset-opacity", 1.0)
    pick("--bar-gradient", Gradient((t["--accent"], t["--accent"]), 180.0))
    pick("--title", t["--text"])
    pick("--tracker-passed", t["--muted"])
    pick("--tracker-current", t["--accent"])
    # Not --track: a hairline is about 1.4:1 on --bg, under the 3:1 a tracker state needs.
    pick("--tracker-upcoming", t["--muted"])
    pick("--scrim", darker)
    pick("--scrim-text", lighter)
    pick("--scrim-accent", t["--accent"])
    stops = cast(Gradient, values["--bg-gradient"]).stops
    for n, hue in enumerate(KIND_HUES, 1):
        pick(f"--kind-{n}", kind_edge(hue, t["--text"], stops))
        pick(f"--kind-{n}-fill", kind_fill(hue, t["--text"], t["--bg"]))
    # A status mark sits on the slide and on a card, so it must read on both.
    card = values["--card"]
    alpha = cast(float, values["--card-opacity"])
    cards = tuple(over(cast(str, card), alpha, stop) for stop in stops)
    for token, hue in STATUS_HUES.items():
        pick(token, kind_edge(hue, t["--text"], (*stops, *cards)))
    for token, font in OFFICE_FALLBACK.items():
        pick(token, font)
    return ResolvedTokens({k: values[k] for k in (*TOKENS, *OPTIONAL_TOKENS)})


def kind_edge(hue: str, text: str, backgrounds: tuple[str, ...]) -> str:
    """The hue, mixed toward the text colour only as far as it needs to reach 3:1 on every
    background stop (ADR-008); the text colour itself passes, as --text passes on --bg."""
    for step in range(_STEPS + 1):
        edge = over(text, step / _STEPS, hue)
        if all(contrast_ratio(edge, bg) >= 3.0 for bg in backgrounds):
            return edge
    return text


def kind_fill(hue: str, text: str, bg: str) -> str:
    """The hue laid over the background at KIND_TINT, lighter where the text would fall under
    4.5:1 on it; at no tint it is the background, on which --text passes."""
    for step in range(_STEPS, -1, -1):
        fill = over(hue, KIND_TINT * step / _STEPS, bg)
        if contrast_ratio(text, fill) >= 4.5:
            return fill
    return bg
