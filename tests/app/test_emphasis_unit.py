"""The emphasis grammar (src/deck/emphasis.py): paired markers make spans, an unpaired
asterisk stays as written, and the plain text holds no marker; the page stylesheet sets an
accent span in the accent and a strong one bold."""

import re

import pytest

from src.deck.emphasis import Span, emphasis, plain
from src.deck.layouts import LAYOUTS_DIR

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
