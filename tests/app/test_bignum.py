"""The bignum layout fits its slide (src/layouts/bignum/): the shown number takes at most half the
slide's width, its text role steps down with its length to title at the contract's ``fit``, and
the label and context keep a readable column beside it. Proved from the markup and the CSS, with
no browser (ADR-012); the deck check of a number too long to fit is in test_check.py."""

import re

import pytest
from building import OUT, build_text, sections

from src.deck.layouts import load_layouts
from src.files import FileSystem
from src.styles.contract import TEXT_ROLES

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
    assert "max-width: calc(50 * var(--u))" in number
    assert "white-space: nowrap" in number
    assert "min-width: calc(37 * var(--u))" in words


# The role of each shown length: the largest whose characters, at most 0.62em each, span no
# more than 40 of the slide's 100 units.
STEPS = [
    (1, "number"),
    (5, "number"),
    (6, "display"),
    (7, "display"),
    (8, "title"),
    (10, "title"),
]


@pytest.mark.parametrize(("length", "role"), STEPS)
def test_the_number_steps_down_a_role_with_its_length_and_stays_within_40_units(
    length: int, role: str
) -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n"
        f"    value: {'1' * length}\n    label: L\n"
    )

    assert f'data-size="{role}"' in shown
    assert length * 0.62 * TEXT_ROLES[role].share <= 40
    assert length <= BIGNUM.model.number_fit["value"] == 10
    size = (
        rule(".bignum-num")
        if role == "number"
        else rule(f'.bignum-num[data-size="{role}"]')
    )
    assert f"var(--t-{role})" in size


def test_the_default_slide_carries_its_length_and_the_fit_and_is_within_it() -> None:
    shown = number_of("meta: {title: T}\nslides:\n  - use: metrics/one-big-number\n")

    assert 'data-size="title"' in shown
    assert shown.endswith(">2.5 weeks</p>")
    assert len("2.5 weeks") <= BIGNUM.model.number_fit["value"]


def test_a_short_number_keeps_the_full_size() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n    value: 3\n    label: L\n"
    )

    assert 'data-size="number"' in shown
    assert shown.endswith(">3</p>")
