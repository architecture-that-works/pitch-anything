"""Style families and their themes (ADR-005): the one list of contract token names, and the
theme files that give the tokens values, one ``engine/themes/<family>.<mode>.css`` per theme.
A deck picks one with ``meta.style`` and ``meta.theme``; the page ships only that theme."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, get_args

from pydantic import Field, ValidationInfo, create_model, field_validator

from src.deck.files import Reader
from src.deck.structure import DeckMeta, DefinitionError, Theme

THEMES_DIR = Path(__file__).parent / "engine" / "themes"

# The design contract: every theme sets each of these. Layouts and the engine stylesheet read
# colour and type only through contract tokens, never a raw colour.
TOKENS = (
    "--bg",
    "--bg-deep",
    "--bg-raise",
    "--term-bg",
    "--ink",
    "--muted",
    "--faint",
    "--accent",
    "--accent-text",
    "--accent-soft",
    "--accent-ink",
    "--line",
    "--line-strong",
    "--grid-line",
    "--glow",
    "--vignette",
    "--font-display",
    "--font-body",
    "--font-mono",
    "--radius",
)
# The optional tokens and their defaults, emitted before the theme so a theme may override
# them. Status and chart colours follow the Okabe-Ito palette (colour-vision safe).
OPTIONAL_TOKENS: dict[str, str] = {
    "--grain": "0.05",
    "--status-pos": "#009E73",
    "--status-warn": "#E69F00",
    "--status-danger": "#D55E00",
    "--focus-ring": "var(--accent)",
    "--chart-context-1": "var(--faint)",
    "--chart-context-2": "var(--line-strong)",
    "--chart-1": "var(--accent)",
    "--chart-2": "#0072B2",
    "--chart-3": "#E69F00",
    "--chart-4": "#CC79A7",
    "--chart-5": "#56B4E9",
    "--chart-6": "#D55E00",
    "--chart-pos": "#0072B2",
    "--chart-neg": "#D55E00",
    "--chart-seq-1": "#E8F0FE",
    "--chart-seq-2": "#AECBFA",
    "--chart-seq-3": "#669DF6",
    "--chart-seq-4": "#1A73E8",
    "--chart-seq-5": "#174EA6",
    "--chart-div-neg-2": "#174EA6",
    "--chart-div-neg-1": "#669DF6",
    "--chart-div-mid": "#E5E7EB",
    "--chart-div-pos-1": "#F59E0B",
    "--chart-div-pos-2": "#D55E00",
    "--dur-fast": "150ms",
    "--dur-reveal": "280ms",
    "--dur-step": "300ms",
    "--dur-slow": "450ms",
    "--stagger": "40ms",
    "--ease": "cubic-bezier(0.2, 0.8, 0.2, 1)",
}
_SETS = re.compile(r"(--[\w-]+)\s*:")
# A Literal built at load time from the theme files, so typed as Any for the checker.
_LITERAL: Any = Literal


@dataclass(frozen=True)
class Themes:
    """Each theme's CSS by ``<family>.<mode>``, and the deck meta model whose ``style`` is
    one of the families and whose ``theme`` must be a mode that family has."""

    css: Mapping[str, str]
    meta: type[DeckMeta]

    def stylesheet(self, meta: DeckMeta) -> str:
        """The token CSS of the deck's chosen theme, after the optional tokens' defaults."""
        defaults = "".join(f"{k}:{v};" for k, v in OPTIONAL_TOKENS.items())
        return f":root{{{defaults}}}\n{self.css[f'{meta.style}.{meta.theme}']}"


def load_themes(reader: Reader, folder: Path = THEMES_DIR) -> Themes:
    """Every theme in ``folder``; a misnamed theme or one missing a token is an error."""
    css: dict[str, str] = {}
    for name in reader.list_names(folder, ".css"):
        family, _, mode = name.partition(".")
        if not family or mode not in get_args(Theme):
            modes = " or ".join(get_args(Theme))
            raise DefinitionError(
                f"{name}.css: a theme is named <family>.<{modes}>.css"
            )
        text = reader.read_text(folder / f"{name}.css")
        missing = [t for t in TOKENS if t not in _SETS.findall(text)]
        if missing:
            raise DefinitionError(
                f"{name}.css: theme does not set {', '.join(missing)}"
            )
        css[name] = text
    return Themes(css=css, meta=_meta_model(css))


def _meta_model(css: Mapping[str, str]) -> type[DeckMeta]:
    fields = DeckMeta.model_fields
    default = f"{fields['style'].default}.{fields['theme'].default}"
    if default not in css:
        raise DefinitionError(f"no theme file for the default theme '{default}'")
    families = tuple(sorted({name.partition(".")[0] for name in css}))

    def has_theme(cls: type, theme: str, info: ValidationInfo) -> str:
        style = info.data.get("style")
        if style is not None and f"{style}.{theme}" not in css:
            modes = " or ".join(
                n.partition(".")[2] for n in css if n.startswith(f"{style}.")
            )
            raise ValueError(
                f"{modes} for style '{style}' (themes: {', '.join(sorted(css))})"
            )
        return theme

    return create_model(
        "DeckMeta",
        __base__=DeckMeta,
        __validators__={"has_theme": field_validator("theme")(has_theme)},
        style=(
            _LITERAL[families],
            Field(fields["style"].default, description=fields["style"].description),
        ),
    )
