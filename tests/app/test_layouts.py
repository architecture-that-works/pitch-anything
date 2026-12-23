"""Every layout of a talk (src/layouts/, ADR-002, ADR-005), checked from its own folder: its
``example.yaml``, a deck of one slide, builds into a page that shows the slide's text, each
change in ``BREAKS`` fails the build naming the slide, and layouts read colour and type from
the style contract tokens only. Every layout together is the default deck of the library
(src/library/deck.yaml): it builds into one page in which each slide shows its text. A new
layout is tested by adding its folder and its default slide; only a field it does not show as
text and a change that must fail are written here. All checked on the built HTML text
(ADR-012)."""

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from building import build_deck, changed, sections
from markupsafe import escape

from src.cli import main
from src.deck.check import visible_words
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.library import DEFAULT_DECK, LIBRARY_DIR, load_library
from src.deck.loader import read_deck, to_deck
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.styles.contract import (
    MARK_SLOTS,
    OPTIONAL_TOKENS,
    SCRIM_TOKENS,
    TEXT_ROLES,
    TOKENS,
)
from src.styles.registry import load_styles

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)
KNOWN = sorted(load_layouts(FileSystem()))
# The layouts the first talks were written with: the floor a later change may not sink below.
FIRST_LAYOUTS = {
    "agenda", "brief", "cards", "chapter", "closing", "compare", "cover", "demo",
    "journey", "layers", "quote", "split", "statement", "stats", "timeline",
}  # fmt: skip
# A layout's or entry's own text files; anything else beside them is a file a slide names.
TEXT_SUFFIXES = {".html", ".yaml", ".py"}
# A raw colour: a hex colour or a colour function (ADR-005); layouts use tokens instead.
RAW_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(",
)
# Never shown on a slide: the layout's name and the speaker notes.
HIDDEN_KEYS = {"pattern", "notes"}
# What a layout's example holds without showing it as text: a choice that steers the layout,
# a link target, an index, a file.
NOT_SHOWN = {
    "agenda": {"current"},
    # The places the number is shown with, as in trend.
    "bignum": {"decimals"},
    # A brick's ring is shown as its word (Adopt), not as the raw value.
    "bricks": {"ring"},
    "canvas": {"kind", "x", "y", "w", "h", "shape", "fill", "stroke", "role", "to"},
    "closing": {"url"},
    # The step in focus is lit, not written.
    "cycle": {"focus"},
    "demo": {"poster"},
    "execsummary": {"signal"},
    "hook": {"variant"},
    "layers": {"kind"},
    "pipeline": {"focus"},
    "scorecard": {"direction", "health", "spark"},
    "split": {"kind"},
    "trend": {"decimals"},
}
# Per layout, the changes to its example slide that must fail the build: the path changed
# (``cards.1.tag``, positions from 0), the value put there (``None``: the field is left out)
# and the one line the build then fails with.
BREAKS: dict[str, dict[str, tuple[str, Any, str]]] = {
    "bignum": {
        "missing value": ("value", None, "'value' is required"),
        "missing label": ("label", None, "'label' is required"),
        "value as text": ("value", "three", "'value' must be number"),
        "negative decimals": ("decimals", -1, "'decimals' must be at least 0"),
    },
    "bricks": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("bricks", None, "'bricks' is required"),
        "missing ring": ("bricks.0.ring", None, "'bricks[1].ring' is required"),
        "a link": (
            "bricks.0.link",
            "https://example.org",
            "unknown key 'link' in 'bricks[1]'",
        ),
        "over its budget": (
            "bricks.0.use",
            " ".join(["word"] * 100),
            "168 words; the budget is 120",
        ),
        "unknown ring": (
            "bricks.0.ring",
            "maybe",
            "'bricks[1].ring' must be one of adopt, trial, assess, hold",
        ),
    },
    "canvas": {
        "missing elements": ("elements", None, "'elements' is required"),
        "a box past the slide": (
            "elements.0.w",
            101,
            "'elements[1].w' must be at most 100",
        ),
        "a fill that is no token": (
            "elements.1.fill",
            "red",
            (
                "'elements[2].fill' must be one of bg, surface, card, inset, "
                "kind-1-fill, kind-2-fill, kind-3-fill, kind-4-fill"
            ),
        ),
        "a connector shape": (
            "elements.1.shape",
            "arrow",
            "'elements[2].shape' must be one of rect, round, ellipse",
        ),
    },
    "checklist": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("checks", None, "'checks' is required"),
        "a label of its own": ("meter_label", "Done", "unknown field 'meter_label'"),
    },
    "decision": {
        "missing ask": ("ask", None, "'ask' is required"),
        "one option": (
            "options",
            [{"name": "Only"}],
            "'options' must have 2 to 3 items",
        ),
    },
    "execsummary": {
        "missing title": ("title", None, "'title' is required"),
        "missing ask": ("ask", None, "'ask' is required"),
        "the common owner as the decider": (
            "decider",
            ["The board"],
            "'decider' must be string",
        ),
    },
    "hook": {
        "missing headline": ("headline", None, "'headline' is required"),
        "unknown variant": (
            "variant",
            "poster",
            "'variant' must be one of full-bleed, split, artifact",
        ),
        "an image": ("image", "hero.png", "unknown field 'image'"),
        "a line both command and output": (
            "artifact",
            {"lines": [{"cmd": "make", "out": "done"}]},
            "'artifact.lines[1]' must hold exactly one of cmd, out",
        ),
    },
    "issuetree": {
        "missing root": ("root", None, "'root' is required"),
        "one branch": (
            "branches",
            [{"name": "Only"}],
            "'branches' must have 2 to 4 items",
        ),
    },
    "objections": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("items", None, "'items' is required"),
        "missing answer": ("items.0.answer", "", "'items[1].answer' is required"),
    },
    "options": {
        "missing title": ("title", None, "'title' is required"),
        "missing trade-off": ("trade_off", None, "'trade_off' is required"),
        "a mark that is no status": (
            "cells.0.0.mark",
            "great",
            "'cells[1][1].mark' must be one of positive, warning, danger",
        ),
        "short row": (
            "cells.0",
            [None, None],
            "'cells[1]' must hold 3 entries, one per item of 'options'",
        ),
    },
    "pipeline": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("stages", None, "'stages' is required"),
        "missing stage detail": (
            "stages.0.detail",
            "",
            "'stages[1].detail' is required",
        ),
    },
    "profile": {
        "missing name": ("name", None, "'name' is required"),
        "missing role": ("role", None, "'role' is required"),
        "fourth proof": (
            "proof",
            [{"value": 1, "label": "x"}] * 4,
            "'proof' must have at most 3 items",
        ),
    },
    "question": {
        "missing question": ("question", None, "'question' is required"),
    },
    "roadmap": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("items", None, "'items' is required"),
        "undeclared lane": (
            "items.0.lane",
            "Someday",
            "lane 'Someday' in 'items[1].lane' is not in 'lanes'",
        ),
    },
    "scorecard": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("metrics", None, "'metrics' is required"),
        "unknown direction": (
            "metrics.0.direction",
            "flat",
            "'metrics[1].direction' must be one of up, down",
        ),
        "unknown health": (
            "metrics.0.health",
            "fine",
            "'metrics[1].health' must be one of on-track, at-risk, off-track",
        ),
        "the common status as health": (
            "metrics.0.status",
            "final",
            "unknown key 'status' in 'metrics[1]'",
        ),
    },
    "scr": {
        "missing title": ("title", None, "'title' is required"),
        "missing trigger": ("trigger", None, "'trigger' is required"),
        "missing panel line": ("action.head", "", "'action.head' is required"),
    },
    "terminal": {
        "missing lines": ("lines", None, "'lines' is required"),
        "missing title": ("title", None, "'title' is required"),
        "a line both command and output": (
            "lines.0.out",
            "built",
            "'lines[1]' must hold exactly one of cmd, out",
        ),
        "a comment line": (
            "lines.0.comment",
            "note",
            "unknown key 'comment' in 'lines[1]'",
        ),
        "a window title": ("window", "build box", "unknown field 'window'"),
    },
    "trend": {
        "missing title": ("title", None, "'title' is required"),
        "missing axis": ("x", None, "'x' is required"),
        "event off the axis": (
            "event.at",
            "Q9",
            "at 'Q9' in 'event.at' is not in 'x'",
        ),
        "a value short": (
            "series.1.values",
            [1, 2, 3, 4, 5, 6],
            "'series[2].values' must hold 7 entries, one per item of 'x'",
        ),
        "fifth line": (
            "series",
            [{"name": "L", "values": [1] * 7}] * 5,
            "'series' must have 1 to 4 items",
        ),
        "target without its value": (
            "target",
            {"label": "Goal"},
            "'target.value' is required",
        ),
        "text among the values": (
            "series.0.values",
            [1, "two"],
            "'series[1].values[2]' must be number",
        ),
    },
    "agenda": {
        "too few items": ("points", ["Only one"], "'points' must have 2 to 6 items"),
        "integer as text": ("current", "two", "'current' must be integer"),
    },
    "brief": {
        "too many asks": (
            "asks",
            ["a", "b", "c", "d", "e"],
            "'asks' must have 1 to 4 items",
        ),
        "due as a list": ("due", ["soon"], "'due' must be string"),
    },
    "cards": {
        "unknown record key": (
            "cards.1.colour",
            "red",
            "unknown key 'colour' in 'cards[2]'",
        ),
    },
    "closing": {
        "script link": (
            "links.0.url",
            "javascript:alert(1)",
            "'links[1].url' must be a link starting with http",
        ),
        "upper-case scheme": (
            "links.0.url",
            "HTTPS://example.org",
            "'links[1].url' must be a link starting with http",
        ),
    },
    "compare": {
        "missing list": ("rows", None, "'rows' is required"),
    },
    "cycle": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("nodes", None, "'nodes' is required"),
        "missing node detail": ("nodes.0.detail", "", "'nodes[1].detail' is required"),
    },
    "layers": {
        "sixth row": (
            "rows",
            [{"label": str(i)} for i in range(6)],
            "'rows' must have 2 to 5 items",
        ),
        "sixth column": (
            "columns",
            [{"head": str(i)} for i in range(6)],
            "'columns' must have 2 to 5 items",
        ),
        "fourth bar": (
            "bars",
            [{"name": "B", "after": 1}] * 4,
            "'bars' must have at most 3 items",
        ),
        "fourth zone": (
            "zones",
            [{"label": "Z", "rows": [1, 1], "columns": [1, 1]}] * 4,
            "'zones' must have at most 3 items",
        ),
        "fifth kind": (
            "kinds",
            ["A", "B", "C", "D", "E"],
            "'kinds' must have at most 4 items",
        ),
        "seventh chip": (
            "cells.1.0.chips",
            ["a", "b", "c", "d", "e", "f", "g"],
            "'cells[2][1].chips' must have 1 to 6 items",
        ),
        "undeclared kind": (
            "cells.2.0.kind",
            "Rented",
            "kind 'Rented' in 'cells[3][1].kind' is not in 'kinds'",
        ),
        "short row": (
            "cells.0",
            [None, None],
            "'cells[1]' must hold 3 entries, one per item of 'columns'",
        ),
        "span past the end": (
            "cells.1.1.span",
            3,
            "'cells[2][2].span' must end within the 3 columns",
        ),
        "span over text": (
            "cells.1.2",
            {"text": "Taken"},
            "'cells[2][3]' must be empty: the span of 'cells[2][2]'",
        ),
        "bar after no row": (
            "bars.0.after",
            5,
            "'bars[1].after' must be a position in 'rows', 1 to 4",
        ),
        "zone outside the grid": (
            "zones.0.columns",
            [2, 4],
            "'zones[1].columns' must be a range [from, to] in 'columns'",
        ),
        "text and chips": (
            "cells.0.0.chips",
            ["Cart"],
            "'cells[1][1]' must hold exactly one of text, chips",
        ),
        "empty text": (
            "cells.0.0.text",
            "",
            "'cells[1][1]' must hold exactly one of text, chips",
        ),
        "a fifth emphasis step": (
            "cells.0.0.highlight",
            True,
            "unknown key 'highlight' in 'cells[1][1]'",
        ),
        "axis on no side": (
            "axis.along",
            "diagonal",
            "'axis.along' must be one of rows, columns",
        ),
        "over its budget": (
            "cells.0.0.text",
            " ".join(["word"] * 100),
            "157 words; the budget is 120",
        ),
    },
    "quote": {
        "undeclared field": ("title", "Said", "unknown field 'title'"),
    },
    "split": {
        "too many items": (
            "bullets",
            ["a", "b", "c", "d", "e", "f"],
            "'bullets' must have at most 5 items",
        ),
        "unknown visual kind": (
            "visual.kind",
            "video",
            "'visual.kind' must be one of code, stat, image",
        ),
        "image without a picture": (
            "visual",
            {"kind": "image", "caption": "A picture"},
            "'visual.src' is required",
        ),
    },
    "stats": {
        "wrong kind in a record": (
            "stats.0.value",
            True,
            "'stats[1].value' must be number",
        ),
    },
    "tabs": {
        "missing title": ("title", None, "'title' is required"),
        "missing list": ("tabs", None, "'tabs' is required"),
        "missing tab label": ("tabs.0.label", "", "'tabs[1].label' is required"),
    },
    "timeline": {
        "missing record key": ("events.0.title", "", "'events[1].title' is required"),
    },
}
# The layouts that switch without a script: one radio and label per item, the one in focus
# checked (the first when the slide sets no ``focus``) (#54, #95), and the list that holds the
# items.
SWITCHING = {"tabs": "tabs", "cycle": "nodes"}


def example(name: str) -> dict[str, Any]:
    """The example of layout ``name``: a deck of one slide."""
    return read_deck(FileSystem(), LAYOUTS_DIR / name / "example.yaml")


def default_deck() -> dict[str, Any]:
    """The default deck with its ``use`` slides resolved: every layout at least once."""
    files = FileSystem()
    deck, findings = resolve_uses(read_deck(files, DEFAULT_DECK), load_library(files))
    assert findings == []
    return deck


def single(name: str, slide: dict[str, Any] | None = None) -> dict[str, Any]:
    """The example deck of layout ``name``, or the same deck with ``slide`` in its place."""
    held = example(name)
    return held if slide is None else {**held, "slides": [slide]}


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    # The files the examples name (a poster) sit beside the deck, as in the layout's folder,
    # and the files the library's entries name, as beside the default deck.
    for file in LAYOUTS_DIR.glob("*/*"):
        if file.is_file() and file.suffix not in TEXT_SUFFIXES:
            shutil.copy(file, tmp_path / file.name)
    for file in LIBRARY_DIR.glob("*/*"):
        if file.is_file() and file.suffix not in TEXT_SUFFIXES:
            (tmp_path / file.parent.name).mkdir(exist_ok=True)
            shutil.copy(file, tmp_path / file.parent.name / file.name)
    return build_deck(tmp_path, deck)


def shown(value: Any, hidden: set[str], key: str = "") -> list[str]:
    """The text a slide shows: every string and number under its keys, minus the ``hidden``
    ones. An empty place (null) shows nothing."""
    if key in hidden or isinstance(value, bool) or value is None:
        return []
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in shown(v, hidden, k)]
    if isinstance(value, list):
        return [t for v in value for t in shown(v, hidden, key)]
    return [f"{value:g}" if isinstance(value, float) else str(value)]


def shown_by(name: str) -> list[str]:
    """The text the example slide of layout ``name`` shows."""
    return shown(_slide(name), HIDDEN_KEYS | NOT_SHOWN.get(name, set()))


def _slide(name: str) -> dict[str, Any]:
    return example(name)["slides"][0]


def test_every_layout_folder_holds_an_example_of_its_own_layout() -> None:
    folders = sorted(p.name for p in LAYOUTS_DIR.iterdir() if p.is_dir())

    assert folders == KNOWN
    assert FIRST_LAYOUTS <= set(KNOWN)
    for name in KNOWN:
        assert [slide["pattern"] for slide in example(name)["slides"]] == [name]


@pytest.mark.parametrize("name", KNOWN)
def test_the_example_of_a_layout_builds_as_it_is_written(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = LAYOUTS_DIR / name / "example.yaml"
    out = tmp_path / f"{name}.html"

    assert main(["check", str(source)]) == 0
    assert main(["build", str(source), "-o", str(out)]) == 0
    assert capsys.readouterr().out == f"wrote {out} (1 slides)\n"
    assert f'data-pattern="{name}"' in out.read_text(encoding="utf-8")


def test_the_default_deck_builds_one_page_in_which_each_slide_shows_its_text(
    tmp_path: Path,
) -> None:
    deck = default_deck()

    code, page = build(tmp_path, deck)

    assert code == 0
    assert list(tmp_path.glob("*.html")) == [tmp_path / "deck.html"]
    for slide, section in zip(deck["slides"], sections(page), strict=True):
        pattern = slide["pattern"]
        assert f'data-pattern="{pattern}"' in section
        for text in shown(slide, HIDDEN_KEYS | NOT_SHOWN.get(pattern, set())):
            assert str(escape(text)) in section, (pattern, text)
    for resource in ("<link", "@import"):
        assert resource not in page
    assert page.count("url(") == page.count('url("data:')
    assert page.count(" src=") == page.count(' src="data:')


def test_a_slide_without_a_title_has_no_title_attribute(tmp_path: Path) -> None:
    _, page = build(tmp_path, default_deck())
    by_layout = {s.split('data-pattern="')[1].split('"')[0]: s for s in sections(page)}

    for layout in ("quote", "statement"):
        assert "data-title" not in by_layout[layout].split(">")[0]
    cards = next(s for s in default_deck()["slides"] if s["pattern"] == "cards")
    assert f'data-title="{cards["title"]}"' in by_layout["cards"]


def test_layout_text_in_records_is_html_escaped(tmp_path: Path) -> None:
    deck = default_deck()
    slides = {s["pattern"]: s for s in deck["slides"]}
    slides["cards"]["cards"][0]["title"] = "<b>Bold & co</b>"
    slides["closing"]["links"][0]["url"] = 'https://example.org/?a=1&b="2"'

    _, page = build(tmp_path, deck)

    assert "<b>Bold" not in page
    assert "&lt;b&gt;Bold &amp; co&lt;/b&gt;" in page
    assert 'href="https://example.org/?a=1&amp;b=&#34;2&#34;"' in page


@pytest.mark.parametrize(
    ("name", "row"),
    [(name, row) for name, rows in BREAKS.items() for row in rows.values()],
    ids=[f"{name}: {case}" for name, rows in BREAKS.items() for case in rows],
)
def test_a_slide_that_breaks_its_layout_fails_the_build_naming_it(
    name: str,
    row: tuple[str, Any, str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path, value, fails = row

    code, page = build(tmp_path, single(name, changed(_slide(name), path, value)))

    assert (code, page) == (1, "")
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert err.startswith(f"deck.yaml: slide 1 ({name}): {fails}")


@pytest.mark.parametrize("name", sorted(SWITCHING))
def test_a_switching_layout_holds_one_radio_per_item_named_by_the_slide_index(
    name: str, tmp_path: Path
) -> None:
    deck = single(name)
    items = deck["slides"][0][SWITCHING[name]]
    focus = deck["slides"][0].get("focus", 1)
    # Second in the deck: the ids follow the slide's index, never its style or text.
    deck = {**deck, "slides": [{"pattern": "statement", "text": "First"}, _slide(name)]}

    code, page = build(tmp_path, deck)

    assert code == 0
    section = sections(page)[1]
    radios = re.findall(r"<input type=\"radio\"[^>]*>", section)
    assert len(radios) == len(items)
    assert section.count("<label ") == len(items)
    for i, radio in enumerate(radios, start=1):
        assert 'name="slide-2-choice"' in radio
        assert f'id="slide-2-choice-{i}"' in radio
        assert f'for="slide-2-choice-{i}"' in section
        assert radio.endswith(" checked>") == (i == focus)
    assert re.search(rf"\.{name}-radio:nth-of-type\(1\):checked ~ ", page)
    for text in shown_by(name):
        assert str(escape(text)) in section, text


def test_the_catalog_of_every_example_builds_the_same_slides_in_every_style(
    tmp_path: Path,
) -> None:
    slides = [_slide(name) for name in KNOWN]
    # What an example's slide needs from meta, such as the journey's stations.
    meta = {k: v for name in KNOWN for k, v in example(name)["meta"].items()}
    styles = list(load_styles(FileSystem()).styles)
    markup = set()
    for style in styles:
        deck = {
            "meta": {**meta, "title": "The catalog", "style": style},
            "slides": slides,
        }
        code, page = build(tmp_path, deck)
        assert code == 0
        assert f'data-style="{style}"' in page.split(">")[1]
        markup.add(page.split('<main id="deck">')[1].split("</main>")[0])

    assert len(styles) >= 4
    (slides_markup,) = markup
    assert slides_markup.count('<section class="slide"') == len(KNOWN)


# The word budgets dense layouts declare (ADR-004), as the prototype set them.
BUDGETS = {
    "bricks": 120,
    "execsummary": 90,
    "layers": 120,
    "objections": 110,
    "options": 90,
}


def test_dense_layouts_declare_their_own_word_budget() -> None:
    loaded = models(load_layouts(FileSystem()))

    budgets = {n: m.word_budget for n, m in loaded.items() if m.word_budget}
    assert budgets == BUDGETS
    for name, budget in BUDGETS.items():
        assert _words(name) <= budget, name


def test_a_slide_naming_no_known_layout_fails_the_build_listing_the_layouts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    slide = {"pattern": "gallery", "title": "T"}

    code, page = build(tmp_path, {"meta": {"title": "T"}, "slides": [slide]})

    assert (code, page) == (1, "")
    assert capsys.readouterr().err == (
        "deck.yaml: slide 1: unknown pattern 'gallery'; known patterns: "
        + ", ".join(KNOWN)
        + "\n"
    )


# Tokens: layouts read colour and type from the design contract only.


@pytest.mark.parametrize("path", [*LAYOUT_FILES, PAGE_CSS], ids=lambda p: p.name)
def test_no_layout_or_page_rule_holds_a_raw_colour(path: Path) -> None:
    assert RAW_COLOUR.findall(path.read_text(encoding="utf-8")) == []


# The slide element itself: a selector a layout's CSS may never use, since the page alone draws
# a slide's background and its backdrop (#78).
SLIDE_ITSELF = re.compile(r"\.slide\b|(?<![\w.-])section\b|\[data-(pattern|backdrop)\b")


@pytest.mark.parametrize("name", KNOWN)
def test_no_layout_sets_a_background_or_backdrop_on_the_slide_itself(name: str) -> None:
    css = load_layouts(FileSystem())[name].css
    selectors = re.findall(r"([^{}]+)\{", css)

    assert [s.strip() for s in selectors if SLIDE_ITSELF.search(s)] == []


# The tracker tokens the page stylesheet defines once, each from a contract token.
TRACKER_TOKENS = set(
    re.findall(
        r"^\s*(--tracker-[\w-]+):", PAGE_CSS.read_text(encoding="utf-8"), re.MULTILINE
    )
)


@pytest.mark.parametrize("path", [*LAYOUT_FILES, PAGE_CSS], ids=lambda p: p.name)
def test_every_token_a_layout_reads_is_a_contract_or_tracker_token(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    used = set(re.findall(r"var\((--[\w-]+)", text))
    # A property the layout's own markup sets from the slide, as the big number's length.
    own = set(re.findall(r"(--[\w-]+): \{\{", text))
    # Besides the contract, the page's motion names: its :root timings and the entry and
    # typing indexes the page script sets from data-enter and data-type.
    roots = re.findall(r":root \{([^}]*)\}", PAGE_CSS.read_text(encoding="utf-8"))
    assert roots
    motion = {
        *re.findall(r"(--motion-[\w-]+):", "".join(roots)),
        "--enter-index",
        "--type-index",
    }
    # A mark slot is a property the page sets from the family's mark, never a file name.
    marks = {f"--mark-{slot}" for slot in MARK_SLOTS}
    # The slide unit and the text roles every size on a slide is set from.
    scale = {"--u", *(f"--t-{role}" for role in TEXT_ROLES)}

    allowed = {
        *TOKENS,
        *OPTIONAL_TOKENS,
        *SCRIM_TOKENS,
        *TRACKER_TOKENS,
        *motion,
        *marks,
        *scale,
        *own,
    }
    assert used <= allowed


def test_only_the_layouts_a_deck_uses_ship_their_css(tmp_path: Path) -> None:
    _, covers = build(tmp_path, single("cover"))
    _, cards = build(tmp_path, single("cards"))

    assert ".cover {" in covers and ".card {" not in covers and ".head {" not in covers
    assert ".card {" in cards and ".head {" in cards and ".cover {" not in cards
    assert cards.count(".head {") == 1
    assert "<style>" not in cards.split("<body")[1]


# The visible-word count: the words a layout shows, for the word budgets (ADR-004).


def _words(name: str, **common: Any) -> int:
    """The visible words of the example slide of ``name``, with ``common`` fields added."""
    deck = single(name, {**_slide(name), **common})
    (slide,) = to_deck(deck, models(load_layouts(FileSystem()))).slides
    return visible_words(slide)


def test_visible_words_count_the_text_a_layout_shows() -> None:
    quote = _slide("quote")
    expected = sum(len(quote[k].split()) for k in ("text", "cite", "role"))

    assert _words("quote") == expected


def test_visible_words_leave_out_link_targets_numbers_and_choices() -> None:
    assert _words("closing") == sum(len(t.split()) for t in shown_by("closing"))
    assert _words("stats") == sum(
        len(t.split()) for t in shown_by("stats") if not t.replace(".", "").isdigit()
    )
    assert _words("split") == sum(len(t.split()) for t in shown_by("split"))
    assert _words("agenda") == sum(len(t.split()) for t in shown_by("agenda"))


def test_visible_words_ignore_the_common_slide_fields() -> None:
    assert _words("quote", notes="many words " * 20, tags=["x"]) == _words("quote")


def test_the_closing_links_are_pills_in_the_mono_font_edged_in_a_token() -> None:
    css = load_layouts(FileSystem())["closing"].css
    rule = re.search(r"\.closing-links a \{([^}]*)\}", css)

    assert rule is not None
    assert "var(--font-mono)" in rule[1]
    assert "border-radius: 999px;" in rule[1]
    assert re.search(r"border: 1px solid var\(--[\w-]+\);", rule[1])
    assert "padding:" in rule[1]
