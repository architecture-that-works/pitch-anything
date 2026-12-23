"""Every layout's folder read without a build (ADR-004, ADR-005): it holds an example of its
own layout, dense layouts declare their word budgets (the layers map one kind per kind hue), layout and page CSS read colour, type
and backdrop from contract tokens only, the visible-word count, and the closing's link
pills."""

import re
from pathlib import Path
from typing import Any

import pytest
from building import example, single
from test_examples import KNOWN
from test_layouts import (
    FIRST_LAYOUTS,
    _slide,
    shown_by,
)

from src.deck.check import visible_words
from src.deck.contract import split_contract
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.styles.contract import (
    KIND_HUES,
    MARK_SLOTS,
    OPTIONAL_TOKENS,
    SCRIM_TOKENS,
    TEXT_ROLES,
    TOKENS,
)

pytestmark = pytest.mark.unit


PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"

LAYOUT_FILES = sorted(LAYOUTS_DIR.glob("**/*.html"), key=lambda p: p.name)

# A raw colour: a hex colour or a colour function (ADR-005); layouts use tokens instead.
RAW_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(",
)


def test_every_layout_folder_holds_an_example_of_its_own_layout() -> None:
    folders = sorted(p.name for p in LAYOUTS_DIR.iterdir() if p.is_dir())

    assert folders == KNOWN
    assert FIRST_LAYOUTS <= set(KNOWN)
    for name in KNOWN:
        assert [slide["pattern"] for slide in example(name)["slides"]] == [name]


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
    # The layers map declares as many kinds as there are kind hues, each with its colours.
    layers = (LAYOUTS_DIR / "layers" / "layers.html").read_text(encoding="utf-8")
    declared, _ = split_contract("layers", layers)
    kinds = next(f for f in declared.fields if f["name"] == "kinds")
    assert kinds["max"] == len(KIND_HUES)
    for n in range(1, len(KIND_HUES) + 1):
        assert f".layers-cell.kind-{n} " in layers, n
        assert f".layers-swatch.kind-{n} " in layers, n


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


def test_every_layers_cell_and_chip_counts_as_words_and_references_do_not() -> None:
    slide = _slide("layers")
    deck = {"meta": {"title": "T"}, "slides": [slide]}
    (model,) = to_deck(deck, models(load_layouts(FileSystem()))).slides
    texts = [slide["kicker"], slide["title"], *slide["kinds"], slide["axis"]["label"]]
    texts += [v for r in slide["rows"] for v in r.values()]
    texts += [v for c in slide["columns"] for v in c.values()]
    texts += [b["name"] for b in slide["bars"]] + [b["line"] for b in slide["bars"]]
    texts += [z["label"] for z in slide["zones"]]
    for row in slide["cells"]:
        for cell in filter(None, row):
            texts += [cell["text"]] if "text" in cell else cell["chips"]

    assert visible_words(model) == sum(len(t.split()) for t in texts)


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
