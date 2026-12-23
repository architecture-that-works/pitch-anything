"""A layout's rendering decided from its own CSS, without a build: the big number's column
capped at half the slide, the words keeping the rest, and a size that shrinks smoothly with
the number's length within 40 units (src/layouts/bignum/). The page markup is checked in
test_layout_rendering.py."""

import re

import pytest

from src.deck.layouts import load_layouts
from src.files import FileSystem

pytestmark = pytest.mark.unit

BIGNUM = load_layouts(FileSystem())["bignum"]
FIT = BIGNUM.model.number_fit["value"]


def rule(selector: str) -> str:
    """The declarations of ``selector`` in the bignum layout's own CSS."""
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}$", BIGNUM.css, re.MULTILINE)
    assert match is not None, selector
    return match[1]


def size_in_units(chars: int) -> float:
    """The number's font size in slide units for a shown length of ``chars``: the layout's
    ``.bignum-num`` font-size, evaluated with ``--u`` at 1."""
    size = re.search(r"font-size: ([^;]+);", rule(".bignum-num"))
    assert size is not None
    expression = size[1].replace("var(--u)", "1").replace("var(--chars)", str(chars))
    assert re.fullmatch(r"[\d.\s()*/+,minaxcl-]+", expression), expression
    # The layout's own CSS, checked above to hold only arithmetic, min and max.
    return eval(expression.replace("calc", ""), {"min": min, "max": max})


def test_the_number_column_is_capped_at_half_and_the_words_keep_the_rest() -> None:
    grid, number, words = rule(".bignum"), rule(".bignum-num"), rule(".bignum-text")

    assert "grid-template-columns: fit-content(50%) minmax(0, 1fr)" in grid
    assert "max-width: calc(50 * var(--u))" in number
    assert "white-space: nowrap" in number
    assert "min-width: calc(37 * var(--u))" in words


def test_the_number_shrinks_smoothly_and_stays_within_40_units() -> None:
    sizes = [size_in_units(n) for n in range(1, FIT + 1)]

    assert sizes == sorted(sizes, reverse=True)
    assert len(set(sizes[2:])) == len(sizes) - 2
    assert all(n * 0.62 * s <= 40 + 1e-9 for n, s in enumerate(sizes, 1))
