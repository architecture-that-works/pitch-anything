"""The everyday layouts of a talk (src/layouts/, ADR-002, ADR-005): a deck naming them
builds into one page in which each slide's text appears, a slide that breaks its layout's
fields fails the build, and layouts read colour and type from the style contract tokens
only. All checked on the built HTML text (ADR-012)."""

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from markupsafe import escape

from src.cli import main
from src.deck.check import visible_words
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.loader import read_deck, to_deck
from src.files import FileSystem
from src.styles.contract import MARK_SLOTS, OPTIONAL_TOKENS, SCRIM_TOKENS, TOKENS

FIXTURES = Path(__file__).parent / "fixtures"
CATALOG = FIXTURES / "catalog.yaml"
ENGINE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)
KNOWN = sorted(load_layouts(FileSystem()))
# A raw colour: a hex colour or a colour function (ADR-005); layouts use tokens instead.
RAW_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(",
)
# Not shown on the slide: a choice that steers the layout, a link target, an index, a file
# the page inlines, and the speaker notes.
HIDDEN_KEYS = {"pattern", "kind", "url", "current", "accent", "flip", "poster", "notes"}


def catalog() -> dict[str, Any]:
    return read_deck(FileSystem(), CATALOG)


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    source = tmp_path / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    shutil.copy(FIXTURES / "poster.svg", tmp_path / "poster.svg")
    out = tmp_path / "deck.html"
    code = main(["build", str(source), "-o", str(out)])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def sections(page: str) -> list[str]:
    return page.split('<section class="slide"')[1:]


def shown(value: Any, key: str = "") -> list[str]:
    """The text a slide shows: every string and number under its keys, minus hidden ones. An
    empty place (null) shows nothing."""
    if key in HIDDEN_KEYS or isinstance(value, bool) or value is None:
        return []
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in shown(v, k)]
    if isinstance(value, list):
        return [t for v in value for t in shown(v, key)]
    return [f"{value:g}" if isinstance(value, float) else str(value)]


def test_the_catalog_builds_one_page_in_which_each_slide_shows_its_text(
    tmp_path: Path,
) -> None:
    deck = catalog()

    code, page = build(tmp_path, deck)

    assert code == 0
    assert list(tmp_path.glob("*.html")) == [tmp_path / "deck.html"]
    for slide, section in zip(deck["slides"], sections(page), strict=True):
        assert f'data-pattern="{slide["pattern"]}"' in section
        for text in shown(slide):
            assert str(escape(text)) in section, (slide["pattern"], text)
    for resource in ("<link", "@import", "url("):
        assert resource not in page
    assert page.count(" src=") == page.count(' src="data:')


def test_the_catalog_holds_exactly_one_slide_per_known_layout() -> None:
    names = [s["pattern"] for s in catalog()["slides"]]

    assert sorted(names) == KNOWN
    assert len(KNOWN) == 15


def test_a_slide_without_a_title_has_no_title_attribute(tmp_path: Path) -> None:
    _, page = build(tmp_path, catalog())
    by_layout = {s.split('data-pattern="')[1].split('"')[0]: s for s in sections(page)}

    for layout in ("quote", "statement"):
        assert "data-title" not in by_layout[layout].split(">")[0]
    assert 'data-title="Three ways forward"' in by_layout["cards"]


def test_layout_text_in_records_is_html_escaped(tmp_path: Path) -> None:
    deck = catalog()
    slides = {s["pattern"]: s for s in deck["slides"]}
    slides["cards"]["cards"][0]["title"] = "<b>Bold & co</b>"
    slides["closing"]["links"][0]["url"] = 'https://example.org/?a=1&b="2"'

    _, page = build(tmp_path, deck)

    assert "<b>Bold" not in page
    assert "&lt;b&gt;Bold &amp; co&lt;/b&gt;" in page
    assert 'href="https://example.org/?a=1&amp;b=&#34;2&#34;"' in page


def _slide(pattern: str) -> dict[str, Any]:
    return next(s for s in catalog()["slides"] if s["pattern"] == pattern)


def _with(pattern: str, path: str, value: Any) -> dict[str, Any]:
    """The catalog's slide of ``pattern`` with ``value`` set at ``path`` (``cards.1.tag``)."""
    slide = _slide(pattern)
    *parents, last = path.split(".")
    target: Any = slide
    for part in parents:
        target = target[int(part) if part.isdigit() else part]
    target[int(last) if last.isdigit() else last] = value
    return slide


@pytest.mark.parametrize(
    ("slide", "message"),
    [
        (_with("quote", "title", "Said"), "slide 1 (quote): unknown field 'title'"),
        (
            _with("cards", "cards.1.colour", "red"),
            "slide 1 (cards): unknown key 'colour' in 'cards[2]'",
        ),
        (
            _with("timeline", "events.0.title", ""),
            "slide 1 (timeline): 'events[1].title' is required",
        ),
        (
            _with("stats", "stats.0.value", True),
            "slide 1 (stats): 'stats[1].value' must be number",
        ),
        (
            _with("agenda", "points", ["Only one"]),
            "slide 1 (agenda): 'points' must have 2 to 6 items",
        ),
        (
            _with("split", "bullets", list("abcdef")),
            "slide 1 (split): 'bullets' must have at most 5 items",
        ),
        (
            _with("split", "visual.kind", "image"),
            "slide 1 (split): 'visual.kind' must be one of code, stat",
        ),
        (
            _with("agenda", "current", "two"),
            "slide 1 (agenda): 'current' must be integer",
        ),
        (
            _with("closing", "links.0.url", "javascript:alert(1)"),
            "slide 1 (closing): 'links[1].url' must be a link starting with http",
        ),
        (
            # Same rule as the schema pattern: schemes are lower-case.
            _with("closing", "links.0.url", "HTTPS://example.org"),
            "slide 1 (closing): 'links[1].url' must be a link starting with http",
        ),
        (
            {"pattern": "compare", "title": "T", "left_label": "A", "right_label": "B"},
            "slide 1 (compare): 'rows' is required",
        ),
        (
            _with("brief", "asks", list("abcde")),
            "slide 1 (brief): 'asks' must have 1 to 4 items",
        ),
        (
            _with("brief", "due", ["soon"]),
            "slide 1 (brief): 'due' must be string",
        ),
        (
            _with("layers", "rows", [{"label": str(n)} for n in range(6)]),
            "slide 1 (layers): 'rows' must have 2 to 5 items",
        ),
        (
            _with("layers", "columns", [{"head": str(n)} for n in range(6)]),
            "slide 1 (layers): 'columns' must have 2 to 5 items",
        ),
        (
            _with("layers", "bars", [{"name": "B", "after": 1}] * 4),
            "slide 1 (layers): 'bars' must have at most 3 items",
        ),
        (
            _with(
                "layers",
                "zones",
                [{"label": "Z", "rows": [1, 1], "columns": [1, 1]}] * 4,
            ),
            "slide 1 (layers): 'zones' must have at most 3 items",
        ),
        (
            _with("layers", "kinds", ["A", "B", "C", "D", "E"]),
            "slide 1 (layers): 'kinds' must have at most 4 items",
        ),
        (
            _with("layers", "cells.1.0.chips", list("abcdefg")),
            "slide 1 (layers): 'cells[2][1].chips' must have 1 to 6 items",
        ),
        (
            _with("layers", "cells.2.0.kind", "Rented"),
            "slide 1 (layers): kind 'Rented' in 'cells[3][1].kind' is not in 'kinds'",
        ),
        (
            _with("layers", "cells.0", [None, None]),
            "slide 1 (layers): 'cells[1]' must hold 3 entries, one per item of 'columns'",
        ),
        (
            _with("layers", "cells.1.1.span", 3),
            "slide 1 (layers): 'cells[2][2].span' must end within the 3 columns",
        ),
        (
            _with("layers", "cells.1.2", {"text": "Taken"}),
            "slide 1 (layers): 'cells[2][3]' must be empty: the span of 'cells[2][2]'",
        ),
        (
            _with("layers", "bars.0.after", 5),
            "slide 1 (layers): 'bars[1].after' must be a position in 'rows', 1 to 4",
        ),
        (
            _with("layers", "zones.0.columns", [2, 4]),
            "slide 1 (layers): 'zones[1].columns' must be a range [from, to] in 'columns'",
        ),
        (
            _with("layers", "cells.0.0.chips", ["Cart"]),
            "slide 1 (layers): 'cells[1][1]' must hold exactly one of text, chips",
        ),
        (
            _with("layers", "cells.0.0.text", ""),
            "slide 1 (layers): 'cells[1][1]' must hold exactly one of text, chips",
        ),
        (
            _with("layers", "cells.0.0.highlight", True),
            "slide 1 (layers): unknown key 'highlight' in 'cells[1][1]'",
        ),
        (
            _with("layers", "axis.along", "diagonal"),
            "slide 1 (layers): 'axis.along' must be one of rows, columns",
        ),
        (
            _with("layers", "cells.0.0.text", "word " * 100),
            "slide 1 (layers): 157 words; the budget is 120",
        ),
        (
            {"pattern": "gallery", "title": "T"},
            "slide 1: unknown pattern 'gallery'; known patterns: " + ", ".join(KNOWN),
        ),
    ],
    ids=[
        "undeclared field",
        "unknown record key",
        "missing record key",
        "wrong kind in a record",
        "too few items",
        "too many items",
        "unknown visual kind",
        "integer as text",
        "script link",
        "upper-case scheme",
        "missing list",
        "too many asks",
        "due as a list",
        "layers: sixth row",
        "layers: sixth column",
        "layers: fourth bar",
        "layers: fourth zone",
        "layers: fifth kind",
        "layers: seventh chip",
        "layers: undeclared kind",
        "layers: short row",
        "layers: span past the end",
        "layers: span over text",
        "layers: bar after no row",
        "layers: zone outside the grid",
        "layers: text and chips",
        "layers: empty text",
        "layers: a fifth emphasis step",
        "layers: axis on no side",
        "layers: over its budget",
        "unknown layout",
    ],
)
def test_a_slide_that_breaks_its_layout_fails_the_build_naming_it(
    slide: dict[str, Any],
    message: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, page = build(tmp_path, {"meta": {"title": "T"}, "slides": [slide]})

    assert (code, page) == (1, "")
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert err.startswith(f"deck.yaml: {message}")


# Tokens: layouts read colour and type from the design contract only.


@pytest.mark.parametrize("path", [*LAYOUT_FILES, ENGINE_CSS], ids=lambda p: p.name)
def test_no_layout_or_engine_rule_holds_a_raw_colour(path: Path) -> None:
    assert RAW_COLOUR.findall(path.read_text(encoding="utf-8")) == []


# The tracker tokens the engine stylesheet defines once, each from a contract token.
TRACKER_TOKENS = set(
    re.findall(
        r"^\s*(--tracker-[\w-]+):", ENGINE_CSS.read_text(encoding="utf-8"), re.MULTILINE
    )
)


@pytest.mark.parametrize("path", [*LAYOUT_FILES, ENGINE_CSS], ids=lambda p: p.name)
def test_every_token_a_layout_reads_is_a_contract_or_tracker_token(path: Path) -> None:
    used = set(re.findall(r"var\((--[\w-]+)", path.read_text(encoding="utf-8")))
    # Besides the contract, the engine's motion names: its :root timings and the entry index
    # the page script sets from data-enter.
    roots = re.findall(r":root \{([^}]*)\}", ENGINE_CSS.read_text(encoding="utf-8"))
    assert roots
    motion = {*re.findall(r"(--motion-[\w-]+):", "".join(roots)), "--enter-index"}
    # A mark slot is a property the page sets from the family's mark, never a file name.
    marks = {f"--mark-{slot}" for slot in MARK_SLOTS}

    allowed = {
        *TOKENS,
        *OPTIONAL_TOKENS,
        *SCRIM_TOKENS,
        *TRACKER_TOKENS,
        *motion,
        *marks,
    }
    assert used <= allowed


def test_only_the_layouts_a_deck_uses_ship_their_css(tmp_path: Path) -> None:
    _, covers = build(tmp_path, {"meta": {"title": "T"}, "slides": [_slide("cover")]})
    _, cards = build(tmp_path, {"meta": {"title": "T"}, "slides": [_slide("cards")]})

    assert ".cover {" in covers and ".card {" not in covers and ".head {" not in covers
    assert ".card {" in cards and ".head {" in cards and ".cover {" not in cards
    assert cards.count(".head {") == 1
    assert "<style>" not in cards.split("<body")[1]


# The visible-word count: the words a layout shows, for the word budgets (ADR-004).


def _words(pattern: str) -> int:
    deck = catalog()
    deck["slides"] = [s for s in deck["slides"] if s["pattern"] == pattern]
    (slide,) = to_deck(deck, models(load_layouts(FileSystem()))).slides
    return visible_words(slide)


def test_visible_words_count_the_text_a_layout_shows() -> None:
    quote = _slide("quote")
    expected = sum(len(quote[k].split()) for k in ("text", "cite", "role"))

    assert _words("quote") == expected


def test_visible_words_leave_out_link_targets_numbers_and_choices() -> None:
    closing, stats, split = _slide("closing"), _slide("stats"), _slide("split")

    assert _words("closing") == sum(len(t.split()) for t in shown(closing))
    assert _words("stats") == sum(
        len(t.split()) for t in shown(stats) if not t.replace(".", "").isdigit()
    )
    assert _words("split") == sum(len(t.split()) for t in shown(split))
    assert _words("agenda") == sum(len(t.split()) for t in shown(_slide("agenda")))


def test_visible_words_ignore_the_common_slide_fields() -> None:
    deck = catalog()
    deck["slides"] = [{**_slide("quote"), "notes": "many words " * 20, "tags": ["x"]}]
    (slide,) = to_deck(deck, models(load_layouts(FileSystem()))).slides

    assert visible_words(slide) == _words("quote")
