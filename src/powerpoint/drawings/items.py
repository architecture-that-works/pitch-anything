"""The drawings of the layouts that set items of equal weight side by side: cards, tabs (every
panel shown, as a file has no clicks), compare, timeline and stats."""

from typing import Any

from src.deck.numbers import shown_number
from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    GAP,
    KICKER,
    MUTED,
    TEXT,
    TITLE,
    card,
    columns,
    field_text,
    grid,
    heading,
    rows,
    text,
    value,
)
from src.powerpoint.paint import Painter, field_of

_MARKER = 182_880  # a timeline marker's diameter, 0.2 in


def _panels(slide: Any, p: Painter, key: str, tag: str) -> None:
    """A card per item of ``key``: its ``tag`` field above its title and body."""
    rest = heading(p, slide)
    items = value(slide, key)
    for n, (item, box) in enumerate(zip(items, grid(rest, len(items))), 1):
        card(
            p,
            field_of(key, n),
            box,
            [
                text(field_of(key, n, tag), value(item, tag), "label", KICKER),
                text(field_of(key, n, "title"), value(item, "title"), "heading", TITLE),
                text(field_of(key, n, "body"), value(item, "body"), "body", MUTED),
            ],
        )


def cards(slide: Any, p: Painter) -> None:
    _panels(slide, p, "cards", "tag")


def tabs(slide: Any, p: Painter) -> None:
    _panels(slide, p, "tabs", "label")


def compare(slide: Any, p: Painter) -> None:
    """The two column labels, then each row's left side against its right side."""
    rest = heading(p, slide)
    left, right = columns(rest, 2)
    head = rest.h // 4
    used = max(
        p.text(_head(slide, "left_label"), Box(left.x, left.y, left.w, head)),
        p.text(_head(slide, "right_label"), Box(right.x, right.y, right.w, head)),
    )
    top = rest.y + used + GAP
    lines = rows(Box(rest.x, top, rest.w, rest.bottom - top), len(slide.rows))
    for n, (row, line) in enumerate(zip(slide.rows, lines), 1):
        for side, column in (("left", left), ("right", right)):
            item = text(field_of("rows", n, side), value(row, side), "body", TEXT)
            p.stack([item], Box(column.x, line.y, column.w, line.h), 0)


def _head(slide: Any, key: str) -> Any:
    return field_text(slide, key, "heading", KICKER)


def timeline(slide: Any, p: Painter) -> None:
    """A line across the slide, a marker on it per event, the event below its marker."""
    rest = heading(p, slide)
    events = value(slide, "events")
    p.rule("Timeline", Box(rest.x, rest.y + _MARKER // 2, rest.w, 0), "--track")
    below = Box(rest.x, rest.y + _MARKER + GAP, rest.w, rest.h - _MARKER - GAP)
    for n, (event, box) in enumerate(zip(events, columns(below, len(events))), 1):
        marker = Box(box.x, rest.y, _MARKER, _MARKER)
        p.shape(field_of("events", n, "marker").name, marker, "--accent", None, "oval")
        p.stack(
            [
                text(
                    field_of("events", n, "when"), value(event, "when"), "label", KICKER
                ),
                text(
                    field_of("events", n, "title"),
                    value(event, "title"),
                    "heading",
                    TITLE,
                ),
                text(
                    field_of("events", n, "body"), value(event, "body"), "body", MUTED
                ),
            ],
            box,
            GAP // 2,
        )


def stat_value(stat: Any) -> str:
    """The number as the page shows it: prefix, up to 15 significant digits, suffix."""
    return shown_number(
        value(stat, "value"), None, value(stat, "prefix"), value(stat, "suffix")
    )


def stats(slide: Any, p: Painter) -> None:
    """A column per number, the number over its label; the note under them."""
    rest = heading(p, slide)
    numbers = Box(rest.x, rest.y, rest.w, rest.h * 2 // 3)
    items = value(slide, "stats")
    for n, (stat, box) in enumerate(zip(items, columns(numbers, len(items))), 1):
        colour = KICKER if value(stat, "accent") else TITLE
        p.stack(
            [
                text(field_of("stats", n, "value"), stat_value(stat), "number", colour),
                text(
                    field_of("stats", n, "label"), value(stat, "label"), "body", MUTED
                ),
            ],
            box,
            GAP // 2,
        )
    note = Box(rest.x, numbers.bottom + GAP, rest.w, rest.h - numbers.h - GAP)
    p.stack([field_text(slide, "note", "body", MUTED)], note, 0)
