"""The general drawing: a page reading (src/powerpoint/reading_items.py) written as native
PowerPoint items at the places the page has them, each over the one before it. It knows no
layout, names no colour or font of its own and decides nothing about the look: that was read.
Pure."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from src.powerpoint.canvas import SLIDE_WIDTH, Box, Canvas, Document, Form
from src.powerpoint.export import Drawn
from src.powerpoint.picture_format import Raster
from src.powerpoint.reading_items import (
    HEIGHT,
    SIDES,
    WIDTH,
    MarkItem,
    PageReading,
    PathItem,
    PictureItem,
    Place,
    Run,
    ShapeItem,
    TextBlock,
)
from src.powerpoint.shape_format import Line, Step
from src.powerpoint.text_frame import Block, InkRun

_EMU = SLIDE_WIDTH / WIDTH  # of a page pixel
_POINTS = _EMU / 12_700  # of a page pixel
_EDGE = 1  # a pixel of rounding is no finding
_QUOTED = 60  # characters of a text a finding quotes


def draw_reading(
    reading: PageReading,
    notes: Sequence[str | None],
    pictures: Sequence[Mapping[str, Raster]],
) -> Drawn:
    """Every slide of ``reading`` with its speaker notes and, by item name, the ``pictures`` of
    its marks and deck pictures (pictures.py): the background, a picture where the page paints
    backdrop layers, then every item in the order read, the marked title in the title
    placeholder. The bytes are None when any text lies outside its slide, one finding each."""
    document = Document()
    findings: list[str] = []
    slides = zip(reading.slides, notes, pictures, strict=True)
    for n, (slide, note, shown) in enumerate(slides, 1):
        canvas = document.add_slide()
        if slide.backdrop is None:
            canvas.background(slide.background)
        else:
            canvas.background_picture(slide.backdrop)
        blocks = [item for item in slide.items if isinstance(item, TextBlock)]
        if not any(block.title for block in blocks):
            canvas.no_title()
        names = {item.name for item in slide.items}
        for item in slide.items:
            if isinstance(item, MarkItem | PictureItem):
                canvas.placed_picture(shown[item.name], _emu(item.place))
            else:
                _draw(canvas, item, names)
        findings += [
            f'slide {n}: the text "{_quote(block)}" lies outside its slide; '
            "shorten the slide's text"
            for block in blocks
            if _outside(block.place)
        ]
        if note:
            canvas.notes(note)
    return Drawn(None if findings else document.to_bytes(), findings)


def _draw(
    canvas: Canvas, item: TextBlock | ShapeItem | PathItem, names: set[str]
) -> None:
    """One native item; ``names`` are those the slide's items have."""
    if isinstance(item, TextBlock):
        canvas.block(None if item.title else item.name, _native(item), _emu(item.place))
    elif isinstance(item, ShapeItem):
        _draw_shape(canvas, item, names)
    else:
        _draw_path(canvas, item)


def _draw_shape(canvas: Canvas, shape: ShapeItem, names: set[str]) -> None:
    """A border alike on all sides is the shape's outline; else each painted side is a line of
    its own over the fill."""
    alike = len(set(shape.border)) == 1
    outline = shape.border[0] if alike else None
    if shape.fill or outline:
        # The page paints a border inside the box, PowerPoint centres it on the box's edge.
        half = outline.width / 2 if outline else 0
        radius = 0 if shape.oval else max(0, shape.radius - half)
        kind = "oval" if shape.oval else "rounded" if radius else "rect"
        form = Form(kind, shape.fill, _points(outline), round(radius * _EMU))
        canvas.form(shape.name, _emu(_inset(shape.place, half)), form)
    if alike:
        return
    for side, line in zip(SIDES, shape.border, strict=True):
        if line is not None:
            name = _unused(f"{shape.name} {side}", names)
            start, end = (
                _turned(point, shape.place)
                for point in _side(side, _inset(shape.place, line.width / 2), line)
            )
            canvas.segment(name, start, end, _native_line(line))


def _side(side: str, middle: Place, line: Line) -> tuple[tuple[float, float], ...]:
    """The ends of a border side, whose middle lies on the edge of ``middle``, as long as the
    whole side of the shape."""
    half = line.width / 2
    left, right = middle.x, middle.x + middle.w
    top, bottom = middle.y, middle.y + middle.h
    if side in ("top", "bottom"):
        y = top if side == "top" else bottom
        return (left - half, y), (right + half, y)
    x = left if side == "left" else right
    return (x, top - half), (x, bottom + half)


def _draw_path(canvas: Canvas, path: PathItem) -> None:
    """A straight line of one segment is a native line, anything else a native freeform."""
    straight = [step.command for step in path.steps] == ["move", "line"]
    if path.stroke and straight:
        start, end = (_turned(step.points[0], path.place) for step in path.steps)
        canvas.segment(path.name, start, end, _native_line(path.stroke))
        return
    steps = [
        Step(step.command, tuple((x * _EMU, y * _EMU) for x, y in step.points))
        for step in path.steps
    ]
    form = Form("rect", path.fill, _points(path.stroke))
    canvas.path(path.name, _emu(path.place), steps, form)


def _unused(name: str, names: set[str]) -> str:
    """``name``, numbered when an item of the slide has it already."""
    unused, n = name, 1
    while unused in names:
        n += 1
        unused = f"{name} {n}"
    return unused


def _inset(place: Place, by: float) -> Place:
    """``place`` smaller by ``by`` on every side, down to nothing."""
    x, y = min(by, place.w / 2), min(by, place.h / 2)
    return replace(
        place, x=place.x + x, y=place.y + y, w=place.w - 2 * x, h=place.h - 2 * y
    )


def _turned(point: tuple[float, float], place: Place) -> tuple[int, int]:
    """A point of ``place`` in EMU on the slide, turned with it about its centre."""
    angle = math.radians(place.rotation)
    middle_x, middle_y = place.x + place.w / 2, place.y + place.h / 2
    x, y = point[0] - middle_x, point[1] - middle_y
    return (
        round((middle_x + x * math.cos(angle) - y * math.sin(angle)) * _EMU),
        round((middle_y + x * math.sin(angle) + y * math.cos(angle)) * _EMU),
    )


def _emu(place: Place) -> Box:
    sizes = (round(v * _EMU) for v in (place.x, place.y, place.w, place.h))
    return Box(*sizes, rotation=place.rotation)


def _native_line(line: Line) -> Line:
    return replace(line, width=line.width * _POINTS)


def _points(line: Line | None) -> Line | None:
    return None if line is None else _native_line(line)


def _native(block: TextBlock) -> Block:
    runs = tuple(_native_run(run) for run in block.runs)
    return Block(runs, block.align, block.line_height * _POINTS)


def _native_run(run: Run) -> InkRun:
    return InkRun(
        run.text,
        run.font,
        run.size * _POINTS,
        run.bold,
        run.colour,
        run.spacing * _POINTS,
        run.caps,
        run.italic,
        run.opacity,
        run.link,
        run.gap * _POINTS,
    )


def _outside(place: Place) -> bool:
    """Whether the box, as it is turned, passes an edge of the slide."""
    angle = math.radians(place.rotation)
    cos, sin = abs(math.cos(angle)), abs(math.sin(angle))
    half_w = (place.w * cos + place.h * sin) / 2
    half_h = (place.w * sin + place.h * cos) / 2
    x, y = place.x + place.w / 2, place.y + place.h / 2
    return (
        min(x - half_w, y - half_h) < -_EDGE
        or x + half_w > WIDTH + _EDGE
        or y + half_h > HEIGHT + _EDGE
    )


def _quote(block: TextBlock) -> str:
    text = "".join(run.text for run in block.runs)
    text = " ".join(text.split())
    return text if len(text) <= _QUOTED else f"{text[:_QUOTED].rstrip()}…"
