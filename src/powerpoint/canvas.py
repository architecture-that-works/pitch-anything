"""The PowerPoint file a deck is drawn into, through python-pptx: a 16:9 presentation, one slide
per deck slide, and native text boxes, shapes and pictures placed in EMU. Every value it writes
(colour, font, size) is handed to it; it names none of its own. It never turns on autofit, so
PowerPoint never shrinks a text; a text is placed only once it is measured to fit."""

import copy
import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, cast

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.dml.fill import FillFormat
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.parts.image import Image
from pptx.shapes.autoshape import Shape
from pptx.slide import Slide
from pptx.util import Emu, Pt

from src.deck.emphasis import Span
from src.styles.contract import Gradient

# 16:9 at 13.333 by 7.5 inches, PowerPoint's own widescreen size.
SLIDE_WIDTH = 12_192_000
SLIDE_HEIGHT = 6_858_000
_TITLE_ONLY = 5  # the default template's "Title Only" slide layout
_ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
_SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "rounded": MSO_SHAPE.ROUNDED_RECTANGLE,
    "oval": MSO_SHAPE.OVAL,
    "up": MSO_SHAPE.UP_ARROW,
    "down": MSO_SHAPE.DOWN_ARROW,
    "right": MSO_SHAPE.RIGHT_ARROW,
}
Align = Literal["left", "center", "right"]
Kind = Literal["rect", "rounded", "oval", "up", "down", "right"]
Head = Literal["forward", "back"]


@dataclass(frozen=True)
class Box:
    """A place on the slide, in EMU."""

    x: int
    y: int
    w: int
    h: int

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def right(self) -> int:
        return self.x + self.w


@dataclass(frozen=True)
class Ink:
    """How a text is set: its font, size in points, weight, colour and alignment, and the
    colour of an accent span."""

    font: str
    size: float
    bold: bool
    colour: str
    align: Align = "left"
    accent: str | None = None


def _rgb(colour: str) -> RGBColor:
    return RGBColor.from_string(colour.lstrip("#").upper())


class Canvas:
    """One slide of the file."""

    def __init__(self, slide: Slide) -> None:
        self._slide = slide

    def background(self, gradient: Gradient) -> None:
        """The slide's background: one colour, or a linear gradient of every stop."""
        fill = self._slide.background.fill
        if len(set(gradient.stops)) == 1:
            fill.solid()
            fill.fore_color.rgb = _rgb(gradient.stops[0])
            return
        _gradient(fill, gradient)

    def title(self, spans: Sequence[Span], box: Box, ink: Ink) -> None:
        """The slide's title placeholder, named ``Title``, holding ``spans``."""
        placeholder = self._slide.shapes.title
        if placeholder is None:
            return
        placeholder.name = "Title"
        _place(placeholder, box)
        _set_text(placeholder, spans, ink, None)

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
        _set_text(shape, spans, ink, link)

    def shape(
        self, name: str, box: Box, kind: Kind, fill: str | None, line: str | None
    ) -> Shape:
        """A native shape named ``name``, filled with ``fill`` and outlined in ``line``; either
        left out (None) is not painted."""
        shape = self._slide.shapes.add_shape(
            _SHAPES[kind], Emu(box.x), Emu(box.y), Emu(box.w), Emu(box.h)
        )
        shape.name = name
        shape.shadow.inherit = False
        if fill is None:
            shape.fill.background()
        else:
            shape.fill.solid()
            shape.fill.fore_color.rgb = _rgb(fill)
        if line is None:
            shape.line.fill.background()
        else:
            shape.line.color.rgb = _rgb(line)
            shape.line.width = Pt(1)
        return shape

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
        line = self._slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Emu(x1), Emu(y1), Emu(x2), Emu(y2)
        )
        line.name = name
        line.line.color.rgb = _rgb(colour)
        line.line.width = Pt(2 if arrow else 1.5)
        if dash:
            line.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        if arrow:
            ln = line.line._get_or_add_ln()  # pyright: ignore[reportPrivateUsage]
            ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))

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
        line.line.color.rgb = _rgb(colour)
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

    def notes(self, text: str) -> None:
        """The slide's speaker notes."""
        frame = self._slide.notes_slide.notes_text_frame
        if frame is not None:
            frame.text = text


def is_picture(data: bytes) -> bool:
    """Whether ``data`` is a raster picture a slide can hold."""
    try:
        Image.from_blob(data).size  # noqa: B018 - decoding the header is the check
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


def _lines(spans: Sequence[Span]) -> list[list[Span]]:
    """The spans of each line: a span with a line break is split at it."""
    lines: list[list[Span]] = [[]]
    for span in spans:
        for n, part in enumerate(span.text.split("\n")):
            if n:
                lines.append([])
            if part:
                lines[-1].append(Span(part, span.kind))
    return lines


def _set_text(shape: object, spans: Sequence[Span], ink: Ink, link: str | None) -> None:
    """Every paragraph of the spans (one per line) in ``ink``, with no inset, wrapped at the
    box, anchored at its top and never auto-fitted; one run per span, an accent one in the
    ink's accent colour, a strong one bold."""
    frame = shape.text_frame  # type: ignore[attr-defined]
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = frame.margin_right = Emu(0)
    frame.margin_top = frame.margin_bottom = Emu(0)
    frame.text = ""
    for n, line in enumerate(_lines(spans)):
        paragraph = frame.paragraphs[0] if n == 0 else frame.add_paragraph()
        paragraph.alignment = _ALIGN[ink.align]
        paragraph.line_spacing = 1.0
        for span in line or [Span("", "plain")]:
            run = paragraph.add_run()
            run.text = span.text
            font = run.font
            font.name = ink.font
            font.size = Pt(ink.size)
            font.bold = ink.bold or span.kind == "strong"
            colour = ink.accent if span.kind == "accent" and ink.accent else ink.colour
            font.color.rgb = _rgb(colour)
            if link is not None:
                run.hyperlink.address = link


def _gradient(fill: FillFormat, gradient: Gradient) -> None:
    """A linear gradient fill of every stop, evenly spaced, at the CSS angle (0deg points up,
    90deg right), which OOXML measures clockwise from pointing right."""
    fill.gradient()
    gs_list = fill.gradient_stops._gsLst  # pyright: ignore[reportAttributeAccessIssue]
    template = gs_list[0]
    for gs in list(gs_list):
        gs_list.remove(gs)
    last = len(gradient.stops) - 1
    for n, colour in enumerate(gradient.stops):
        gs = copy.deepcopy(template)
        gs.set("pos", str(round(100000 * n / last)))
        gs_list.append(gs)
        fill.gradient_stops[n].color.rgb = _rgb(colour)
    clockwise = (gradient.angle - 90) % 360
    fill.gradient_angle = (360 - clockwise) % 360
