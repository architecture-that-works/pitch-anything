"""The everyday layouts of a talk (src/deck/patterns/, ADR-002, ADR-005): a deck naming them
builds into one page in which each slide's text appears, a slide that breaks its layout's
fields fails the build, layouts read colour and type from contract tokens only, and the deck
picks one theme. All checked on the built HTML text (ADR-012)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from markupsafe import escape

from src.deck.build import main
from src.deck.contract import PATTERNS_DIR, load_patterns, models
from src.deck.files import FileSystem
from src.deck.loader import read_deck, to_deck
from src.deck.structure import DefinitionError
from src.deck.themes import OPTIONAL_TOKENS, THEMES_DIR, TOKENS, load_themes
from src.deck.words import visible_words

CATALOG = Path(__file__).parent / "fixtures" / "catalog.yaml"
ENGINE_CSS = PATTERNS_DIR.parent / "engine" / "deck.css"
LAYOUT_FILES = sorted(PATTERNS_DIR.glob("*.html"))
KNOWN = sorted(load_patterns(FileSystem()))
# A raw colour: a hex colour or a colour function (ADR-005); layouts use tokens instead.
RAW_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(",
)
# Not shown on the slide: a choice that steers the layout, a link target, an index.
HIDDEN_KEYS = {"pattern", "kind", "url", "current", "accent", "flip"}


def catalog() -> dict[str, Any]:
    return read_deck(FileSystem(), CATALOG)


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    source = tmp_path / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    out = tmp_path / "deck.html"
    code = main([str(source), "-o", str(out)])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def sections(page: str) -> list[str]:
    return page.split('<section class="slide"')[1:]


def shown(value: Any, key: str = "") -> list[str]:
    """The text a slide shows: every string and number under its keys, minus hidden ones."""
    if key in HIDDEN_KEYS or isinstance(value, bool):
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
    for resource in ("<link", " src=", "@import", "url("):
        assert resource not in page


def test_the_catalog_holds_exactly_one_slide_per_known_layout() -> None:
    names = [s["pattern"] for s in catalog()["slides"]]

    assert sorted(names) == KNOWN
    assert len(KNOWN) == 11


def test_a_slide_without_a_title_has_no_title_attribute(tmp_path: Path) -> None:
    _, page = build(tmp_path, catalog())
    by_layout = {s.split('data-pattern="')[1].split('"')[0]: s for s in sections(page)}

    for layout in ("quote", "statement"):
        assert "data-title" not in by_layout[layout].split(">")[0]
    assert 'data-title="Three ways forward"' in by_layout["cards"]


def test_layout_text_in_records_is_html_escaped(tmp_path: Path) -> None:
    deck = catalog()
    deck["slides"][6]["cards"][0]["title"] = "<b>Bold & co</b>"
    deck["slides"][10]["links"][0]["url"] = 'https://example.org/?a=1&b="2"'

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
            {"pattern": "compare", "title": "T", "left_label": "A", "right_label": "B"},
            "slide 1 (compare): 'rows' is required",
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
        "missing list",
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


@pytest.mark.parametrize("path", [*LAYOUT_FILES, ENGINE_CSS], ids=lambda p: p.name)
def test_every_token_a_layout_reads_is_a_contract_token(path: Path) -> None:
    used = set(re.findall(r"var\((--[\w-]+)", path.read_text(encoding="utf-8")))

    assert used <= {*TOKENS, *OPTIONAL_TOKENS}


def test_every_theme_sets_every_contract_token_and_belongs_to_a_family() -> None:
    themes = load_themes(FileSystem())

    assert sorted(themes.css) == sorted(p.stem for p in THEMES_DIR.glob("*.css"))
    assert {"neutral.dark", "neutral.light", "atw.dark", "atw.light"} <= set(themes.css)
    for name, css in themes.css.items():
        for token in TOKENS:
            assert f"{token}:" in css, (name, token)
        assert RAW_COLOUR.search(css), name


class OneTheme:
    """The real engine files, with one theme file replaced by ``text``."""

    def __init__(self, name: str, text: str) -> None:
        self.name, self.text = name, text

    def read_text(self, path: Path) -> str:
        return self.text if path.stem == self.name else FileSystem().read_text(path)

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        names = FileSystem().list_names(folder, suffix)
        return sorted({*names, self.name}) if folder == THEMES_DIR else names


@pytest.mark.parametrize(
    ("name", "text", "error"),
    [
        (
            "neutral.dark",
            ":root{--bg:#000}",
            "neutral.dark.css: theme does not set --bg-deep",
        ),
        (
            "neutral.dim",
            ":root{}",
            "neutral.dim.css: a theme is named <family>.<dark or light>",
        ),
    ],
)
def test_a_theme_missing_a_token_or_a_mode_is_a_definition_error(
    name: str, text: str, error: str
) -> None:
    with pytest.raises(DefinitionError, match=re.escape(error)):
        load_themes(OneTheme(name, text))


def test_the_page_ships_only_the_chosen_theme(tmp_path: Path) -> None:
    deck = catalog()
    deck["meta"].update(style="atw", theme="light")
    themes = load_themes(FileSystem())

    _, page = build(tmp_path, deck)

    assert '<body data-style="atw" data-theme="light">' in page
    assert themes.css["atw.light"] in page
    for other in set(themes.css) - {"atw.light"}:
        assert themes.css[other] not in page


def test_a_deck_without_a_style_gets_the_neutral_dark_theme(tmp_path: Path) -> None:
    _, page = build(tmp_path, catalog())

    assert '<body data-style="neutral" data-theme="dark">' in page
    assert load_themes(FileSystem()).css["neutral.dark"] in page


@pytest.mark.parametrize(
    ("meta", "message"),
    [
        (
            {"style": "retro"},
            "meta: 'style' must be one of atw, neutral, studio",
        ),
        (
            {"style": "studio", "theme": "dark"},
            (
                "meta: 'theme' must be light for style 'studio' (themes: atw.dark, atw.light, "
                "neutral.dark, neutral.light, studio.light)"
            ),
        ),
        ({"style": "studio"}, "meta: 'theme' must be light for style 'studio'"),
        ({"theme": "dim"}, "meta: 'theme' must be one of dark, light"),
    ],
    ids=["unknown style", "missing pairing", "default mode missing", "unknown mode"],
)
def test_a_style_or_theme_that_does_not_exist_fails_the_build(
    meta: dict[str, str],
    message: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck = {"meta": {"title": "T", **meta}, "slides": [_slide("cover")]}

    assert build(tmp_path, deck) == (1, "")
    assert capsys.readouterr().err.startswith(f"deck.yaml: {message}")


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
    (slide,) = to_deck(
        deck, models(load_patterns(FileSystem())), load_themes(FileSystem()).meta
    ).slides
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
    (slide,) = to_deck(
        deck, models(load_patterns(FileSystem())), load_themes(FileSystem()).meta
    ).slides

    assert visible_words(slide) == _words("quote")
