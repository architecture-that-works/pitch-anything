"""The drawings of the layouts that set items of equal weight side by side: cards, tabs (a row
of pills, the first filled, above every panel at full width, as a file has no clicks), compare
(each row a box, an arrow and a lit box), timeline and stats."""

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
    inset,
    rows,
    text,
    value,
)
from src.powerpoint.paint import Field, Painter, Text, field_of

_MARKER = 182_880  # a timeline marker's diameter, 0.2 in
_ARROW = 2 * GAP  # the width of a compare row's arrow
_PILL = 457_200  # a tab pill's height, 0.5 in


def cards(slide: Any, p: Painter) -> None:
    """A card per item: its tag above its title and body."""
    rest = heading(p, slide)
    items = value(slide, "cards")
    for n, (item, box) in enumerate(zip(items, grid(rest, len(items))), 1):
        card(
            p,
            field_of("cards", n),
            box,
            [
                text(field_of("cards", n, "tag"), value(item, "tag"), "label", KICKER),
                text(
                    field_of("cards", n, "title"),
                    value(item, "title"),
                    "heading",
                    TITLE,
                ),
                text(field_of("cards", n, "body"), value(item, "body"), "body", MUTED),
            ],
        )


def tabs(slide: Any, p: Painter) -> None:
    """A pill per tab's label, the first filled in the accent as the page opens; below them
    every panel at full width, one per row, its title beside its body."""
    rest = heading(p, slide)
    items = value(slide, "tabs")
    pills = columns(Box(rest.x, rest.y, rest.w, _PILL), 5)
    for n, (item, pill) in enumerate(zip(items, pills), 1):
        where = field_of("tabs", n, "label")
        chosen = n == 1
        fill, edge = ("--accent", None) if chosen else (None, "--track")
        p.shape(f"{where.name} pill", pill, fill, edge, "rounded")
        words = str(value(item, "label"))
        p.text(
            Text(where, words, "label", "--bg" if chosen else MUTED, "center"),
            inset(pill),
        )
    top = rest.y + _PILL + GAP
    below = Box(rest.x, top, rest.w, rest.bottom - top)
    for n, (item, box) in enumerate(zip(items, rows(below, len(items))), 1):
        p.shape(field_of("tabs", n).name, box, "--card", "--card-border", "rounded")
        name, body = _beside(inset(box))
        title = text(
            field_of("tabs", n, "title"), value(item, "title"), "heading", TITLE
        )
        p.stack([title], name, 0)
        p.stack(
            [text(field_of("tabs", n, "body"), value(item, "body"), "body", MUTED)],
            body,
            0,
        )


def _beside(box: Box) -> tuple[Box, Box]:
    """A panel's room split into its title's third and its body's two thirds, side by side,
    so five panels fit stacked one per row."""
    w = (box.w - GAP) // 3
    return Box(box.x, box.y, w, box.h), Box(
        box.x + w + GAP, box.y, box.w - w - GAP, box.h
    )


def compare(slide: Any, p: Painter) -> None:
    """The two column labels, then per row the left side in a box, an arrow in the accent and
    the right side in a lit box."""
    rest = heading(p, slide)
    w = (rest.w - _ARROW - 2 * GAP) // 2
    mid, right = rest.x + w + GAP, rest.x + w + 2 * GAP + _ARROW
    head = rest.h // 4
    used = max(
        p.text(_head(slide, "left_label", MUTED), Box(rest.x, rest.y, w, head)),
        p.text(_head(slide, "right_label", KICKER), Box(right, rest.y, w, head)),
    )
    top = rest.y + used + GAP
    lines = rows(Box(rest.x, top, rest.w, rest.bottom - top), len(slide.rows))
    for n, (row, line) in enumerate(zip(slide.rows, lines), 1):
        left_side, right_side = (
            field_of("rows", n, "left"),
            field_of("rows", n, "right"),
        )
        card(
            p,
            Field(f"{left_side.name} box", left_side.path),
            Box(rest.x, line.y, w, line.h),
            [text(left_side, value(row, "left"), "body", MUTED)],
        )
        arrow = Box(mid, line.y + (line.h - _ARROW) // 2, _ARROW, _ARROW)
        p.shape(field_of("rows", n, "arrow").name, arrow, "--accent", None, "right")
        # The lit box: a card filled with the accent's tint and edged in the accent.
        lit = Box(right, line.y, w, line.h)
        p.shape(f"{right_side.name} box", lit, "--accent-fill", "--accent", "rounded")
        p.stack([text(right_side, value(row, "right"), "body", TEXT)], inset(lit), 0)


def _head(slide: Any, key: str, colour: str) -> Any:
    return field_text(slide, key, "kicker", colour)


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
