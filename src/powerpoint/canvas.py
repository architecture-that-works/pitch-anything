"""The PowerPoint file a deck is drawn into, through python-pptx: a 16:9 presentation, one slide
per deck slide, and native text boxes, shapes and pictures placed in EMU. Every value it writes
(colour, font, size) is handed to it; it names none of its own. It never turns on autofit, so
PowerPoint never shrinks a text."""

import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.shapes.autoshape import Shape
from pptx.shapes.connector import Connector
from pptx.slide import Slide
from pptx.util import Emu

from src.powerpoint.picture_format import Raster, set_background_picture, set_raster
from src.powerpoint.shape_format import (
    Fill,
    Line,
    Step,
    evenly_spaced,
    set_fill,
    set_line,
    set_path,
)
from src.powerpoint.text_frame import Block, set_block
from src.styles.contract import Gradient

# 16:9 at 13.333 by 7.5 inches, PowerPoint's own widescreen size.
SLIDE_WIDTH = 12_192_000
SLIDE_HEIGHT = 6_858_000
_TITLE_ONLY = 5  # the default template's "Title Only" slide layout
_SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "rounded": MSO_SHAPE.ROUNDED_RECTANGLE,
    "oval": MSO_SHAPE.OVAL,
}
Kind = Literal["rect", "rounded", "oval"]


@dataclass(frozen=True)
class Box:
    """A place on the slide, in EMU, turned ``rotation`` degrees clockwise about its centre."""

    x: int
    y: int
    w: int
    h: int
    rotation: float = 0


@dataclass(frozen=True)
class Form:
    """How a shape read from the page is drawn; ``radius`` rounds a ``rounded`` one, in EMU."""

    kind: Kind
    fill: Fill | None
    line: Line | None
    radius: int = 0


class Canvas:
    """One slide of the file."""

    def __init__(self, slide: Slide) -> None:
        self._slide = slide

    def background(self, gradient: Gradient) -> None:
        """The slide's background: one colour, or a linear gradient of every stop."""
        set_fill(self._slide.background.fill, evenly_spaced(gradient))

    def background_picture(self, data: bytes) -> None:
        """The slide's background: the raster picture ``data``, stretched over the slide. It is
        no shape on it."""
        set_background_picture(self._slide, data)

    def no_title(self) -> None:
        """The title placeholder removed, for a slide without a title: no empty prompt."""
        placeholder = self._slide.shapes.title
        if placeholder is not None:
            element = placeholder.element
            element.getparent().remove(element)

    def block(self, name: str | None, block: Block, box: Box) -> None:
        """A text block read from the page, in a text box named ``name``; None is the slide's
        title, in its placeholder and over what is drawn before it."""
        if name is not None:
            shape: Any = self._slide.shapes.add_textbox(
                Emu(box.x), Emu(box.y), Emu(box.w), Emu(box.h)
            )
        else:
            shape = self._slide.shapes.title
            if shape is None:
                return
            _place(shape, box)
            shape.element.getparent().append(shape.element)
        shape.rotation = box.rotation
        shape.name = name or "Title"
        set_block(shape, block)

    def form(self, name: str, box: Box, form: Form) -> Shape:
        """A native shape named ``name``, drawn as ``form``."""
        shape = self._slide.shapes.add_shape(
            _SHAPES[form.kind], Emu(box.x), Emu(box.y), Emu(box.w), Emu(box.h)
        )
        shape.name = name
        shape.rotation = box.rotation
        _no_shadow(shape)
        if form.radius:
            shape.adjustments[0] = min(0.5, form.radius / max(1, min(box.w, box.h)))
        set_fill(shape.fill, form.fill)
        set_line(shape, form.line)
        return shape

    def path(self, name: str, box: Box, steps: Sequence[Step], form: Form) -> None:
        """A freeform named ``name`` through ``steps``, in EMU on the slide, whose box is
        ``box``: curves are native curve segments, editable point by point."""
        set_path(self.form(name, box, form), steps)

    def segment(
        self, name: str, start: tuple[int, int], end: tuple[int, int], line: Line
    ) -> Connector:
        """A straight native line named ``name`` between two points, in EMU, without the
        theme's shadow."""
        connector = self._slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, *(Emu(v) for v in (*start, *end))
        )
        connector.name = name
        _no_shadow(connector)
        set_line(connector, line)
        return connector

    def placed_picture(self, raster: Raster, box: Box) -> None:
        """A picture with its alternative text; what its crop leaves fills ``box`` exactly."""
        picture = self._slide.shapes.add_picture(
            io.BytesIO(raster.data), Emu(0), Emu(0)
        )
        picture.name = raster.name
        _place(picture, box)
        picture.rotation = box.rotation
        set_raster(picture, raster)

    def notes(self, text: str) -> None:
        """The slide's speaker notes."""
        frame = self._slide.notes_slide.notes_text_frame
        if frame is not None:
            frame.text = text


class Document:
    """The presentation being drawn: empty and 16:9 at first, a slide added per deck slide."""

    def __init__(self) -> None:
        self._presentation = Presentation()
        self._presentation.slide_width = Emu(SLIDE_WIDTH)
        self._presentation.slide_height = Emu(SLIDE_HEIGHT)

    def add_slide(self) -> Canvas:
        layout = self._presentation.slide_layouts[_TITLE_ONLY]
        return Canvas(self._presentation.slides.add_slide(layout))

    def to_bytes(self) -> bytes:
        out = io.BytesIO()
        self._presentation.save(out)
        return out.getvalue()


def _no_shadow(shape: Shape | Connector) -> None:
    """No theme shadow on ``shape``: an empty effect list, and no effect referenced by its
    style, because LibreOffice draws the referenced shadow despite the list."""
    shape.shadow.inherit = False
    for reference in shape.element.xpath("./p:style/a:effectRef"):
        reference.set("idx", "0")


def _place(shape: Shape | object, box: Box) -> None:
    shape.left, shape.top = Emu(box.x), Emu(box.y)  # type: ignore[attr-defined]
    shape.width, shape.height = Emu(box.w), Emu(box.h)  # type: ignore[attr-defined]
