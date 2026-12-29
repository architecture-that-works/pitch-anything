"""The words inside a shape, through python-pptx: how a drawing's text is set (``Ink``) and how
a text block read from the page is (``Block``). Both share one frame: no inset, wrapped at the
box, anchored at its top and never auto-fitted, so PowerPoint never shrinks a text."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Emu, Pt

from src.deck.emphasis import Span

Align = Literal["left", "center", "right"]
_ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}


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
    ``caps`` shows it in capitals and keeps the text as written."""

    text: str
    font: str
    size: float
    bold: bool
    colour: str
    spacing: float = 0
    caps: bool = False


@dataclass(frozen=True)
class Block:
    """One paragraph of runs, its lines exactly ``line_height`` points apart."""

    runs: tuple[InkRun, ...]
    align: Align
    line_height: float


def rgb(colour: str) -> RGBColor:
    return RGBColor.from_string(colour.lstrip("#").upper())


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
    """The block's paragraph, one native run per run."""
    paragraph = _emptied_frame(shape).paragraphs[0]
    paragraph.alignment = _ALIGN[block.align]
    paragraph.line_spacing = Pt(block.line_height)
    for run in block.runs:
        _add_run(paragraph, run)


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
    font.color.rgb = rgb(ink.colour)
    # python-pptx has no property for these two; spc is in hundredths of a point.
    properties = run._r.get_or_add_rPr()
    if ink.spacing:
        properties.set("spc", str(round(ink.spacing * 100)))
    if ink.caps:
        properties.set("cap", "all")
    return run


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
