"""The PowerPoint file a deck is drawn into, through python-pptx: a 16:9 presentation, one slide
per deck slide, and native text boxes, shapes and pictures placed in EMU. Every value it writes
(colour, font, size) is handed to it; it names none of its own. It never turns on autofit, so
PowerPoint never shrinks a text; a text is placed only once it is measured to fit."""

import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from pptx import Presentation
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.parts.image import Image
from pptx.shapes.autoshape import Shape
from pptx.shapes.connector import Connector
from pptx.slide import Slide
from pptx.util import Emu, Pt

from src.deck.emphasis import Span
from src.powerpoint.shape_format import (
    Fill,
    Line,
    Step,
    Stop,
    evenly_spaced,
    set_fill,
    set_line,
    set_path,
)
from src.powerpoint.text_frame import Block, Ink, rgb, set_block, set_text
from src.styles.contract import Gradient

# 16:9 at 13.333 by 7.5 inches, PowerPoint's own widescreen size.
SLIDE_WIDTH = 12_192_000
SLIDE_HEIGHT = 6_858_000
_TITLE_ONLY = 5  # the default template's "Title Only" slide layout
_SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "rounded": MSO_SHAPE.ROUNDED_RECTANGLE,
    "oval": MSO_SHAPE.OVAL,
    "up": MSO_SHAPE.UP_ARROW,
    "down": MSO_SHAPE.DOWN_ARROW,
    "right": MSO_SHAPE.RIGHT_ARROW,
}
Kind = Literal["rect", "rounded", "oval", "up", "down", "right"]
Head = Literal["forward", "back"]


@dataclass(frozen=True)
class Box:
    """A place on the slide, in EMU, turned ``rotation`` degrees clockwise about its centre."""

    x: int
    y: int
    w: int
    h: int
    rotation: float = 0

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def right(self) -> int:
        return self.x + self.w


@dataclass(frozen=True)
class Crop:
    """The share of a picture's width or height cut off at each edge."""

    left: float = 0
    top: float = 0
    right: float = 0
    bottom: float = 0


@dataclass(frozen=True)
class Raster:
    """A raster picture: the shape's name, its alternative text, the bytes, and how much of it
    is cut off and shows through."""

    name: str
    alt: str
    data: bytes
    crop: Crop
    opacity: float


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
        _, held = self._slide.part.get_or_add_image_part(io.BytesIO(data))
        # python-pptx writes no picture fill: its default background, the fill replaced.
        properties = self._slide.background._cSld.get_or_add_bgPr()
        fill = parse_xml(
            f'<a:blipFill {nsdecls("a", "r")} rotWithShape="1"><a:blip r:embed="{held}"/>'
            "<a:stretch><a:fillRect/></a:stretch></a:blipFill>"
        )
        properties.replace(properties[0], fill)

    def title(self, spans: Sequence[Span], box: Box, ink: Ink) -> None:
        """The slide's title placeholder, named ``Title``, holding ``spans``."""
        placeholder = self._slide.shapes.title
        if placeholder is None:
            return
        placeholder.name = "Title"
        _place(placeholder, box)
        set_text(placeholder, spans, ink, None)

    def no_title(self) -> None:
        """The title placeholder removed, for a slide without a title: no empty prompt."""
        placeholder = self._slide.shapes.title
        if placeholder is not None:
            element = placeholder.element
            element.getparent().remove(element)

    def text(
        self, name: str, spans: Sequence[Span], box: Box, ink: Ink, link: str | None
    ) -> None:
        """A text box named ``name`` holding ``spans``; with ``link`` the text is a hyperlink
        to it."""
        shape = self._slide.shapes.add_textbox(
            Emu(box.x), Emu(box.y), Emu(box.w), Emu(box.h)
        )
        shape.name = name
        set_text(shape, spans, ink, link)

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

    def shape(
        self, name: str, box: Box, kind: Kind, fill: str | None, line: str | None
    ) -> Shape:
        """A native shape named ``name``, filled with ``fill`` and outlined in ``line``; either
        left out (None) is not painted."""
        form = Form(
            kind,
            None if fill is None else Fill((Stop(fill, 0),)),
            None if line is None else Line(1, line),
        )
        return self.form(name, box, form)

    def form(self, name: str, box: Box, form: Form) -> Shape:
        """A native shape named ``name``, drawn as ``form``."""
        shape = self._slide.shapes.add_shape(
            _SHAPES[form.kind], Emu(box.x), Emu(box.y), Emu(box.w), Emu(box.h)
        )
        shape.name = name
        shape.rotation = box.rotation
        shape.shadow.inherit = False
        if form.radius:
            shape.adjustments[0] = min(0.5, form.radius / max(1, min(box.w, box.h)))
        set_fill(shape.fill, form.fill)
        set_line(shape, form.line)
        return shape

    def path(self, name: str, box: Box, steps: Sequence[Step], form: Form) -> None:
        """A freeform named ``name`` through ``steps``, in EMU on the slide, whose box is
        ``box``: curves are native curve segments, editable point by point."""
        set_path(self.form(name, box, form), steps)

    def dashed(self, name: str, box: Box, line: str) -> None:
        """An unfilled shape named ``name``, outlined in a dashed ``line``: a zone."""
        outline = self.shape(name, box, "rounded", None, line)
        outline.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        outline.line.width = Pt(1.5)

    def rule(
        self,
        name: str,
        box: Box,
        colour: str,
        arrow: Head | None = None,
        dash: bool = False,
    ) -> None:
        """A straight line named ``name`` from the box's top left to its bottom right, ending
        in an arrowhead there with ``arrow`` ``forward``; ``back`` runs it the other way, so
        the head is at the top left. Dashed with ``dash``."""
        x1, y1, x2, y2 = box.x, box.y, box.right, box.bottom
        if arrow == "back":
            x1, y1, x2, y2 = x2, y2, x1, y1
        look = Line(2 if arrow else 1.5, colour, style="dashed" if dash else "solid")
        line = self.segment(name, (x1, y1), (x2, y2), look)
        if arrow:
            ln = line.line._get_or_add_ln()  # pyright: ignore[reportPrivateUsage]
            ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))

    def segment(
        self, name: str, start: tuple[int, int], end: tuple[int, int], line: Line
    ) -> Connector:
        """A straight native line named ``name`` between two points, in EMU."""
        connector = self._slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, *(Emu(v) for v in (*start, *end))
        )
        connector.name = name
        set_line(connector, line)
        return connector

    def polyline(
        self, name: str, points: Sequence[tuple[int, int]], colour: str, width: float
    ) -> None:
        """An open freeform line named ``name`` through ``points`` (EMU), ``width`` points
        wide and unfilled: a chart's line, still editable point by point."""
        builder = self._slide.shapes.build_freeform(*points[0], scale=1.0)
        builder.add_line_segments(points[1:], close=False)
        line = cast(Shape, builder.convert_to_shape())
        line.name = name
        line.shadow.inherit = False
        line.fill.background()
        line.line.color.rgb = rgb(colour)
        line.line.width = Pt(width)

    def picture(self, name: str, data: bytes, box: Box) -> None:
        """The raster picture ``data`` named ``name``, as large as fits the box unstretched,
        centred in it."""
        picture = self._slide.shapes.add_picture(
            io.BytesIO(data), Emu(box.x), Emu(box.y), width=Emu(box.w)
        )
        picture.name = name
        scale = min(1.0, box.h / picture.height)
        picture.width, picture.height = (
            Emu(round(picture.width * scale)),
            Emu(round(picture.height * scale)),
        )
        picture.left = Emu(box.x + (box.w - picture.width) // 2)
        picture.top = Emu(box.y + (box.h - picture.height) // 2)

    def placed_picture(self, raster: Raster, box: Box) -> None:
        """A picture with its alternative text; what its crop leaves fills ``box`` exactly."""
        picture = self._slide.shapes.add_picture(
            io.BytesIO(raster.data), Emu(0), Emu(0)
        )
        picture.name = raster.name
        _place(picture, box)
        picture.rotation = box.rotation
        crop = raster.crop
        picture.crop_left, picture.crop_top = crop.left, crop.top
        picture.crop_right, picture.crop_bottom = crop.right, crop.bottom
        element: Any = picture.element
        element.nvPicPr.cNvPr.set("descr", raster.alt)
        if raster.opacity < 1:
            amount = str(round(100_000 * raster.opacity))
            blip = element.blipFill.find(qn("a:blip"))
            blip.append(blip.makeelement(qn("a:alphaModFix"), {"amt": amount}))

    def notes(self, text: str) -> None:
        """The slide's speaker notes."""
        frame = self._slide.notes_slide.notes_text_frame
        if frame is not None:
            frame.text = text


def is_picture(data: bytes) -> bool:
    """Whether ``data`` is a raster picture a slide can hold."""
    try:
        Image.from_blob(data).ext  # noqa: B018 - decoding the header is the check
    except OSError, SyntaxError, ValueError:
        return False
    return True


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


def _place(shape: Shape | object, box: Box) -> None:
    shape.left, shape.top = Emu(box.x), Emu(box.y)  # type: ignore[attr-defined]
    shape.width, shape.height = Emu(box.w), Emu(box.h)  # type: ignore[attr-defined]
