"""The type scale on a built page: every role set from the slide unit with no maximum, and a
dense slide's title set as a heading."""

import pytest
from building import OUT, build_text
from test_type_scale import FONT, ROLE_SIZES, _bignum_size, _size

from src.deck.layouts import LAYOUTS_DIR
from src.styles.contract import TEXT_ROLES

pytestmark = pytest.mark.integration


def test_the_built_page_sets_every_role_from_the_slide_unit_with_no_maximum() -> None:
    example = (LAYOUTS_DIR / "cards" / "example.yaml").read_text(encoding="utf-8")
    code, files = build_text(example)
    assert code == 0
    page = files.writes[OUT]

    for name, role in TEXT_ROLES.items():
        assert page.count(f"--t-{name}:") == 1
        assert (
            f"--t-{name}: max({role.floor}px, calc({role.share:g} * var(--u)));" in page
        )
    # The title is 5.4% of the slide's width at any window of 640px or more.
    assert "--t-title: max(35px, calc(5.4 * var(--u)));" in page
    sizes = [_size(p, v.strip()) for p, v in FONT.findall(page)]
    assert sizes
    assert {s for s in sizes if not _bignum_size("bignum.html", ".bignum-num", s)} <= (
        ROLE_SIZES
    )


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
