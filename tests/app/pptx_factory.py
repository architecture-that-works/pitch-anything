"""Invented PowerPoint files for the import tests (ADR-009): built with python-pptx from its own
default template, with a theme of invented colours and fonts written into the theme part. No
binary deck is committed; every name, line and number here is made up."""

import io
import re
import struct
import zipfile
import zlib
from collections.abc import Callable, Sequence
from typing import Any

from PIL import Image as PILImage
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.presentation import Presentation as Deck
from pptx.slide import Slide
from pptx.util import Inches

# The default template's layouts, by the name PowerPoint gives them.
TITLE_SLIDE, TITLE_AND_CONTENT, TWO_CONTENT, TITLE_ONLY, PICTURE_WITH_CAPTION = (
    0,
    1,
    3,
    5,
    8,
)

COLOURS = {
    "dk1": "1A1B2C",
    "lt1": "FDFCFA",
    "dk2": "203040",
    "lt2": "E8E4DA",
    "accent1": "0F7B6C",
    "accent2": "C2410C",
    "accent3": "6D28D9",
    "accent4": "B45309",
    "accent5": "0369A1",
    "accent6": "4D7C0F",
    "hlink": "1D4ED8",
    "folHlink": "7E22CE",
}
MAJOR_FONT, MINOR_FONT = "Invented Display", "Invented Text"
_THEME = "ppt/theme/theme1.xml"


def png(width: int = 2, height: int = 1) -> bytes:
    """A tiny valid PNG, made in code."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = b"".join(b"\x00" + b"\x10\x80\xc0" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


PICTURE = png()

SlideMaker = Callable[[Deck], Slide]


def deck(*makers: SlideMaker, core_title: str = "") -> bytes:
    """A .pptx of one slide per maker, with the invented theme."""
    prs = Presentation()
    prs.core_properties.title = core_title
    for make in makers:
        make(prs)
    out = io.BytesIO()
    prs.save(out)
    return _with_theme(out.getvalue())


def _with_theme(data: bytes) -> bytes:
    """``data`` with the theme part's colour and font schemes replaced by the invented ones."""
    colours = "".join(
        f'<a:{slot}><a:srgbClr val="{value}"/></a:{slot}>'
        for slot, value in COLOURS.items()
    )
    fonts = (
        f'<a:majorFont><a:latin typeface="{MAJOR_FONT}"/><a:ea typeface=""/>'
        '<a:cs typeface=""/></a:majorFont>'
        f'<a:minorFont><a:latin typeface="{MINOR_FONT}"/><a:ea typeface=""/>'
        '<a:cs typeface=""/></a:minorFont>'
    )
    out = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as source,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for info in source.infolist():
            part = source.read(info)
            if info.filename == _THEME:
                text = part.decode("utf-8")
                text = re.sub(
                    r"(<a:clrScheme [^>]*>).*?(</a:clrScheme>)",
                    lambda m: m[1] + colours + m[2],
                    text,
                    flags=re.DOTALL,
                )
                text = re.sub(
                    r"(<a:fontScheme [^>]*>).*?(</a:fontScheme>)",
                    lambda m: m[1] + fonts + m[2],
                    text,
                    flags=re.DOTALL,
                )
                part = text.encode("utf-8")
            target.writestr(info, part)
    return out.getvalue()


def _fill(frame: Any, lines: Sequence[str]) -> None:
    frame.text = lines[0]
    for line in lines[1:]:
        frame.add_paragraph().text = line


def _notes(slide: Slide, notes: str) -> Slide:
    if notes:
        frame = slide.notes_slide.notes_text_frame
        assert frame is not None
        frame.text = notes
    return slide


def title_slide(title: str, *subtitle: str, notes: str = "") -> SlideMaker:
    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[TITLE_SLIDE])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        if subtitle:
            _fill(slide.placeholders[1].text_frame, subtitle)  # type: ignore[attr-defined]
        return _notes(slide, notes)

    return make


def bullets(title: str, *lines: str, notes: str = "") -> SlideMaker:
    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[TITLE_AND_CONTENT])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        _fill(slide.placeholders[1].text_frame, lines)  # type: ignore[attr-defined]
        return _notes(slide, notes)

    return make


def two_columns(title: str, left: Sequence[str], right: Sequence[str]) -> SlideMaker:
    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[TWO_CONTENT])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        _fill(slide.placeholders[1].text_frame, left)  # type: ignore[attr-defined]
        _fill(slide.placeholders[2].text_frame, right)  # type: ignore[attr-defined]
        return slide

    return make


def picture(title: str, caption: str, image: bytes = PICTURE) -> SlideMaker:
    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[PICTURE_WITH_CAPTION])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        slide.placeholders[1].insert_picture(io.BytesIO(image))  # type: ignore[attr-defined]
        slide.placeholders[2].text_frame.text = caption  # type: ignore[attr-defined]
        return slide

    return make


def chart(title: str, chart_title: str, *lines: str) -> SlideMaker:
    """A title, a body and a column chart with a title of its own."""

    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[TITLE_AND_CONTENT])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        _fill(slide.placeholders[1].text_frame, lines)  # type: ignore[attr-defined]
        data = CategoryChartData()
        data.categories = ["Week 1", "Week 2"]
        data.add_series("Visits", (3, 5))
        # python-pptx types add_chart as returning the chart; it returns its graphic frame.
        shapes: Any = slide.shapes
        frame = shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(5),
            Inches(4),
            Inches(4),
            Inches(3),
            data,
        )
        frame.name = "Visits chart"
        plot = frame.chart
        plot.has_title = True
        plot.chart_title.text_frame.text = chart_title
        return slide

    return make


def zipped(parts: dict[str, bytes]) -> bytes:
    """A hand-built zip of the given parts, for the hardening cases."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in parts.items():
            target.writestr(name, data)
    return out.getvalue()


def replaced(data: bytes, name: str, part: bytes) -> bytes:
    """The .pptx ``data`` with part ``name`` replaced by ``part``."""
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        parts = {info.filename: source.read(info) for info in source.infolist()}
    return zipped({**parts, name: part})


def damaged(data: bytes, name: str) -> bytes:
    """The .pptx ``data`` with part ``name`` stored uncompressed and its first byte flipped
    afterwards, so the archive still opens but that part fails its CRC check."""
    parts = parts_of(data)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for part_name, part in parts.items():
            kind = zipfile.ZIP_STORED if part_name == name else zipfile.ZIP_DEFLATED
            target.writestr(part_name, part, compress_type=kind)
    raw = bytearray(out.getvalue())
    with zipfile.ZipFile(io.BytesIO(bytes(raw))) as archive:
        info = archive.getinfo(name)
    start = info.header_offset + 30
    name_len, extra_len = struct.unpack("<HH", raw[start - 4 : start])
    raw[start + name_len + extra_len] ^= 0xFF
    return bytes(raw)


def crowded(title: str, cells: Sequence[str], label: str) -> SlideMaker:
    """A title, a two-cell table, two loose pictures and a group of a picture and a text box."""

    def make(prs: Deck) -> Slide:
        slide = prs.slides.add_slide(prs.slide_layouts[TITLE_ONLY])
        slide.shapes.title.text = title  # type: ignore[union-attr]
        table = slide.shapes.add_table(1, 2, Inches(1), Inches(2), Inches(4), Inches(1))
        table.name = "Lamp table"
        for cell, text in zip(table.table.rows[0].cells, cells, strict=True):
            cell.text = text
        for left in (1, 3):
            slide.shapes.add_picture(io.BytesIO(PICTURE), Inches(left), Inches(4))
        group = slide.shapes.add_group_shape()
        group.name = "Badge"
        group.shapes.add_picture(io.BytesIO(png(1, 1)), Inches(6), Inches(5))
        box = group.shapes.add_textbox(Inches(6), Inches(6), Inches(2), Inches(1))
        box.text_frame.text = label
        return slide

    return make


def webp(width: int = 2, height: int = 1) -> bytes:
    """A tiny valid WebP picture, made in code."""
    out = io.BytesIO()
    PILImage.new("RGB", (width, height), (16, 128, 192)).save(out, "WEBP")
    return out.getvalue()


def parts_of(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        return {info.filename: source.read(info) for info in source.infolist()}


def as_webp(data: bytes, image: bytes) -> bytes:
    """The .pptx ``data`` with its PNG pictures stored as the WebP ``image``, as PowerPoint 365
    keeps an inserted WebP photo (python-pptx itself cannot insert one)."""
    parts: dict[str, bytes] = {}
    for name, part in parts_of(data).items():
        if name.startswith("ppt/media/") and name.endswith(".png"):
            parts[name.removesuffix(".png") + ".webp"] = image
        elif name.endswith(".rels"):
            parts[name] = re.sub(rb"(media/image\d+)\.png", rb"\1.webp", part)
        elif name == "[Content_Types].xml":
            webp_type = b'<Default Extension="webp" ContentType="image/webp"/>'
            parts[name] = part.replace(b"<Default ", webp_type + b"<Default ", 1)
        else:
            parts[name] = part
    return zipped(parts)


def as_linked(data: bytes) -> bytes:
    """The .pptx ``data`` with its pictures linked to a file outside it ("Link to File")
    instead of embedded."""
    parts: dict[str, bytes] = {}
    for name, part in parts_of(data).items():
        if name.startswith("ppt/slides/slide"):
            part = part.replace(b"r:embed=", b"r:link=")
        elif name.startswith("ppt/slides/_rels/"):
            part = re.sub(
                rb'Target="\.\./media/image\d+\.png"',
                b'Target="file:///pictures/pier.png" TargetMode="External"',
                part,
            )
        parts[name] = part
    return zipped(parts)
