"""The drawings of the layouts that are mostly words: cover, chapter, statement, quote, closing,
agenda and brief. Each places its fields top down; the field a layout's title placeholder holds
is ``title``, or ``text`` for a statement and a quote."""

from typing import Any

from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    GAP,
    KICKER,
    LOW,
    MUTED,
    TEXT,
    field_text,
    heading,
    text,
    title,
    value,
)
from src.powerpoint.paint import Painter, Text, field_of

_MARKER = 54_864  # the width of the current part's marker on the rail, 0.06 in


def cover(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, role="display"),
            field_text(slide, "subtitle", "lede", MUTED),
            field_text(slide, "byline", "body", TEXT),
        ],
        LOW,
        GAP,
    )


def chapter(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "part", "kicker", KICKER),
            title(slide, role="display"),
            field_text(slide, "line", "lede", MUTED),
        ],
        LOW,
        GAP,
    )


def statement(slide: Any, p: Painter) -> None:
    p.stack(
        [
            field_text(slide, "kicker", "kicker", KICKER),
            title(slide, key="text", role="display"),
            field_text(slide, "sub", "lede", MUTED),
        ],
        LOW,
        GAP,
    )


def quote(slide: Any, p: Painter) -> None:
    p.stack(
        [
            title(slide, key="text", role="display"),
            field_text(slide, "cite", "heading", KICKER),
            field_text(slide, "role", "body", MUTED),
        ],
        LOW,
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
        LOW,
        GAP,
    )


def agenda(slide: Any, p: Painter) -> None:
    """A rail in the track down the left of the points, each point in order beside it; the
    parts before ``current`` muted as done, ``current`` in the accent with a marker on the
    rail."""
    rest = heading(p, slide)
    current = value(slide, "current") or 0

    def colour(n: int) -> str:
        return MUTED if n < current else KICKER if n == current else TEXT

    beside = Box(rest.x + 2 * GAP, rest.y, rest.w - 2 * GAP, rest.h)
    y = beside.y
    for n, point in enumerate(value(slide, "points"), 1):
        where = field_of("points", n)
        room = Box(beside.x, y, beside.w, max(beside.bottom - y, 0))
        height = p.text(Text(where, str(point), "lede", colour(n)), room)
        if n == current:
            marker = Box(rest.x - _MARKER // 2, y, _MARKER, height)
            p.shape(f"{where.name} marker", marker, "--accent", None, "rect")
        y += height + GAP
    rail = Box(rest.x, rest.y, 0, y - GAP - rest.y)
    p.rule(field_of("points").name, rail, "--track")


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
