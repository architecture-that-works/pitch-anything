"""The emphasis grammar (src/deck/emphasis.py): paired markers make spans, an unpaired
asterisk stays as written, and the plain text holds no marker."""

import pytest

from src.deck.emphasis import Span, emphasis, plain

pytestmark = pytest.mark.unit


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
