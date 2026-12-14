"""The drawings of the layouts that set a visual beside the words: split (a code block or one
number), demo (the poster), cycle (a ring of steps) and journey (the talk's stations)."""

import math
from typing import Any

from src.powerpoint.canvas import Box
from src.powerpoint.drawings.frame import (
    CONTENT,
    GAP,
    KICKER,
    MUTED,
    TEXT,
    TITLE,
    card,
    columns,
    field_text,
    heading,
    inset,
    text,
    value,
)
from src.powerpoint.paint import Field, Painter, Text, field_of

_NODE = 1_188_720  # a cycle step's diameter, 1.3 in


def _halves(box: Box, wide_first: bool) -> tuple[Box, Box]:
    """``box`` split into a wider (three fifths) and a narrower column."""
    wide = (box.w - GAP) * 3 // 5
    narrow = box.w - GAP - wide
    if wide_first:
        return Box(box.x, box.y, wide, box.h), Box(
            box.right - narrow, box.y, narrow, box.h
        )
    return Box(box.x, box.y, narrow, box.h), Box(box.right - wide, box.y, wide, box.h)


def split(slide: Any, p: Painter) -> None:
    """The message and its bullets in one column, the visual in the other (left with
    ``flip``)."""
    message, visual = columns(CONTENT, 2, GAP * 2)
    if value(slide, "flip"):
        message, visual = visual, message
    rest = heading(p, slide, message)
    bullets = [
        text(field_of("bullets", n), bullet, "body", TEXT)
        for n, bullet in enumerate(value(slide, "bullets") or [], 1)
    ]
    p.stack(bullets, rest, GAP // 2)
    shown = value(slide, "visual")
    if shown is None:
        return
    if shown.kind == "image":
        _image(shown, visual, p)
        return
    p.shape(field_of("visual").name, visual, "--inset", "--card-border", "rounded")
    if shown.kind == "code":
        items = [
            _sub(shown, "code", "code", TEXT),
            _sub(shown, "caption", "label", MUTED),
        ]
    else:
        number = f"{shown.value or ''}{shown.suffix or ''}"
        items = [
            text(field_of("visual", sub="value"), number, "number", KICKER),
            _sub(shown, "label", "body", MUTED),
        ]
    p.stack(items, inset(visual), GAP // 2)


def _image(shown: Any, box: Box, p: Painter) -> None:
    """The picture, as a picture when the deck supplies a raster one and otherwise as a
    frame in its place, with its caption under it."""
    below = box.h // 6
    frame = Box(box.x, box.y, box.w, box.h - below - GAP)
    name = field_of("visual", sub="src").name
    picture = p.pictures.get(value(shown, "src"))
    if picture is None:
        p.shape(name, frame, "--surface", "--track", "rounded")
    else:
        p.canvas.picture(name, picture, frame)
    caption = Box(box.x, frame.bottom + GAP, box.w, below)
    p.stack([_sub(shown, "caption", "label", MUTED)], caption, 0)


def _sub(visual: Any, key: str, role: str, colour: str) -> Text | None:
    return text(field_of("visual", sub=key), value(visual, key), role, colour)


def demo(slide: Any, p: Painter) -> None:
    """The poster, as a picture when the deck supplies a raster one and otherwise as a frame
    in its place, with the clip's length and location under it; what to watch beside it."""
    rest = heading(p, slide)
    frame, side = _halves(rest, wide_first=True)
    below = frame.h // 5
    poster = Box(frame.x, frame.y, frame.w, frame.h - below - GAP)
    name = field_of("poster").name
    picture = p.pictures.get(value(slide, "poster"))
    if picture is None:
        p.shape(name, poster, "--surface", "--track", "rounded")
    else:
        p.canvas.picture(name, picture, poster)
    p.stack(
        [
            field_text(slide, "duration", "label", KICKER),
            field_text(slide, "clip_location", "label", MUTED),
        ],
        Box(frame.x, poster.bottom + GAP, frame.w, below),
        GAP // 4,
    )
    points = [
        item
        for n, point in enumerate(value(slide, "points") or [], 1)
        for item in (
            text(
                field_of("points", n, "label"), value(point, "label"), "heading", KICKER
            ),
            text(field_of("points", n, "line"), value(point, "line"), "body", TEXT),
        )
    ]
    p.stack(points, side, GAP // 2)


def cycle(slide: Any, p: Painter) -> None:
    """The heading and every step's detail in order beside a ring of the steps' names,
    the first at the top, round clockwise, the centre word in the middle."""
    words, ring = _halves(CONTENT, wide_first=False)
    rest = heading(p, slide, words)
    nodes = value(slide, "nodes")
    details = [
        text(field_of("nodes", n, "detail"), value(node, "detail"), "body", TEXT)
        for n, node in enumerate(nodes, 1)
    ]
    p.stack(details, rest, GAP)
    cx, cy = ring.x + ring.w // 2, ring.y + ring.h // 2
    radius = min(ring.w, ring.h) // 2 - _NODE // 2
    for n, node in enumerate(nodes, 1):
        angle = 2 * math.pi * (n - 1) / len(nodes) - math.pi / 2
        x = cx + round(radius * math.cos(angle)) - _NODE // 2
        y = cy + round(radius * math.sin(angle)) - _NODE // 2
        circle = Box(x, y, _NODE, _NODE)
        p.shape(field_of("nodes", n).name, circle, "--card", "--accent", "oval")
        name = text(
            field_of("nodes", n, "name"), value(node, "name"), "label", TITLE, "center"
        )
        middle = Box(
            circle.x + GAP // 2, circle.y + _NODE // 3, _NODE - GAP, _NODE * 2 // 3
        )
        p.stack([name], middle, 0)
    centre = Box(cx - _NODE, cy - _NODE // 4, 2 * _NODE, _NODE // 2)
    p.stack([field_text(slide, "center", "heading", KICKER, "center")], centre, 0)


def journey(slide: Any, p: Painter) -> None:
    """A card per station of the deck's journey, in order, with its line; mirrored, the
    stations in reverse, each with its lesson."""
    rest = heading(p, slide)
    if p.meta.journey is None:
        return
    stations = list(enumerate(p.meta.journey.stations, 1))
    mirror = bool(value(slide, "mirror"))
    lessons = value(slide, "lessons") or {}
    if mirror:
        stations.reverse()
    boxes = columns(rest, len(stations))
    for (n, station), box in zip(stations, boxes):
        where = f"journey.stations[{n}]"
        name = Field(f"Station {n} name", f"{where}.name")
        if mirror:
            line = Field(f"Station {n} lesson", f"lessons.{station.name}")
            words, colour = lessons.get(station.name), TEXT
        else:
            line, words, colour = (
                Field(f"Station {n} line", f"{where}.line"),
                station.line,
                MUTED,
            )
        card(
            p,
            Field(f"Station {n}", where),
            box,
            [
                text(name, station.name, "heading", TITLE),
                text(line, words, "body", colour),
            ],
        )
