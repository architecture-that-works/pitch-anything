"""The emphasis grammar (src/deck/emphasis.py): paired markers make spans, an unpaired
asterisk stays as written, and the plain text holds no marker; the page stylesheet sets an
accent span in the accent and a strong one bold; and the PowerPoint drawing writes each span
as a run of its own, drawn in memory and read back with python-pptx (ADR-012)."""

import io
import re
from typing import Any

import pytest
import yaml
from pptx import Presentation

from src.deck.emphasis import Span, emphasis, plain
from src.deck.layouts import LAYOUTS_DIR, load_layouts, models
from src.deck.loader import to_deck
from src.files import FileSystem
from src.powerpoint.export import draw_deck
from src.powerpoint.look import look_of
from src.styles.registry import load_styles
from src.styles.tokens import resolve_tokens

pytestmark = pytest.mark.unit

PAGE_CSS = LAYOUTS_DIR.parent / "html" / "deck.css"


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
        (
            "<b>Bold</b> is **text** and *this* is not",
            [
                Span("<b>Bold</b> is ", "plain"),
                Span("text", "strong"),
                Span(" and ", "plain"),
                Span("this", "accent"),
                Span(" is not", "plain"),
            ],
        ),
        ("", []),
    ],
)
def test_paired_markers_make_spans_and_an_unpaired_asterisk_stays_as_written(
    text: str, spans: list[Span]
) -> None:
    assert emphasis(text) == spans


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("**Fast** and *calm*, 5 * 3", "Fast and calm, 5 * 3"),
        ("A *moving* talk", "A moving talk"),
        (
            "<b>Bold</b> is **text** and *this* is not",
            "<b>Bold</b> is text and this is not",
        ),
    ],
)
def test_the_plain_text_holds_no_marker_asterisk(text: str, shown: str) -> None:
    assert plain(text) == shown


def test_the_page_sets_an_accent_span_in_the_accent_and_a_strong_one_bold() -> None:
    css = PAGE_CSS.read_text(encoding="utf-8")

    em = re.search(r"\.slide em \{([^}]*)\}", css)
    assert em is not None
    assert "color: var(--accent-text);" in em[1]
    assert "font-style: normal;" in em[1]
    assert re.search(r"\.slide strong \{ font-weight: \d+; \}", css)


STYLE = "neutral-light"
DECK = """\
meta:
  title: Runs
slides:
  - pattern: statement
    text: Motion that *means* something.
  - pattern: closing
    title: "**Ship** it"
"""


def test_the_powerpoint_title_writes_each_span_as_its_own_run_with_no_asterisk() -> (
    None
):
    files = FileSystem()
    look = look_of(resolve_tokens(load_styles(files).get(STYLE)))
    deck = to_deck(yaml.safe_load(DECK), models(load_layouts(files)))
    drawn = draw_deck(deck, look, {})
    assert drawn.data is not None
    slides: list[Any] = list(Presentation(io.BytesIO(drawn.data)).slides)
    statement, closing = slides

    runs = statement.shapes.title.text_frame.paragraphs[0].runs
    assert [r.text for r in runs] == ["Motion that ", "means", " something."]
    accent, title = look.colour("--accent-text").upper(), look.colour("--title").upper()
    assert [f"#{r.font.color.rgb}" for r in runs] == [title, accent, title]
    assert accent != title
    assert all("*" not in shape.text_frame.text for shape in statement.shapes)
    strong = closing.shapes.title.text_frame.paragraphs[0].runs
    assert [r.text for r in strong] == ["Ship", " it"]
    assert strong[0].font.bold is True
