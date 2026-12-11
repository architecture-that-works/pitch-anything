"""Rendering a deck into one self-contained HTML document. ``render`` is pure: no I/O."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import DictLoader, Environment, StrictUndefined
from markupsafe import Markup

from src.brand.contract import StyleRegistry
from src.brand.page import style_css, switch_data
from src.deck.contract import Pattern
from src.deck.files import Reader
from src.deck.structure import Deck

_HERE = Path(__file__).parent
_SHELL = "shell"


@dataclass(frozen=True)
class EngineAssets:
    """The engine's page shell, CSS and script, and one template body per layout pattern."""

    shell: str
    css: str
    js: str
    patterns: Mapping[str, str]


def load_assets(reader: Reader, patterns: Mapping[str, Pattern]) -> EngineAssets:
    """The engine's own files, read through ``reader``, and the loaded layout templates."""
    engine = _HERE / "engine"
    return EngineAssets(
        shell=reader.read_text(engine / "shell.html"),
        css=reader.read_text(engine / "deck.css"),
        js=reader.read_text(engine / "deck.js"),
        patterns={name: p.body for name, p in patterns.items()},
    )


def render(deck: Deck, assets: EngineAssets, styles: StyleRegistry, start: str) -> str:
    """One HTML5 document: every style, CSS, script and every slide inlined, all deck text
    escaped. The root starts in style ``start``; the page script switches it."""
    env = Environment(
        loader=DictLoader({_SHELL: assets.shell, **assets.patterns}),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    # The engine's own CSS and JS and the checked style registry are trusted and inlined as
    # they are; deck text is not.
    return env.get_template(_SHELL).render(
        deck=deck,
        start=start,
        css=Markup(assets.css),
        js=Markup(assets.js),
        style_css=Markup(style_css(styles)),
        switch_data=Markup(switch_data(styles, start)),
    )
