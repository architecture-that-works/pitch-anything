"""The big number's size decided from its contract, without a build: the number column
capped at half the slide, the words keeping the rest, and a size that shrinks smoothly
within 40 units."""

import pytest
from test_bignum import FIT, rule, size_in_units

pytestmark = pytest.mark.unit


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
