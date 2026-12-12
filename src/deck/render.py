"""Rendering a deck into one self-contained HTML document. ``render`` is pure: no I/O."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import DictLoader, Environment, StrictUndefined, meta
from markupsafe import Markup

from src.brand.contract import StyleRegistry
from src.brand.page import style_css, switch_data
from src.deck.contract import Pattern, Template, load_partials
from src.deck.files import Reader
from src.deck.marks import open_slides
from src.deck.structure import Deck

_HERE = Path(__file__).parent
_SHELL = "shell"


@dataclass(frozen=True)
class EngineAssets:
    """The engine's page shell, CSS and script, and every layout and partial template by
    name."""

    shell: str
    css: str
    js: str
    templates: Mapping[str, Template]


def load_assets(reader: Reader, patterns: Mapping[str, Pattern]) -> EngineAssets:
    """The engine's own files and partials, read through ``reader``, with the loaded
    layouts."""
    engine = _HERE / "engine"
    return EngineAssets(
        shell=reader.read_text(engine / "shell.html"),
        css=reader.read_text(engine / "deck.css"),
        js=reader.read_text(engine / "deck.js"),
        templates={**load_partials(reader), **patterns},
    )


def render(
    deck: Deck,
    assets: EngineAssets,
    styles: StyleRegistry,
    start: str,
    marks: bool = True,
) -> str:
    """One HTML5 document: every style, the engine CSS, the CSS of each layout the deck uses
    (and of the partials those include), script and every slide inlined, all deck text
    escaped. The root starts in style ``start``; the page script switches it. With
    ``marks``, each open slide carries its owner chip and every slide the draft note."""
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
    # The engine's own CSS and JS, the layouts' CSS and the checked style registry are
    # trusted and inlined as they are; deck text is not.
    return env.get_template(_SHELL).render(
        deck=deck,
        start=start,
        open={o.number: o for o in open_slides(deck)} if marks else {},
        css=Markup("\n".join(css)),
        js=Markup(assets.js),
        style_css=Markup(style_css(styles)),
        switch_data=Markup(switch_data(styles, start)),
    )
