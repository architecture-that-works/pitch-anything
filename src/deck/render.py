"""Rendering a deck into one self-contained HTML document. ``render`` is pure: no I/O."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import DictLoader, Environment, StrictUndefined, meta
from markupsafe import Markup

from src.deck.contract import Pattern, Template, load_partials
from src.deck.files import Reader
from src.deck.structure import Deck
from src.deck.themes import Themes

_HERE = Path(__file__).parent
_SHELL = "shell"


@dataclass(frozen=True)
class EngineAssets:
    """The engine's page shell, CSS and script, every layout and partial template by name,
    and the themes a deck chooses from."""

    shell: str
    css: str
    js: str
    templates: Mapping[str, Template]
    themes: Themes


def load_assets(
    reader: Reader, patterns: Mapping[str, Pattern], themes: Themes
) -> EngineAssets:
    """The engine's own files and partials, read through ``reader``, with the loaded
    layouts and themes."""
    engine = _HERE / "engine"
    return EngineAssets(
        shell=reader.read_text(engine / "shell.html"),
        css=reader.read_text(engine / "deck.css"),
        js=reader.read_text(engine / "deck.js"),
        templates={**load_partials(reader), **patterns},
        themes=themes,
    )


def render(deck: Deck, assets: EngineAssets) -> str:
    """One HTML5 document: the chosen theme's tokens, the engine CSS, the CSS of each layout
    the deck uses (and of the partials those include), script and every slide inlined, all
    deck text escaped."""
    bodies = {name: t.body for name, t in assets.templates.items()}
    env = Environment(
        loader=DictLoader({_SHELL: assets.shell, **bodies}),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    used = list(dict.fromkeys(s.pattern for s in deck.slides))
    included = [
        name
        for layout in used
        for name in sorted(
            n
            for n in meta.find_referenced_templates(env.parse(bodies[layout]))
            if n is not None
        )
    ]
    css = [assets.css] + [
        assets.templates[name].css for name in dict.fromkeys(included + used)
    ]
    # The engine's own CSS and JS are trusted and inlined as they are; deck text is not.
    return env.get_template(_SHELL).render(
        deck=deck,
        tokens=Markup(assets.themes.stylesheet(deck.meta)),
        css=Markup("\n".join(css)),
        js=Markup(assets.js),
    )
