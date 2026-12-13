"""Every layout of a talk (src/layouts/, ADR-002, ADR-005), checked from its own folder: its
``example.yaml``, a deck of one slide, builds into a page that shows the slide's text, each
``breaks`` row of its ``tests.yaml`` fails the build naming the slide, and layouts read colour
and type from the style contract tokens only. The slide the example builds is recorded beside
it as ``expected.html``: the one place that decides a layout's markup. A new layout is tested
by adding its folder; nothing here names it. All checked on the built HTML text (ADR-012)."""

import copy
import difflib
import os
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

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
# The slide a layout's example builds, recorded in the layout's folder. Set RECORD_PAGES=1 to
# record anew what the examples build now (docs/guide.md § Add a layout).
RECORDED = "expected.html"
RECORDING = os.environ.get("RECORD_PAGES") == "1"
LAYOUT_FILES = sorted(
    (p for p in LAYOUTS_DIR.glob("**/*.html") if p.name != RECORDED),
    key=lambda p: p.name,
)
KNOWN = sorted(load_layouts(FileSystem()))
# The layouts the first talks were written with: the floor a later change may not sink below.
FIRST_LAYOUTS = {
    "agenda", "brief", "cards", "chapter", "closing", "compare", "cover", "demo",
    "journey", "layers", "quote", "split", "statement", "stats", "timeline",
}  # fmt: skip
# What a tests.yaml may hold: the fields the example does not show as text, and the changes
# that break it.
TESTS_KEYS = {"not_shown", "breaks"}
# A layout's own text files; anything else in its folder is a file its example names.
TEXT_SUFFIXES = {".html", ".yaml", ".py"}
# A raw colour: a hex colour or a colour function (ADR-005); layouts use tokens instead.
RAW_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(",
)
# Never shown on a slide: the layout's name and the speaker notes. An example adds its own
# under ``not_shown``: a choice that steers the layout, a link target, an index, a file.
HIDDEN_KEYS = {"pattern", "notes"}


def example(name: str) -> dict[str, Any]:
    """The example of layout ``name``: a deck of one slide."""
    return read_deck(FileSystem(), LAYOUTS_DIR / name / "example.yaml")


def rows_of(name: str) -> dict[str, Any]:
    """The ``tests.yaml`` of layout ``name``, read as a deck is read; empty without one."""
    path = LAYOUTS_DIR / name / "tests.yaml"
    return read_deck(FileSystem(), path) if path.exists() else {}


def catalog() -> dict[str, Any]:
    """One deck holding every layout's example slide and the deck meta those slides need."""
    examples = [example(name) for name in KNOWN]
    meta: dict[str, Any] = {}
    for held in examples:
        meta.update(held["meta"])
    meta.update(title="The layout catalog", purpose="reference")
    return {"meta": meta, "slides": [held["slides"][0] for held in examples]}


def single(name: str, slide: dict[str, Any] | None = None) -> dict[str, Any]:
    """The example deck of layout ``name``, or the same deck with ``slide`` in its place."""
    held = example(name)
    return held if slide is None else {**held, "slides": [slide]}


def build(tmp_path: Path, deck: dict[str, Any]) -> tuple[int, str]:
    source = tmp_path / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    # The files the examples name (a poster) sit beside the deck, as in the layout's folder.
    for file in LAYOUTS_DIR.glob("*/*"):
        if file.is_file() and file.suffix not in TEXT_SUFFIXES:
            shutil.copy(file, tmp_path / file.name)
    out = tmp_path / "deck.html"
    code = main(["build", str(source), "-o", str(out)])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def sections(page: str) -> list[str]:
    return page.split('<section class="slide"')[1:]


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
    return shown(_slide(name), HIDDEN_KEYS | set(rows_of(name).get("not_shown", [])))


def _slide(name: str) -> dict[str, Any]:
    return example(name)["slides"][0]


def test_every_layout_folder_holds_an_example_of_its_own_layout() -> None:
    folders = sorted(p.name for p in LAYOUTS_DIR.iterdir() if p.is_dir())

    assert folders == KNOWN
    assert FIRST_LAYOUTS <= set(KNOWN)
    for name in KNOWN:
        assert [slide["pattern"] for slide in example(name)["slides"]] == [name]
        assert set(rows_of(name)) <= TESTS_KEYS, name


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


@pytest.mark.parametrize("name", KNOWN)
def test_the_example_of_a_layout_builds_the_slide_recorded_beside_it(
    name: str, tmp_path: Path
) -> None:
    recorded = LAYOUTS_DIR / name / RECORDED
    code, page = build(tmp_path, single(name))
    (section,) = sections(page)
    slide = '<section class="slide"' + section.split("</section>")[0] + "</section>\n"
    if RECORDING:
        recorded.write_text(slide, encoding="utf-8", newline="\n")
    was = recorded.read_text(encoding="utf-8") if recorded.exists() else ""
    change = "".join(
        difflib.unified_diff(
            was.splitlines(keepends=True),
            slide.splitlines(keepends=True),
            f"{name}/{RECORDED}",
            "built now",
        )
    )

    assert code == 0
    assert not change, (
        f"the {name} example no longer builds the slide recorded beside it.\n{change}\n"
        "If the change is meant, record the slide anew: run this test once with "
        "RECORD_PAGES=1 set, and review the difference in the pull request."
    )


def test_the_catalog_builds_one_page_in_which_each_slide_shows_its_text(
    tmp_path: Path,
) -> None:
    deck = catalog()

    code, page = build(tmp_path, deck)

    assert code == 0
    assert list(tmp_path.glob("*.html")) == [tmp_path / "deck.html"]
    for slide, section in zip(deck["slides"], sections(page), strict=True):
        assert f'data-pattern="{slide["pattern"]}"' in section
        for text in shown_by(slide["pattern"]):
            assert str(escape(text)) in section, (slide["pattern"], text)
    for resource in ("<link", "@import", "url("):
        assert resource not in page
    assert page.count(" src=") == page.count(' src="data:')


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


def broken(name: str, row: dict[str, Any]) -> dict[str, Any]:
    """The example slide of ``name`` as a ``breaks`` row of its tests.yaml changes it: each ``set`` path
    (``cards.1.tag``, positions from 0) takes its value, each ``without`` field is left out."""
    slide = copy.deepcopy(_slide(name))
    for path, value in row.get("set", {}).items():
        *parents, last = path.split(".")
        target: Any = slide
        for part in parents:
            target = target[int(part) if part.isdigit() else part]
        target[int(last) if last.isdigit() else last] = value
    for field in row.get("without", []):
        del slide[field]
    return slide


BREAKS = [
    pytest.param(name, row, id=f"{name}: {row['case']}")
    for name in KNOWN
    for row in rows_of(name).get("breaks", [])
]


@pytest.mark.parametrize(("name", "row"), BREAKS)
def test_a_slide_that_breaks_its_layout_fails_the_build_naming_it(
    name: str,
    row: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert set(row) <= {"case", "set", "without", "fails"}

    code, page = build(tmp_path, single(name, broken(name, row)))

    assert (code, page) == (1, "")
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert err.startswith(f"deck.yaml: slide 1 ({name}): {row['fails']}")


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


# The tracker tokens the page stylesheet defines once, each from a contract token.
TRACKER_TOKENS = set(
    re.findall(
        r"^\s*(--tracker-[\w-]+):", PAGE_CSS.read_text(encoding="utf-8"), re.MULTILINE
    )
)


@pytest.mark.parametrize("path", [*LAYOUT_FILES, PAGE_CSS], ids=lambda p: p.name)
def test_every_token_a_layout_reads_is_a_contract_or_tracker_token(path: Path) -> None:
    used = set(re.findall(r"var\((--[\w-]+)", path.read_text(encoding="utf-8")))
    # Besides the contract, the page's motion names: its :root timings and the entry index
    # the page script sets from data-enter.
    roots = re.findall(r":root \{([^}]*)\}", PAGE_CSS.read_text(encoding="utf-8"))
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
