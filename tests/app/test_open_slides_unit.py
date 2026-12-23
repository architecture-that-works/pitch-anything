"""Which slides are open and whose they are (src/deck/open_slides.py, ADR-006), decided on a deck
held in memory: a draft, a review and a brief are open whatever a brief's status says, no status
counts as final; the owner list sorts by owner and puts unowned slides last. The marks they
draw, ``--final`` and ``pitch owners`` are in test_open_slides.py."""

from typing import Any

import pytest

from src.deck.layouts import load_layouts, models
from src.deck.loader import to_deck
from src.deck.open_slides import OpenSlide, open_slides, owner_lines
from src.files import FileSystem

pytestmark = pytest.mark.unit

LAYOUTS = models(load_layouts(FileSystem()))
BRIEF = {"pattern": "brief", "title": "The plan", "asks": ["One step"]}


def cover(**fields: Any) -> dict[str, Any]:
    return {"pattern": "cover", "title": "A", **fields}


@pytest.mark.parametrize(
    ("slide", "reason"),
    [
        (cover(status="draft"), "draft"),
        (cover(status="review"), "review"),
        (BRIEF, "brief"),
        ({**BRIEF, "status": "final"}, "brief"),
        (cover(status="final"), None),
        (cover(), None),
    ],
    ids=["draft", "review", "brief", "brief marked final", "final", "no status"],
)
def test_a_slide_is_open_when_a_draft_a_review_or_a_brief(
    slide: dict[str, Any], reason: str | None
) -> None:
    deck = to_deck({"meta": {"title": "T"}, "slides": [slide]}, LAYOUTS)

    assert [s.reason for s in open_slides(deck)] == ([] if reason is None else [reason])


def _open(number: int, owner: str | None, slide_id: str | None = None) -> OpenSlide:
    return OpenSlide(number, "cover", slide_id, "draft", owner, "draft")


@pytest.mark.parametrize(
    ("slides", "lines"),
    [
        (
            [_open(1, None), _open(2, "Zoe", "findings"), _open(3, "Ana"), _open(4, "Zoe")],
            [
                "Ana: slide 3 (cover) draft",
                "Zoe: slide 2 (cover, findings) draft, slide 4 (cover) draft",
                "(no owner): slide 1 (cover) draft",
            ],
        ),
        ([], ["no open slides"]),
    ],
    ids=["sorted by owner, unowned last", "none open"],
)  # fmt: skip
def test_the_owner_list_sorts_by_owner_and_puts_unowned_slides_last(
    slides: list[OpenSlide], lines: list[str]
) -> None:
    assert owner_lines(slides) == lines
