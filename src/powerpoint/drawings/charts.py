"""The drawings of the layouts that chart numbers: scorecard (a card per measure, with how it
moved and a small line of its last values) and trend (lines over time, a dashed target and a
marked event, each line's name and last value at its end). Every line is a native freeform, so
its points stay editable."""

from collections.abc import Sequence
from typing import Any

from src.deck.numbers import end_label, names_fit, shown_number, spread
from src.powerpoint.canvas import Box, Kind
from src.powerpoint.drawings.frame import (
    GAP,
    MUTED,
    TEXT,
    TITLE,
    card,
    columns,
    heading,
    inset,
    text,
    value,
)
from src.powerpoint.paint import Field, Painter, Text, field_of

_ARROW = 228_600  # a measure's direction arrow, 0.25 in
_SPARK = 365_760  # a measure's small line, 0.4 in high
_LABEL = 274_320  # a row of small text under or beside a chart, 0.3 in
_DIRECTION: dict[str, Kind] = {"up": "up", "down": "down"}
# A measure's health: the one status token that paints it and the word that says it.
_HEALTH = {
    "on-track": ("--positive", "on track"),
    "at-risk": ("--warning", "at risk"),
    "off-track": ("--danger", "off track"),
}


def points(
    values: Sequence[float], lo: float, hi: float, box: Box
) -> list[tuple[int, int]]:
    """``values`` spread evenly across ``box``, ``lo`` at its bottom and ``hi`` at its top."""
    span = (hi - lo) or 1
    last = max(len(values) - 1, 1)
    return [
        (box.x + round(i * box.w / last), box.bottom - round((v - lo) / span * box.h))
        for i, v in enumerate(values)
    ]


def scorecard(slide: Any, p: Painter) -> None:
    """A card per measure: its name, where it stands, how it moved and whether that is on
    track, its target and its last values; the measure that needs attention under them."""
    rest = heading(p, slide)
    focus = value(slide, "focus")
    # A quarter of the room: a larger share leaves the cards with a spark line too short for
    # their target.
    foot = rest.h // 4 if focus is not None else 0
    row = Box(rest.x, rest.y, rest.w, rest.h - foot - GAP * (foot > 0))
    metrics = value(slide, "metrics")
    for n, (metric, box) in enumerate(zip(metrics, columns(row, len(metrics))), 1):
        _measure(p, n, metric, box)
    if focus is None:
        return
    where = field_of("focus")
    box = Box(rest.x, rest.bottom - foot, rest.w, foot)
    p.shape(where.name, box, "--inset", "--accent", "rounded")
    about = value(focus, "metric")
    said = "Focus" + (f" · {about}" if about else "")
    # The label and the owner share the panel's first line, the owner at its right; the
    # focus text takes the room under them.
    inner = inset(box)
    left, right = columns(Box(inner.x, inner.y, inner.w, inner.h // 2), 2)
    owner = value(focus, "owner")
    used = max(
        p.stack([Text(field_of("focus", sub="metric"), said, "label", MUTED)], left, 0),
        p.stack(
            [text(field_of("focus", sub="owner"), owner, "label", MUTED, "right")],
            right,
            0,
        ),
    )
    top = inner.y + used + GAP // 4
    p.stack(
        [text(field_of("focus", sub="text"), value(focus, "text"), "body", TEXT)],
        Box(inner.x, top, inner.w, inner.bottom - top),
        0,
    )


def _measure(p: Painter, n: int, metric: Any, box: Box) -> None:
    colour, word = _HEALTH[value(metric, "health") or "on-track"]
    spark = value(metric, "spark")
    where = field_of("metrics", n)
    room = Box(box.x, box.y, box.w, box.h - (_SPARK + GAP if spark else 0))
    delta = value(metric, "delta")
    moved = f"{delta} · " if delta else ""
    card(p, where, box, [])
    inner = inset(room)
    used = p.stack(
        [
            text(field_of("metrics", n, "name"), metric.name, "label", MUTED),
            text(field_of("metrics", n, "value"), metric.value, "title", TITLE),
        ],
        inner,
        GAP // 4,
    )
    y = inner.y + used + GAP // 2
    direction = _DIRECTION[value(metric, "direction") or "up"]
    p.shape(f"{where.name} direction", Box(inner.x, y, _ARROW, _ARROW),
            colour, None, direction)  # fmt: skip
    x = inner.x + _ARROW + GAP // 2
    p.stack(
        [
            text(field_of("metrics", n, "delta"),
                 moved + word, "label", colour),
            text(field_of("metrics", n, "target"), value(metric, "target"),
                 "label", MUTED),
        ],
        Box(x, y, inner.right - x, inner.bottom - y),
        GAP // 4,
    )  # fmt: skip
    if spark:
        line = Box(inner.x, box.bottom - _SPARK - GAP, inner.w, _SPARK)
        p.line(f"{where.name} spark", points(spark, min(spark), max(spark), line),
               colour, 1.5)  # fmt: skip


def trend(slide: Any, p: Painter) -> None:
    """Each series as a line over the points of ``x``, the focal one (or the only one) in the
    accent, with its name and last value at its end; the target as a dashed line; the event as
    a line down the plot; the first and the last point of ``x`` under it. When the end labels
    do not fit, a legend row above the plot names the lines instead."""
    rest = heading(p, slide)
    series = value(slide, "series")
    target = value(slide, "target")
    every = [v for line in series for v in line.values]
    every += [] if target is None else [target.value]
    hi = max(every)
    lo = 0 if value(slide, "zero") is not False and min(every) >= 0 else min(every)
    # The plot keeps a row above it, for the legend or the target's label near its top.
    top = rest.y + _LABEL + GAP
    height = rest.h - 2 * _LABEL - 2 * GAP
    gutter = rest.w // 4
    plot = Box(rest.x, top, rest.w - gutter - GAP, height)
    lasts = [points(line.values, lo, hi, plot)[-1][1] for line in series]
    ends = _ends(slide, p, lasts, Box(plot.right + GAP, top, gutter, height))
    if ends is None:
        plot = Box(rest.x, top, rest.w, height)
        legend = Box(rest.x, rest.y, rest.w, _LABEL)
        for n, (line, box) in enumerate(zip(series, columns(legend, 6)), 1):
            colour = _colour(line, len(series))
            p.stack(
                [text(field_of("series", n, "name"), line.name, "label", colour)],
                box,
                0,
            )
    else:
        for item, box in ends:
            p.text(item, box)
    xs = slide.x
    p.rule("Axis", Box(plot.x, plot.bottom, plot.w, 0), "--track")
    if target is not None:
        _, y = points([target.value, target.value], lo, hi, plot)[0]
        p.rule("Target", Box(plot.x, y, plot.w, 0), MUTED, dash=True)
        said = _number(slide, target.value)
        if value(target, "label"):
            said = f"{target.label} · {said}"
        p.stack([text(Field("Target label", "target.label"), said, "label", MUTED,
                      "right")], Box(plot.x, y - _LABEL, plot.w, _LABEL), 0)  # fmt: skip
    event = value(slide, "event")
    if event is not None:
        x, _ = points([0] * len(xs), 0, 1, plot)[xs.index(event.at)]
        p.rule("Event", Box(x, plot.y, 0, plot.h), "--track", dash=True)
        what = value(event, "label")
        said = f"{event.at} · {what}" if what else event.at
        room = plot.w // 4
        # The words sit right of the line, or left of it near the plot's right edge.
        left = (
            x + GAP // 2 if x + GAP // 2 + room <= plot.right else x - GAP // 2 - room
        )
        p.stack([text(Field("Event label", "event.label"), said, "label", TEXT,
                      "left" if left > x else "right")],
                Box(left, plot.y, room, _LABEL), 0)  # fmt: skip
    for n, line in enumerate(series, 1):
        drawn = points(line.values, lo, hi, plot)
        p.line(field_of("series", n).name, drawn, _colour(line, len(series)), 3)
    foot = Box(plot.x, plot.bottom + GAP, plot.w, _LABEL)
    half = foot.w // 2
    p.stack([text(field_of("x", 1), xs[0], "label", MUTED)],
            Box(foot.x, foot.y, half, foot.h), 0)  # fmt: skip
    p.stack([text(field_of("x", len(xs)), xs[-1], "label", MUTED, "right")],
            Box(foot.x + half, foot.y, foot.w - half, foot.h), 0)  # fmt: skip


def _ends(
    slide: Any, p: Painter, lasts: list[int], gutter: Box
) -> list[tuple[Text, Box]] | None:
    """Each line's end label in ``gutter``, one label high and centred on the y of its last
    point (``lasts``), moved apart so none overlap; ``None`` when they do not all fit: a
    centre outside the gutter's height, a name past ``END_NAME_MAX`` or a text too big for
    its box, measured before anything is placed so the labels never add a fit finding."""
    series = value(slide, "series")
    if not names_fit([line.name for line in series]):
        return None
    centres = spread(lasts, _LABEL, gutter.y, gutter.bottom)
    if centres is None:
        return None
    placed: list[tuple[Text, Box]] = []
    for n, (line, centre) in enumerate(zip(series, centres, strict=True), 1):
        colour = "--accent-text" if _colour(line, len(series)) == "--accent" else MUTED
        said = end_label(line.name, _number(slide, line.values[-1]))
        item = Text(field_of("series", n, "name"), said, "label", colour)
        box = Box(gutter.x, round(centre) - _LABEL // 2, gutter.w, _LABEL)
        if not p.fits(item, box):
            return None
        placed.append((item, box))
    return placed


def _colour(line: Any, count: int) -> str:
    return "--accent" if value(line, "focal") or count == 1 else MUTED


def _number(slide: Any, number: float) -> str:
    return shown_number(
        number,
        value(slide, "decimals"),
        value(slide, "prefix"),
        value(slide, "suffix"),
    )
