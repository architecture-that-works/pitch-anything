"""The drawing of the layers layout: an architecture map of rows (named on a rail at the left)
by columns (named across the top), a cell per place in the colours of its kind, the bars every
lane shares, dashed zones over blocks of cells, and a legend of the kinds and the axis under
the grid. Cells are named by row and column (``Cell 2 3``), as the deck places them."""

from typing import Any

from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    GAP,
    KICKER,
    MUTED,
    TEXT,
    TITLE,
    heading,
    inset,
    text,
    value,
)
from src.powerpoint.paint import Field, Painter, field_of

_RAIL = 1_371_600  # the row names' column, 1.5 in
_HEAD = 640_080  # the column names' row, 0.7 in
_BAR = 411_480  # a shared bar, 0.45 in
_FOOT = 320_040  # the legend and the axis, 0.35 in
_STEP = 228_600  # a cell's step number, 0.25 in
_SMALL = GAP // 2


def layers(slide: Any, p: Painter) -> None:
    rest = heading(p, slide)
    rows, columns = value(slide, "rows"), value(slide, "columns")
    bars = value(slide, "bars") or []
    foot = _FOOT if value(slide, "kinds") or value(slide, "axis") else 0
    width = (rest.w - _RAIL - _SMALL * len(columns)) // len(columns)
    xs = [rest.x + _RAIL + _SMALL + i * (width + _SMALL) for i in range(len(columns))]
    free = rest.h - _HEAD - foot - len(bars) * (_BAR + _SMALL) - _SMALL * len(rows)
    height = free // len(rows)
    for n, column in enumerate(columns, 1):
        box = Box(xs[n - 1], rest.y, width, _HEAD)
        _pair(p, ("columns", n), column, ("head", "heading", KICKER), box)
    ys, y = [], rest.y + _HEAD + _SMALL
    for n, row in enumerate(rows, 1):
        ys.append(y)
        _pair(
            p,
            ("rows", n),
            row,
            ("label", "label", TITLE),
            Box(rest.x, y, _RAIL - _SMALL, height),
        )
        y += height + _SMALL
        for b, bar in enumerate(bars, 1):
            if value(bar, "after") == n:
                _bar(p, b, bar, Box(rest.x, y, rest.right - rest.x, _BAR))
                y += _BAR + _SMALL
    kinds = value(slide, "kinds") or []
    for r, line in enumerate(value(slide, "cells"), 1):
        for c, cell in enumerate(line, 1):
            if cell is not None:
                span = value(cell, "span") or 1
                box = Box(
                    xs[c - 1], ys[r - 1], width * span + _SMALL * (span - 1), height
                )
                _cell(p, (r, c), cell, kinds, box)
    for n, zone in enumerate(value(slide, "zones") or [], 1):
        (top, bottom), (left, right) = zone.rows, zone.columns
        box = Box(xs[left - 1] - _SMALL // 2, ys[top - 1] - _SMALL // 2,
                  xs[right - 1] + width - xs[left - 1] + _SMALL,
                  ys[bottom - 1] + height - ys[top - 1] + _SMALL)  # fmt: skip
        p.dashed(field_of("zones", n).name, box, "--muted")
        label = text(field_of("zones", n, "label"), zone.label, "label", MUTED, "right")
        p.stack([label], Box(box.x, box.bottom - _STEP, box.w - _SMALL, _STEP), 0)
    _foot(p, slide, kinds, Box(rest.x, rest.bottom - foot, rest.w, foot))


def _pair(
    p: Painter, at: tuple[str, int], item: Any, name: tuple[str, str, str], box: Box
) -> None:
    """A rail or column name in the given role and colour, and its line under it."""
    key, n = at
    sub, role, colour = name
    p.stack(
        [
            text(field_of(key, n, sub), value(item, sub), role, colour),
            text(field_of(key, n, "line"), value(item, "line"), "label", MUTED),
        ],
        box,
        _SMALL // 2,
    )


def _bar(p: Painter, n: int, bar: Any, box: Box) -> None:
    p.shape(field_of("bars", n).name, box, "--card", "--accent", "rounded")
    half = box.w // 3
    inner = inset(box, _SMALL)
    p.stack([text(field_of("bars", n, "name"), bar.name, "label", TITLE)],
            Box(inner.x, inner.y, half, inner.h), 0)  # fmt: skip
    p.stack([text(field_of("bars", n, "line"), value(bar, "line"), "label", MUTED)],
            Box(inner.x + half, inner.y, inner.w - half, inner.h), 0)  # fmt: skip


def _cell(
    p: Painter, at: tuple[int, int], cell: Any, kinds: list[str], box: Box
) -> None:
    """A cell: a box in its kind's fill and edge (the card's without a kind), its text or its
    chips (one per line) and, at the top right, its step on the speaker's path."""
    r, c = at
    name, path = f"Cell {r} {c}", f"cells[{r}][{c}]"
    kind = value(cell, "kind")
    if kind in kinds:
        n = kinds.index(kind) + 1
        p.shape(name, box, f"--kind-{n}-fill", f"--kind-{n}", "rounded")
    else:
        p.shape(name, box, "--card", "--card-border", "rounded")
    chips = value(cell, "chips")
    shown = "\n".join(chips) if chips else value(cell, "text")
    sub = "chips" if chips else "text"
    step = value(cell, "step")
    room = inset(box, _SMALL)
    if step is not None:
        room = Box(room.x, room.y, room.w - _STEP - _SMALL // 2, room.h)
        marker = Box(box.right - _STEP - _SMALL // 2, box.y + _SMALL // 2, _STEP, _STEP)
        p.shape(f"{name} step marker", marker, "--accent", None, "oval")
        number = text(
            Field(f"{name} step", f"{path}.step"), step, "label", "--bg", "center"
        )
        p.stack([number], marker, 0)
    p.stack(
        [text(Field(f"{name} {sub}", f"{path}.{sub}"), shown, "label", TEXT)], room, 0
    )


def _foot(p: Painter, slide: Any, kinds: list[str], box: Box) -> None:
    """The legend of the kinds, a swatch and a name each, then the axis: an arrow and what
    it means."""
    x = box.x
    for n, kind in enumerate(kinds, 1):
        swatch = Box(x, box.y + _SMALL // 2, _STEP, _STEP)
        p.shape(
            f"{field_of('kinds', n).name} swatch",
            swatch,
            f"--kind-{n}-fill",
            f"--kind-{n}",
        )
        x += _STEP + _SMALL
        width = box.w // 6
        p.stack(
            [text(field_of("kinds", n), kind, "label", TEXT)],
            Box(x, box.y + _SMALL // 2, width, box.h),
            0,
        )
        x += width
    axis = value(slide, "axis")
    if axis is None:
        return
    arrow = Box(x + GAP, box.y + box.h // 2, box.w // 6, 0)
    p.rule(field_of("axis").name, arrow, "--muted", arrow=True)
    label = text(field_of("axis", sub="label"), axis.label, "label", MUTED)
    p.stack(
        [label],
        Box(
            arrow.right + GAP, box.y + _SMALL // 2, box.right - arrow.right - GAP, box.h
        ),
        0,
    )
