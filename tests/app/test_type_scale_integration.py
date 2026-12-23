"""The type scale on a built page: a dense slide's title set as a heading and a sparse one's as
a title, and every font size the page sets is a text role."""

import pytest
from building import OUT, build_text
from test_type_scale import FONT, ROLE_SIZES, _bignum_size, _size

from src.deck.layouts import LAYOUTS_DIR
from src.styles.contract import TEXT_ROLES

pytestmark = pytest.mark.integration


def built(layout: str) -> str:
    example = (LAYOUTS_DIR / layout / "example.yaml").read_text(encoding="utf-8")
    code, files = build_text(example)
    assert code == 0
    return files.writes[OUT]


def test_a_dense_slide_sets_its_title_as_a_heading_and_a_sparse_one_as_a_title() -> (
    None
):
    cards, stats = built("cards"), built("stats")

    assert '<header class="head head--heading">' in cards
    assert "head--title" not in cards
    assert '<header class="head head--title">' in stats
    assert 'head--heading"' not in stats
    for page in (cards, stats):
        assert ".head h2 { font-size: var(--t-title);" in page
        assert ".head--heading h2 { font-size: var(--t-heading); }" in page
    assert TEXT_ROLES["heading"].share == 3.5
    assert TEXT_ROLES["title"].share == 5.4
    sizes = [_size(p, v.strip()) for p, v in FONT.findall(cards)]
    assert sizes
    assert {s for s in sizes if not _bignum_size("bignum.html", ".bignum-num", s)} <= (
        ROLE_SIZES
    )
