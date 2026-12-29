"""The general drawing: a page reading (src/powerpoint/reading.py) written as native PowerPoint
items at the places the page has them. It knows no layout, names no colour or font of its own
and decides nothing about the look: that was read. Pure."""

from collections.abc import Sequence

from src.powerpoint.canvas import SLIDE_WIDTH, Box, Document
from src.powerpoint.export import Drawn
from src.powerpoint.pictures import SlidePicture
from src.powerpoint.reading import HEIGHT, WIDTH, PageReading, Place, TextBlock
from src.powerpoint.text_frame import Block, InkRun

_EMU = SLIDE_WIDTH / WIDTH  # of a page pixel
_POINTS = _EMU / 12_700  # of a page pixel
_EDGE = 1  # a pixel of rounding is no finding
_QUOTED = 60  # characters of a text a finding quotes


def draw_reading(
    reading: PageReading,
    notes: Sequence[str | None],
    pictures: Sequence[Sequence[SlidePicture]],
) -> Drawn:
    """Every slide of ``reading`` with its speaker notes and its ``pictures`` (pictures.py): the
    background, a picture where the page paints backdrop layers, the filled boxes, the pictures,
    then each text block in one box, the marked title in the title placeholder. The bytes are
    None when any text lies outside its slide, one finding each."""
    document = Document()
    findings: list[str] = []
    slides = zip(reading.slides, notes, pictures, strict=True)
    for n, (slide, note, shown) in enumerate(slides, 1):
        canvas = document.add_slide()
        if slide.backdrop is None:
            canvas.background(slide.background)
        else:
            canvas.background_picture(slide.backdrop)
        for i, box in enumerate(slide.boxes, 1):
            canvas.shape(f"Box {i}", _emu(box.place), "rect", box.fill, None)
        for item in shown:
            canvas.placed_picture(item.raster, _emu(item.place))
        if not any(block.title for block in slide.texts):
            canvas.no_title()
        plain = 0
        for block in slide.texts:
            plain += not block.title
            name = None if block.title else f"Text {plain}"
            canvas.block(name, _native(block), _emu(block.place))
            if _outside(block.place):
                findings.append(
                    f'slide {n}: the text "{_quote(block)}" lies outside its slide; '
                    "shorten the slide's text"
                )
        if note:
            canvas.notes(note)
    return Drawn(None if findings else document.to_bytes(), findings)


def _emu(place: Place) -> Box:
    return Box(*(round(v * _EMU) for v in (place.x, place.y, place.w, place.h)))


def _native(block: TextBlock) -> Block:
    runs = tuple(
        InkRun(
            run.text,
            run.font,
            run.size * _POINTS,
            run.bold,
            run.colour,
            run.spacing * _POINTS,
            run.caps,
        )
        for run in block.runs
    )
    return Block(runs, block.align, block.line_height * _POINTS)


def _outside(place: Place) -> bool:
    return (
        min(place.x, place.y) < -_EDGE
        or place.x + place.w > WIDTH + _EDGE
        or place.y + place.h > HEIGHT + _EDGE
    )


def _quote(block: TextBlock) -> str:
    text = "".join(run.text for run in block.runs)
    return text if len(text) <= _QUOTED else f"{text[:_QUOTED].rstrip()}…"
