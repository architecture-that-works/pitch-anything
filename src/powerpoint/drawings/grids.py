"""The drawings of the layouts placed on a grid or by hand: options (options by criteria),
roadmap (work by horizon and stream), terminal (a session in a window) and canvas (each element
where the deck puts it, in percents of the slide: a text, a shape with its label, or an
arrow)."""

from typing import Any

from src.powerpoint.canvas import SLIDE_HEIGHT, SLIDE_WIDTH, Box, Kind
from src.powerpoint.drawings.frame import (
    GAP,
    KICKER,
    MUTED,
    PAD,
    TEXT,
    TITLE,
    card,
    columns,
    field_text,
    heading,
    inset,
    label,
    rows,
    text,
    value,
    window,
)
from src.powerpoint.paint import Field, Painter, Text, field_of

_RAIL = 1_828_800  # the criteria's and the streams' column, 2 in
_MARK = 182_880  # an option's mark, 0.2 in
# A canvas shape's outline, and each placeholder role's text role and colour token.
_OUTLINE: dict[str, Kind] = {"rect": "rect", "round": "rounded", "ellipse": "oval"}
_ROLES = {
    "title": ("title", TITLE),
    "subtitle": ("lede", MUTED),
    "body": ("body", TEXT),
    "quote": ("heading", TITLE),
}


def options(slide: Any, p: Painter) -> None:
    """A column per option, its name over a mark and a few words per criterion; the
    recommended column edged in the accent; the trade-off under the grid."""
    rest = heading(p, slide)
    names, criteria = value(slide, "options"), value(slide, "criteria")
    foot = rest.h // 6
    table = Box(rest.x + _RAIL, rest.y, rest.w - _RAIL, rest.h - foot - GAP)
    # The head row is as tall as the tallest option head (the recommended column's label,
    # then each name and note), at most half the table; the criteria share what is left.
    used = [0]
    for n, (option, column) in enumerate(zip(names, columns(table, len(names))), 1):
        where = field_of("options", n)
        chosen = bool(value(option, "recommended"))
        if chosen:
            p.shape(f"{where.name} column", column, "--card", "--accent", "rounded")
        used.append(p.stack(
            [
                label(where, "Recommended", KICKER) if chosen else None,
                text(field_of("options", n, "name"), option.name, "heading", TITLE),
                text(field_of("options", n, "note"), value(option, "note"), "label", MUTED),
            ],
            inset(Box(column.x, column.y, column.w, table.h // 2)),
            GAP // 4,
        ))  # fmt: skip
    head = max(used) + 2 * PAD + GAP // 2
    lines = rows(Box(rest.x, table.y + head, rest.w, table.h - head), len(criteria))
    for r, (criterion, line) in enumerate(zip(criteria, lines), 1):
        p.stack([text(field_of("criteria", r), criterion, "body", TEXT)],
                Box(line.x, line.y, _RAIL - GAP, line.h), 0)  # fmt: skip
        cells = zip(slide.cells[r - 1], columns(table, len(names)))
        for c, (cell, column) in enumerate(cells, 1):
            if cell is not None:
                _option(p, (r, c), cell, Box(column.x, line.y, column.w, line.h))
    where = field_of("trade_off")
    p.stack(
        [label(where, "Trade-off we accept", KICKER),
         field_text(slide, "trade_off", "body", TEXT)],
        Box(rest.x, rest.bottom - foot, rest.w, foot), GAP // 4,
    )  # fmt: skip


def _option(p: Painter, at: tuple[int, int], cell: Any, box: Box) -> None:
    """A place of the grid: a mark in its status colour and its few words."""
    r, c = at
    name, path = f"Cell {r} {c}", f"cells[{r}][{c}]"
    room = inset(box, GAP // 2)
    p.shape(f"{name} mark", Box(room.x, room.y, _MARK, _MARK),
            f"--{cell.mark}", None, "oval")  # fmt: skip
    x = room.x + _MARK + GAP // 2
    p.stack([text(Field(f"{name} text", f"{path}.text"), value(cell, "text"),
                  "label", TEXT)], Box(x, room.y, room.right - x, room.h), 0)  # fmt: skip


def roadmap(slide: Any, p: Painter) -> None:
    """A column per horizon, the first in the accent; with streams, a row per stream (and one
    for the work in none); each piece of work a card in its place, a milestone edged in the
    accent."""
    rest = heading(p, slide)
    lanes, streams = value(slide, "lanes"), value(slide, "streams") or []
    items = list(enumerate(value(slide, "items"), 1))
    loose = any(value(item, "stream") is None for _, item in items)
    kept: list[str | None] = [*streams, *([None] if loose or not streams else [])]
    rail = _RAIL if streams else 0
    grid = Box(rest.x + rail, rest.y, rest.w - rail, rest.h)
    head = rest.h // 8
    body = Box(grid.x, grid.y + head, grid.w, grid.h - head)
    for n, (lane, column) in enumerate(zip(lanes, columns(grid, len(lanes))), 1):
        colour = KICKER if n == 1 else MUTED
        p.stack([text(field_of("lanes", n), lane, "heading", colour)], column, 0)
    lines = rows(body, len(kept))
    for s, (stream, line) in enumerate(zip(kept, lines), 1):
        if stream is not None:
            p.stack([text(field_of("streams", s), stream, "label", TITLE)],
                    Box(rest.x, line.y, rail - GAP, line.h), 0)  # fmt: skip
        for lane, column in zip(
            lanes, columns(Box(body.x, line.y, body.w, line.h), len(lanes))
        ):
            here = [(n, item) for n, item in items
                    if item.lane == lane and value(item, "stream") == stream]  # fmt: skip
            for (n, item), box in zip(here, rows(column, max(len(here), 1), GAP // 2)):
                _work(p, n, item, box)


def _work(p: Painter, n: int, item: Any, box: Box) -> None:
    where = field_of("items", n)
    milestone = bool(value(item, "milestone"))
    card(
        p,
        where,
        box,
        [
            label(where, "Milestone", KICKER) if milestone else None,
            text(field_of("items", n, "title"), item.title, "body", TITLE),
            text(field_of("items", n, "note"), value(item, "note"), "label", MUTED),
        ],
        "--accent" if milestone else "--card-border",
    )


def terminal(slide: Any, p: Painter) -> None:
    rest = heading(p, slide)
    window(
        p, slide, Field("Terminal", ""), Box(rest.x, rest.y, rest.w * 3 // 4, rest.h)
    )


def canvas(slide: Any, p: Painter) -> None:
    """Each element in list order, a later one on top: a shape in its fill and stroke tokens
    with its label centred inside, an arrow, a text, or a placeholder's words in its role;
    the first title placeholder's words fill the slide's title placeholder. An empty
    placeholder draws nothing in a file."""
    titled = False
    for n, element in enumerate(slide.elements, 1):
        box = Box(element.x * SLIDE_WIDTH // 100, element.y * SLIDE_HEIGHT // 100,
                  element.w * SLIDE_WIDTH // 100, element.h * SLIDE_HEIGHT // 100)  # fmt: skip
        where = field_of("elements", n)
        words = value(element, "text")
        if element.kind == "arrow":
            _arrow(p, where.name, element, box)
            continue
        if element.kind == "shape":
            fill, stroke = value(element, "fill"), value(element, "stroke") or "track"
            outline = _OUTLINE[value(element, "shape") or "rect"]
            p.shape(where.name, box, fill and f"--{fill}", f"--{stroke}", outline)
            if words:
                room = inset(box, GAP // 2)
                middle = Box(room.x, room.y + room.h // 3, room.w, room.h - room.h // 3)
                label = Text(field_of("elements", n, "text"), words, "body", TEXT,
                             "center")  # fmt: skip
                p.stack([label], middle, 0)
            continue
        if not words:
            continue
        role = (
            (value(element, "role") or "body")
            if element.kind == "placeholder"
            else "body"
        )
        kind, colour = _ROLES[role]
        first = role == "title" and not titled
        titled = titled or first
        shown = Text(field_of("elements", n, "text"), words, kind, colour, title=first)
        p.stack([shown], box, 0)
    if not titled:
        p.canvas.no_title()


def _arrow(p: Painter, name: str, element: Any, box: Box) -> None:
    """A native straight connector along the box's middle line, in its stroke token (muted
    when left out), its triangle head at the side it points to."""
    to = value(element, "to") or "right"
    if to in ("right", "left"):
        line = Box(box.x, box.y + box.h // 2, box.w, 0)
    else:
        line = Box(box.x + box.w // 2, box.y, 0, box.h)
    stroke = value(element, "stroke") or "muted"
    p.rule(name, line, f"--{stroke}", "back" if to in ("left", "up") else "forward")
