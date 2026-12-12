"""The one resolution of a style's tokens (ADR-005, One definition). Pure.

``resolve_tokens`` is the only place the default of an optional token is computed. Each
default gives the role the look it had before the token existed, so a style that sets no
optional token renders exactly as before. The HTML engine, the contrast check and every later
export (the PowerPoint export included) read ``ResolvedTokens`` and never compute a value of
their own. A gradient is always a ``Gradient`` (stops and angle), never a picture, so an export
can draw it as a native gradient.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from src.brand.colour import luminance
from src.brand.contract import OPTIONAL_TOKENS, TOKENS, Gradient, Style


@dataclass(frozen=True)
class ResolvedTokens:
    """Every contract token, required then optional, in contract order."""

    values: Mapping[str, str | float | Gradient]

    def colour(self, token: str) -> str:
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
    return ResolvedTokens({k: values[k] for k in (*TOKENS, *OPTIONAL_TOKENS)})
