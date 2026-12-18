"""Rendering a deck into one self-contained HTML document: the page shell, the page's own CSS and
script beside this file, each used layout, and what the page carries of the style registry (one
scoped CSS block per style and the switch data the page script reads). ``render`` is pure: no
I/O."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import DictLoader, Environment, StrictUndefined, meta
from markupsafe import Markup, escape

from src.deck.emphasis import emphasis, plain
from src.deck.layouts import Layout, Template, load_partials
from src.deck.numbers import figure, shown_number
from src.deck.open_slides import open_slides
from src.deck.structure import Deck
from src.files import Reader
from src.html.charts import chart, trend_chart
from src.html.media import SlideMedia
from src.styles.colour import rgb_alpha
from src.styles.contract import (
    MARK_SLOTS,
    OPACITY_OF,
    SCRIM,
    TEXT_ROLES,
    FontFace,
    Gradient,
    StyleRegistry,
)
from src.styles.tokens import ResolvedTokens, resolve_tokens

_HERE = Path(__file__).parent
_SHELL = "shell"


@dataclass(frozen=True)
class PageAssets:
    """The page's shell, CSS and script, and every layout and partial template by
    name."""

    shell: str
    css: str
    js: str
    templates: Mapping[str, Template]


def load_assets(reader: Reader, layouts: Mapping[str, Layout]) -> PageAssets:
    """The page's own files and partials, read through ``reader``, with the loaded
    layouts."""
    return PageAssets(
        shell=reader.read_text(_HERE / "shell.html"),
        css=reader.read_text(_HERE / "deck.css"),
        js=reader.read_text(_HERE / "deck.js"),
        templates={**load_partials(reader), **layouts},
    )


def render(
    deck: Deck,
    assets: PageAssets,
    styles: StyleRegistry,
    start: str,
    media: Mapping[int, SlideMedia],
) -> str:
    """One HTML5 document: every style, the page's own CSS, the CSS of each layout the deck uses
    (and of the partials those include), script and every slide inlined, all deck text
    escaped. ``media`` holds each slide's resolved picture and clip, by slide number.
    The root starts in style ``start``; the page script switches it. Every layout reads
    ``marks.<slot>``, true when a family on the page has that brand mark; never a file. The
    shell draws ``signatures`` at the foot of each slide whose layout draws the signature line
    (see ``signatures``). Each
    open slide (src/deck/open_slides.py) carries its owner chip and, while any is open, every slide
    the draft note; a deck with no open slide carries no working mark."""
    bodies = {name: t.body for name, t in assets.templates.items()}
    env = Environment(
        loader=DictLoader({_SHELL: assets.shell, **bodies}),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    # The functions a layout calls, pure: chart geometry (charts.py; a trend's with its value
    # axis and end labels) and a number as text, its figure alone or as shown with prefix and
    # suffix (src/deck/numbers.py).
    env.globals["chart"] = chart
    env.globals["trend_chart"] = trend_chart
    env.filters["number"] = figure
    env.filters["shown"] = shown_number
    # A title, a statement or a quote with its emphasis marked up (src/deck/emphasis.py), and
    # a title as plain text where it is not shown as a heading.
    env.filters["emphasis"] = emphasised
    env.filters["plain"] = plain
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
    # The page's own CSS and JS, the layouts' CSS and the checked style registry are
    # trusted and inlined as they are; deck text is not.
    return env.get_template(_SHELL).render(
        deck=deck,
        start=start,
        media=media,
        open={o.number: o for o in open_slides(deck)},
        css=Markup("\n".join(css)),
        js=Markup(assets.js),
        style_css=Markup(style_css(styles)),
        switch_data=Markup(switch_data(styles, start)),
        marks={
            slot: any(slot in f.marks for f in styles.families) for slot in MARK_SLOTS
        },
        signatures=signatures(deck, styles),
    )


@dataclass(frozen=True)
class Signature:
    """A signature line and the family it belongs to; ``None``: the deck's own, every style."""

    text: str
    family: str | None = None


def signatures(deck: Deck, styles: StyleRegistry) -> list[Signature]:
    """The signature lines a content slide carries: ``meta.footer`` alone, in every style, when
    it is text; none when it is ``false``; otherwise each brand family's line, shown only while
    one of that family's styles is on (``style_css``)."""
    footer = deck.meta.footer
    if footer is False:
        return []
    if isinstance(footer, str):
        return [Signature(footer)]
    return [Signature(f.footer, f.name) for f in styles.families if f.footer]


_TAGS = {"accent": "em", "strong": "strong"}


def emphasised(text: str) -> Markup:
    """``text`` escaped, each accent span then wrapped in ``<em>`` and each strong span in
    ``<strong>``; raw deck text is never marked safe, so ``<b>`` typed in it stays text."""
    parts = []
    for span in emphasis(text):
        shown = escape(span.text)
        tag = _TAGS.get(span.kind)
        parts.append(Markup(f"<{tag}>{shown}</{tag}>") if tag else shown)
    return Markup("").join(parts)


def type_scale_css() -> str:
    """One ``:root`` block setting ``--t-<role>`` for every role of ``TEXT_ROLES``: its share of
    the slide unit ``--u`` (src/html/deck.css), never below its floor and with no upper limit."""
    body = " ".join(
        f"--t-{name}: max({role.floor}px, calc({role.share:g} * var(--u)));"
        for name, role in TEXT_ROLES.items()
    )
    return f":root {{ {body} }}"


def style_css(registry: StyleRegistry) -> str:
    """One ``:root[data-style="<name>"]`` block per style, setting every resolved token and,
    as ``--mark-<slot>``, each mark its family carries from the file of the style's mode (so a
    mark follows the live switch, ``M`` included), after one ``:root`` block setting the page's
    scrim and the type scale. A style whose family lacks a slot another family on the page
    has hides that slot's marks; a family's signature line shows only in its own styles.
    First, one ``@font-face`` per font file a family on the page carries, inlined (ADR-003):
    a style shows it through its own font stack, which starts with the face's name."""
    scrim = rgb_alpha(SCRIM.backing, SCRIM.alpha)
    faces = dict.fromkeys(face for f in registry.families for face in f.fonts.values())
    blocks = [
        *(_font_face(face) for face in faces),
        f":root {{ --scrim: {scrim}; --scrim-mark: {SCRIM.mark}; }}",
        type_scale_css(),
    ]
    carried = [s for s in MARK_SLOTS if any(s in f.marks for f in registry.families)]
    for style in registry.styles.values():
        resolved = resolve_tokens(style)
        family, mode = registry.family_of(style.name)
        body = " ".join(
            [f"{token}: {_css_value(resolved, token)};" for token in resolved.values]
            + [
                f'--mark-{slot}: url("{uris[mode]}");'
                for slot, uris in family.marks.items()
            ]
        )
        root = f':root[data-style="{style.name}"]'
        blocks.append(f"{root} {{ {body} }}")
        lacking = [f".mark-{slot}" for slot in carried if slot not in family.marks]
        if lacking:
            blocks.append(f"{root} :is({', '.join(lacking)}) {{ display: none; }}")
    for family in registry.families:
        if family.footer:
            shown = ", ".join(
                f':root[data-style="{name}"] .signature[data-family="{family.name}"]'
                for name in (family.light, family.dark)
            )
            blocks.append(f"{shown} {{ display: block; }}")
    return "\n".join(blocks)


def _font_face(face: FontFace) -> str:
    return (
        f'@font-face {{ font-family: "{face.name}"; src: url("{face.uri}") format("woff2"); '
        f"font-weight: {face.weight}; font-style: normal; }}"
    )


def _css_value(resolved: ResolvedTokens, token: str) -> str:
    value = resolved.values[token]
    if isinstance(value, Gradient):
        return f"linear-gradient({value.angle:g}deg, {', '.join(value.stops)})"
    if not isinstance(value, str):
        return f"{value:g}"
    # A translucent surface, its opacity folded in, ready to paint.
    if token in OPACITY_OF:
        return rgb_alpha(value, resolved.opacity(OPACITY_OF[token]))
    return value


def switch_data(registry: StyleRegistry, start_style: str) -> str:
    """The families and the starting family and mode, as JSON safe inside a script block."""
    family, mode = registry.family_of(start_style)
    data = {
        "families": [
            {"name": f.name, "label": f.label, "light": f.light, "dark": f.dark}
            for f in registry.families
        ],
        "start": {"family": family.name, "mode": mode},
    }
    return json.dumps(data).replace("<", "\\u003c")
