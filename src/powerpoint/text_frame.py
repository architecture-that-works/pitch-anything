"""The words inside a shape, through python-pptx: how a drawing's text is set (``Ink``) and how
a text block read from the page is (``Block``). Both share one frame: no inset, wrapped at the
box, anchored at its top and never auto-fitted, so PowerPoint never shrinks a text."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from src.deck.emphasis import Span

Align = Literal["left", "center", "right"]
_ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
# The Office extension that lets a link keep its run's colour instead of the theme's.
_LINK_COLOUR_URI = "{A12FA001-AC4F-418D-AE19-62706E023703}"
_LINK_COLOUR_NS = "http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor"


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


@dataclass(frozen=True)
class InkRun:
    """One run of a block: its text and how it is set, size and letter spacing in points.
    ``caps`` shows it in capitals and keeps the text as written; a line feed in the text is a
    line break; ``link`` makes it a hyperlink in the run's own colour; ``gap`` is the points
    of room after its last character, on top of the letter spacing."""

    text: str
    font: str
    size: float
    bold: bool
    colour: str
    spacing: float = 0
    caps: bool = False
    italic: bool = False
    opacity: float = 1
    link: str | None = None
    gap: float = 0


@dataclass(frozen=True)
class Block:
    """One paragraph of runs, its lines exactly ``line_height`` points apart."""

    runs: tuple[InkRun, ...]
    align: Align
    line_height: float


def rgb(colour: str) -> RGBColor:
    return RGBColor.from_string(colour.lstrip("#").upper())


def add_child(parent: Any, tag: str, **attributes: str) -> Any:
    """A new last child of an XML element, for what python-pptx has no property for."""
    child = parent.makeelement(qn(tag), attributes)
    parent.append(child)
    return child


def set_colour(native: Any, colour: str, opacity: float) -> None:
    """Set a python-pptx colour, which has no property for transparency."""
    native.rgb = rgb(colour)
    if opacity < 1:
        add_child(native._color._xClr, "a:alpha", val=str(round(opacity * 100_000)))


def set_text(shape: object, spans: Sequence[Span], ink: Ink, link: str | None) -> None:
    """Every paragraph of the spans (one per line) in ``ink``; one run per span, an accent one
    in the ink's accent colour, a strong one bold."""
    frame = _emptied_frame(shape)
    for n, line in enumerate(_lines(spans)):
        paragraph = frame.paragraphs[0] if n == 0 else frame.add_paragraph()
        paragraph.alignment = _ALIGN[ink.align]
        paragraph.line_spacing = 1.0
        for span in line or [Span("", "plain")]:
            colour = ink.accent if span.kind == "accent" and ink.accent else ink.colour
            bold = ink.bold or span.kind == "strong"
            run = _add_run(
                paragraph, InkRun(span.text, ink.font, ink.size, bold, colour)
            )
            if link is not None:
                run.hyperlink.address = link


def set_block(shape: object, block: Block) -> None:
    """The block's paragraph, one native run per run, and one more for the last character
    before a gap."""
    paragraph = _emptied_frame(shape).paragraphs[0]
    paragraph.alignment = _ALIGN[block.align]
    paragraph.line_spacing = Pt(block.line_height)
    for run in block.runs:
        *ended, last = run.text.split("\n")
        for part in ended:
            _add_part(paragraph, replace(run, text=part))
            paragraph.add_line_break()
        if run.gap:
            _add_part(paragraph, replace(run, text=last[:-1]))
            spacing = run.spacing + run.gap
            _add_part(paragraph, replace(run, text=last[-1:], spacing=spacing))
        else:
            _add_part(paragraph, replace(run, text=last))


def _add_part(paragraph: Any, run: InkRun) -> None:
    """A part of a run without a line feed as a native run; none when it is empty."""
    if run.text:
        native = _add_run(paragraph, run)
        if run.link is not None:
            _link(native, run.link)


def _emptied_frame(shape: Any) -> Any:
    """The shape's text frame, empty and set up as every text here is."""
    frame = shape.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = frame.margin_right = Emu(0)
    frame.margin_top = frame.margin_bottom = Emu(0)
    frame.text = ""
    return frame


def _add_run(paragraph: Any, ink: InkRun) -> Any:
    run = paragraph.add_run()
    run.text = ink.text
    font = run.font
    font.name = ink.font
    font.size = Pt(ink.size)
    font.bold = ink.bold
    if ink.italic:
        font.italic = True
    set_colour(font.color, ink.colour, ink.opacity)
    # python-pptx has no property for these two; spc is in hundredths of a point.
    properties = run._r.get_or_add_rPr()
    if ink.spacing:
        properties.set("spc", str(round(ink.spacing * 100)))
    if ink.caps:
        properties.set("cap", "all")
    return run


def _link(run: Any, address: str) -> None:
    run.hyperlink.address = address
    click = run._r.rPr.find(qn("a:hlinkClick"))
    extension = add_child(add_child(click, "a:extLst"), "a:ext", uri=_LINK_COLOUR_URI)
    tag = f"{{{_LINK_COLOUR_NS}}}hlinkClr"
    names = {"ahyp": _LINK_COLOUR_NS}
    extension.append(extension.makeelement(tag, {"val": "tx"}, names))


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
