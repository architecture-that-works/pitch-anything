"""Rendering a deck into one self-contained HTML document. ``render`` is pure: no I/O."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import DictLoader, Environment, StrictUndefined
from markupsafe import Markup

from src.brand.contract import StyleRegistry
from src.brand.page import style_css, switch_data
from src.deck.files import Reader
from src.deck.schema import KNOWN_PATTERNS, Deck

_HERE = Path(__file__).parent
_SHELL = "shell"


@dataclass(frozen=True)
class EngineAssets:
    """The engine's page shell, CSS and script, and one template per layout pattern."""

    shell: str
    css: str
    js: str
    patterns: Mapping[str, str]


def load_assets(reader: Reader) -> EngineAssets:
    """The engine's own files, read through ``reader``."""
    engine = _HERE / "engine"
    return EngineAssets(
        shell=reader.read_text(engine / "shell.html"),
        css=reader.read_text(engine / "deck.css"),
        js=reader.read_text(engine / "deck.js"),
        patterns={
            p: reader.read_text(_HERE / "patterns" / f"{p}.html")
            for p in KNOWN_PATTERNS
        },
    )


def render(deck: Deck, assets: EngineAssets, styles: StyleRegistry) -> str:
    """One HTML5 document: every style, CSS, script and every slide inlined, all deck text
    escaped. The root starts in ``deck.meta.style``; the page script switches it."""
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
        css=Markup(assets.css),
        js=Markup(assets.js),
        style_css=Markup(style_css(styles)),
        switch_data=Markup(switch_data(styles, deck.meta.style)),
    )
