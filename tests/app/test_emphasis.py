"""Emphasis in a title, a statement or a quote (issue #92): ``*word*`` in the accent and
``**word**`` strong, defined once (src/deck/emphasis.py) and read by the page and the PowerPoint
export. The asterisks never print, and every other text stays escaped. Checked on the built
HTML, CSS and .pptx (ADR-012)."""

import io
import re
from pathlib import Path
from typing import Any

import pytest
from building import DECK, FakeFiles, build_text, sections
from pptx import Presentation

from src.cli import main
from src.deck.emphasis import Span, emphasis, plain
from src.deck.layouts import LAYOUTS_DIR
from src.files import FileSystem
from src.powerpoint.look import look_of
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"
PPTX = Path("/decks/deck.pptx")
STYLE = "neutral-light"

STATEMENT = """\
meta:
  title: A *moving* talk
slides:
  - pattern: statement
    text: Motion that *means* something.
"""


# The grammar: one scanner, read by every use.


@pytest.mark.parametrize(
    ("text", "spans"),
    [
        ("Plain words", [Span("Plain words", "plain")]),
        (
            "Motion that *means* something.",
            [
                Span("Motion that ", "plain"),
                Span("means", "accent"),
                Span(" something.", "plain"),
            ],
        ),
        ("**Ship** it", [Span("Ship", "strong"), Span(" it", "plain")]),
        ("*two words*", [Span("two words", "accent")]),
        ("5 * 3 = 15", [Span("5 * 3 = 15", "plain")]),
        ("a lone *star", [Span("a lone *star", "plain")]),
        (
            "**Fast** and *calm*",
            [Span("Fast", "strong"), Span(" and ", "plain"), Span("calm", "accent")],
        ),
        ("", []),
    ],
)
def test_paired_markers_make_spans_and_an_unpaired_asterisk_stays_as_written(
    text: str, spans: list[Span]
) -> None:
    assert emphasis(text) == spans


def test_the_plain_text_holds_no_marker_asterisk() -> None:
    assert plain("**Fast** and *calm*, 5 * 3") == "Fast and calm, 5 * 3"


# The page.


def test_a_statement_shows_its_accent_word_in_the_accent_with_no_asterisk() -> None:
    code, files = build_text(STATEMENT)
    page = files.writes[Path("/decks/build/deck.html")]
    (slide,) = sections(page)

    assert code == 0
    assert "Motion that <em>means</em> something." in slide
    assert "*" not in slide
    assert "<title>A moving talk</title>" in page
    css = PAGE_CSS.read_text(encoding="utf-8")
    em = re.search(r"\.slide em \{([^}]*)\}", css)
    assert em is not None
    assert "color: var(--accent-text);" in em[1]
    assert "font-style: normal;" in em[1]
    assert re.search(r"\.slide strong \{ font-weight: \d+; \}", css)


def test_markup_typed_in_a_title_stays_text_beside_its_emphasis() -> None:
    deck = """\
meta:
  title: Escaped
slides:
  - pattern: closing
    title: <b>Bold</b> is **text** and *this* is not
  - pattern: chapter
    title: A *new* part
"""
    code, files = build_text(deck)
    closing, chapter = sections(files.writes[Path("/decks/build/deck.html")])

    assert code == 0
    assert (
        "&lt;b&gt;Bold&lt;/b&gt; is <strong>text</strong> and <em>this</em> is not"
    ) in closing
    assert "<b>" not in closing
    assert 'data-title="&lt;b&gt;Bold&lt;/b&gt; is text and this is not"' in closing
    assert "<h2>A <em>new</em> part</h2>" in chapter
    assert 'data-title="A new part"' in chapter


def test_a_quote_marks_its_emphasis_and_other_fields_are_left_as_written() -> None:
    deck = """\
meta:
  title: Quoted
slides:
  - pattern: quote
    text: It was *finally* fast.
    cite: Alex *Doe*
"""
    code, files = build_text(deck)
    (slide,) = sections(files.writes[Path("/decks/build/deck.html")])

    assert code == 0
    assert "<blockquote>It was <em>finally</em> fast.</blockquote>" in slide
    assert '<span class="quote-cite">Alex *Doe*</span>' in slide


# The PowerPoint export.


def _export(deck: str) -> Any:
    files = FakeFiles({DECK: deck})
    args = ["pptx", str(DECK), "--style", STYLE, "-o", str(PPTX)]
    assert main(args, files) == 0
    (slide,) = Presentation(io.BytesIO(files.binary[PPTX])).slides
    return slide


def test_the_powerpoint_title_writes_the_accent_word_as_its_own_run_with_no_asterisk() -> (
    None
):
    slide = _export(STATEMENT)
    look = look_of(resolve_tokens(load_styles(FileSystem()).get(STYLE)))
    runs = slide.shapes.title.text_frame.paragraphs[0].runs

    assert [r.text for r in runs] == ["Motion that ", "means", " something."]
    accent, title = look.colour("--accent-text"), look.colour("--title")
    assert [f"#{r.font.color.rgb}" for r in runs] == [
        title.upper(),
        accent.upper(),
        title.upper(),
    ]
    assert accent.upper() != title.upper()
    assert all("*" not in shape.text_frame.text for shape in slide.shapes)


def test_a_strong_span_is_its_own_bold_run_in_a_heading_title() -> None:
    deck = """\
meta:
  title: Strong
slides:
  - pattern: closing
    title: "**Ship** it"
"""
    runs = _export(deck).shapes.title.text_frame.paragraphs[0].runs

    assert [r.text for r in runs] == ["Ship", " it"]
    assert runs[0].font.bold is True
