"""The bignum layout fits its slide (src/layouts/bignum/): the shown number takes at most half the
slide's width, its size steps down with its length to a floor at the contract's ``fit``, and the
label and context keep a readable column beside it. Proved from the markup and the CSS, with no
browser (ADR-012); the deck check of a number too long to fit is in test_check.py."""

import re

from building import OUT, build_text, sections

from src.deck.layouts import load_layouts
from src.files import FileSystem

BIGNUM = load_layouts(FileSystem())["bignum"]


def rule(selector: str) -> str:
    """The declarations of ``selector`` in the layout's own CSS."""
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}$", BIGNUM.css, re.MULTILINE)
    assert match is not None, selector
    return match[1]


def number_of(deck_text: str) -> str:
    code, files = build_text(deck_text)
    assert code == 0
    (section,) = sections(files.writes[OUT])
    match = re.search(r'<p class="bignum-num" ([^>]*)>([^<]*)</p>', section)
    assert match is not None
    return match[0]


def test_the_number_column_is_capped_at_half_and_the_words_keep_the_rest() -> None:
    grid, number, words = rule(".bignum"), rule(".bignum-num"), rule(".bignum-text")

    assert "grid-template-columns: fit-content(50%) minmax(0, 1fr)" in grid
    assert "max-width: 50vw" in number
    assert "white-space: nowrap" in number
    assert "min-width: calc(42vw - 5vw)" in words


def test_the_number_steps_down_with_its_length_to_a_floor_at_the_fit() -> None:
    number = rule(".bignum-num")

    # Full size for a short number; past that, 40vw across its characters at 0.62em each,
    # never below the size at which the fit's count of characters spans 40vw.
    assert (
        "font-size: max(calc(40vw / (var(--fit) * 0.62)), "
        "min(clamp(5rem, 18vw, 15rem), calc(40vw / (var(--chars) * 0.62))))"
    ) in number
    assert BIGNUM.model.number_fit == {"value": 10}


def test_the_default_slide_carries_its_length_and_the_fit_and_is_within_it() -> None:
    shown = number_of("meta: {title: T}\nslides:\n  - use: metrics/one-big-number\n")

    assert 'style="--chars: 9; --fit: 10"' in shown
    assert shown.endswith(">2.5 weeks</p>")
    assert len("2.5 weeks") <= BIGNUM.model.number_fit["value"]


def test_a_short_number_keeps_the_full_size() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n    value: 3\n    label: L\n"
    )

    assert 'style="--chars: 1; --fit: 10"' in shown
    assert shown.endswith(">3</p>")
