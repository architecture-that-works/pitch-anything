"""Every layout of a talk (src/layouts/, ADR-002, ADR-005), built from its own folder: its
``example.yaml``, a deck of one slide, builds into a page that shows the slide's text. Every
layout together is the default deck of the library (src/library/deck.yaml): it builds into one
page in which each slide shows its text, and the catalog of every example builds the same
slides in every style. A new layout is tested by adding its folder and its default slide; only
a field it does not show as text is written here (``NOT_SHOWN``). The changes a layout's
contract refuses are unit rows of ``RULES`` (test_layout_rules.py); the folder, token and
word-count reads are in test_layouts_unit.py. All checked on the built HTML text (ADR-012)."""

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from building import build_deck, example, sections, single
from markupsafe import escape

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR, load_layouts
from src.deck.library import DEFAULT_DECK, LIBRARY_DIR, load_library
from src.deck.loader import read_deck
from src.deck.uses import resolve_uses
from src.files import FileSystem
from src.styles.registry import load_styles

pytestmark = pytest.mark.system

KNOWN = sorted(load_layouts(FileSystem()))
# The layouts the first talks were written with: the floor a later change may not sink below.
FIRST_LAYOUTS = {
    "agenda", "brief", "cards", "chapter", "closing", "compare", "cover", "demo",
    "journey", "layers", "quote", "split", "statement", "stats", "timeline",
}  # fmt: skip
# A layout's or entry's own text files; anything else beside them is a file a slide names.
TEXT_SUFFIXES = {".html", ".yaml", ".py"}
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
# The layouts that switch without a script: one radio and label per item, the one in focus
# checked (the first when the slide sets no ``focus``) (#54, #95), and the list that holds the
# items.
SWITCHING = {"tabs": "tabs", "cycle": "nodes"}


def default_deck() -> dict[str, Any]:
    """The default deck with its ``use`` slides resolved: every layout at least once."""
    files = FileSystem()
    deck, findings = resolve_uses(read_deck(files, DEFAULT_DECK), load_library(files))
    assert findings == []
    return deck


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


def test_only_the_layouts_a_deck_uses_ship_their_css(tmp_path: Path) -> None:
    _, covers = build(tmp_path, single("cover"))
    _, cards = build(tmp_path, single("cards"))

    assert ".cover {" in covers and ".card {" not in covers and ".head {" not in covers
    assert ".card {" in cards and ".head {" in cards and ".cover {" not in cards
    assert cards.count(".head {") == 1
    assert "<style>" not in cards.split("<body")[1]
