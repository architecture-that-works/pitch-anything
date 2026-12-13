"""The drawings of the layouts that are mostly words: cover, chapter, statement, quote, closing,
agenda and brief. Each places its fields top down; the field a layout's title placeholder holds
is ``title``, or ``text`` for a statement and a quote."""

from typing import Any

from src.powerpoint.canvas import SLIDE_HEIGHT, Box
from src.powerpoint.drawings.frame import (
    CONTENT,
    GAP,
    KICKER,
    MUTED,
    TEXT,
    field_text,
    heading,
    text,
    title,
    value,
)
from src.powerpoint.paint import Painter, Text, field_of

# A slide that is one message starts a third of the way down, its text at most this wide.
_LOW = Box(
    CONTENT.x, SLIDE_HEIGHT // 3, CONTENT.w * 4 // 5, CONTENT.bottom - SLIDE_HEIGHT // 3
)


def cover(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, role="display"),
            field_text(slide, "subtitle", "lede", MUTED),
            field_text(slide, "byline", "body", TEXT),
        ],
        _LOW,
        GAP,
    )


def chapter(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "part", "kicker", KICKER),
            title(slide, role="display"),
            field_text(slide, "line", "lede", MUTED),
        ],
        _LOW,
        GAP,
    )


def statement(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="text", role="display"),
            field_text(slide, "sub", "lede", MUTED),
        ],
        _LOW,
        GAP,
    )


def quote(slide: Any, p: Painter) -> None:
    p.stack(
        [
            title(slide, key="text", role="display"),
            field_text(slide, "cite", "heading", KICKER),
            field_text(slide, "role", "body", MUTED),
        ],
        _LOW,
        GAP,
    )


def closing(slide: Any, p: Painter) -> None:
    links = [
        Text(
            field_of("links", n, "label"),
            str(value(link, "label")),
            "lede",
            KICKER,
            link=str(value(link, "url")),
        )
        for n, link in enumerate(value(slide, "links") or [], 1)
    ]
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, role="display"),
            field_text(slide, "sub", "lede", MUTED),
            *links,
            field_text(slide, "byline", "body", TEXT),
        ],
        _LOW,
        GAP,
    )


def agenda(slide: Any, p: Painter) -> None:
    """Each point in order; the parts before ``current`` muted as done, ``current`` in the
    accent."""
    rest = heading(p, slide)
    current = value(slide, "current") or 0

    def colour(n: int) -> str:
        return MUTED if n < current else KICKER if n == current else TEXT

    points = [
        text(field_of("points", n), point, "lede", colour(n))
        for n, point in enumerate(value(slide, "points"), 1)
    ]
    p.stack(points, rest, GAP)


def brief(slide: Any, p: Painter) -> None:
    rest = heading(p, slide)
    asks = [
        text(field_of("asks", n), ask, "lede", TEXT)
        for n, ask in enumerate(value(slide, "asks"), 1)
    ]
    p.stack(
        [
            *asks,
            field_text(slide, "due", "label", KICKER),
            field_text(slide, "note", "body", MUTED),
        ],
        rest,
        GAP,
    )
