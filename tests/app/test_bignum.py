"""The bignum layout fits its slide (src/layouts/bignum/): the shown number takes at most half the
slide's width, it is as large as fits up to 26 units of the slide's 100 and shrinks smoothly with
its length down to its size at the contract's ``fit``, and the label and context keep a readable
column beside it. Proved from the markup and the CSS, with
no browser (ADR-012); the deck check of a number too long to fit is in test_check.py."""

import re

import pytest
from building import OUT, build_text, sections

from src.deck.layouts import load_layouts
from src.files import FileSystem

pytestmark = pytest.mark.integration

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


FIT = BIGNUM.model.number_fit["value"]


def size_in_units(chars: int) -> float:
    """The number's font size in slide units for a shown length of ``chars``: the layout's
    ``.bignum-num`` font-size, evaluated with ``--u`` at 1."""
    size = re.search(r"font-size: ([^;]+);", rule(".bignum-num"))
    assert size is not None
    expression = size[1].replace("var(--u)", "1").replace("var(--chars)", str(chars))
    assert re.fullmatch(r"[\d.\s()*/+,minaxcl-]+", expression), expression
    # The layout's own CSS, checked above to hold only arithmetic, min and max.
    return eval(expression.replace("calc", ""), {"min": min, "max": max})


def test_a_one_character_number_is_26_units_with_no_role_step() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n    value: 3\n    label: L\n"
    )

    assert 'style="--chars: 1"' in shown
    assert "data-size" not in shown
    assert shown.endswith(">3</p>")
    assert size_in_units(1) == pytest.approx(26)


def test_the_default_slide_carries_its_length_and_shrinks_to_fit() -> None:
    shown = number_of("meta: {title: T}\nslides:\n  - use: metrics/one-big-number\n")

    assert 'style="--chars: 9"' in shown
    assert shown.endswith(">2.5 weeks</p>")
    assert size_in_units(len("2.5 weeks")) == pytest.approx(7.17, abs=0.01)


def test_a_number_at_the_contract_fit_still_fits_half_the_slide() -> None:
    shown = number_of(
        "meta: {title: T}\nslides:\n  - pattern: bignum\n"
        f"    value: {'1' * FIT}\n    label: L\n"
    )

    assert f'style="--chars: {FIT}"' in shown
    assert size_in_units(FIT) == pytest.approx(6.45, abs=0.01)
    assert FIT * 0.62 * size_in_units(FIT) <= 40 + 1e-9
    # The floor is the size at the fit, so no shown length the check allows is wider.
    assert f"/ {FIT * 0.62:g})" in rule(".bignum-num")
    assert size_in_units(FIT + 5) == pytest.approx(size_in_units(FIT))
