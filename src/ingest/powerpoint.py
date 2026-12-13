"""Reading a PowerPoint file (.pptx) into plain data: each slide's text in reading order, its
pictures and speaker notes, what it holds that a deck cannot, and the theme's colours and fonts.
The file is untrusted: before python-pptx opens it, the zip's part count and uncompressed size
are capped and any part declaring a DTD or entity is refused; its XML is parsed without
resolving entities. Pure: bytes in, data out."""

import io
import re
import zipfile
import zlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.exc import PythonPptxError
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.group import GroupShape
from pptx.shapes.picture import Movie, Picture
from pptx.slide import Slide

# Caps on what an untrusted file may unpack to.
MAX_PARTS = 5_000
MAX_UNCOMPRESSED = 512 * 1024 * 1024
_DECLARATIONS = re.compile(rb"<!(?:DOCTYPE|ENTITY)")
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_SMARTART = "http://schemas.openxmlformats.org/drawingml/2006/diagram"

Kind = Literal["chart", "table", "group", "SmartArt", "media", "other"]
Role = Literal["title", "subtitle", "body", "unplaced"]
# What python-pptx and its XML parser raise on a malformed file or part.
# What reading a damaged zip member raises (bad CRC, corrupt or truncated stream, unknown
# compression method).
_DAMAGED = (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError)
_UNREADABLE = (PythonPptxError, KeyError, ValueError, SyntaxError, *_DAMAGED)
_TITLES = {PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE}
# Placeholders every slide of a master may carry; their text is reported, never placed.
_FURNITURE = {PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER}


class IngestError(Exception):
    """A file that cannot be imported; the message says why, without the file's name."""


@dataclass(frozen=True)
class Image:
    """One picture's bytes, unchanged, and the extension its type gives."""

    data: bytes
    ext: str


@dataclass(frozen=True)
class Unplaced:
    """A shape a deck cannot hold: its name, kind, the text it carries and the pictures
    inside it. ``furniture`` marks a date, footer or slide number."""

    name: str
    kind: Kind
    text: tuple[str, ...] = ()
    images: tuple[Image, ...] = ()
    furniture: bool = False


@dataclass(frozen=True)
class Block:
    """One text frame's paragraphs, in order, and the role its shape plays."""

    role: Role
    paragraphs: tuple[str, ...]


@dataclass(frozen=True)
class SourceSlide:
    """A slide's content in reading order: text blocks, loose pictures (each with its shape
    name), shapes a deck cannot hold, and the speaker notes ('' when none)."""

    blocks: tuple[Block, ...] = ()
    pictures: tuple[tuple[str, Image], ...] = ()
    unplaced: tuple[Unplaced, ...] = ()
    notes: str = ""


@dataclass(frozen=True)
class Theme:
    """The theme's colour scheme (slot name to hex value) and its major and minor Latin
    fonts."""

    colours: dict[str, str] = field(default_factory=dict)
    major: str = ""
    minor: str = ""


@dataclass(frozen=True)
class SourceDeck:
    title: str
    slides: tuple[SourceSlide, ...]
    theme: Theme


def read_pptx(data: bytes) -> SourceDeck:
    """The content of a .pptx; IngestError when it is not one, is over a cap or declares a
    DTD or entity."""
    _guard(data)
    try:
        prs = Presentation(io.BytesIO(data))
    except _UNREADABLE as err:
        raise IngestError("not a PowerPoint file") from err
    try:
        return SourceDeck(
            title=prs.core_properties.title or "",
            slides=tuple(_slide(s) for s in prs.slides),
            theme=_theme(prs.slide_masters[0].part.part_related_by(RT.THEME).blob)
            if len(prs.slide_masters)
            else Theme(),
        )
    except _UNREADABLE as err:
        reason = next(iter(str(err).splitlines()), type(err).__name__)
        raise IngestError(f"has a part that cannot be read ({reason})") from err


def _guard(data: bytes) -> None:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as err:
        raise IngestError("not a PowerPoint file (not a zip archive)") from err
    with archive:
        infos = archive.infolist()
        size = sum(i.file_size for i in infos)
        if len(infos) > MAX_PARTS or size > MAX_UNCOMPRESSED:
            raise IngestError(
                f"too large ({len(infos)} parts, {size} bytes unpacked; "
                f"at most {MAX_PARTS} parts and {MAX_UNCOMPRESSED} bytes)"
            )
        for info in infos:
            if not info.filename.endswith((".xml", ".rels")):
                continue
            try:
                part = archive.read(info)
            except _DAMAGED as err:
                raise IngestError("not a PowerPoint file (damaged archive)") from err
            if _DECLARATIONS.search(part):
                raise IngestError(f"declares a DTD or entity in {info.filename}")


def paragraphs(frame: Any) -> tuple[str, ...]:
    """A text frame's non-empty paragraphs as written, whitespace within each collapsed."""
    lines = (" ".join(p.text.split()) for p in frame.paragraphs)
    return tuple(line for line in lines if line)


def _order(shape: BaseShape) -> tuple[int, int, int, int]:
    """Placeholders first (title, subtitle, then by index), then shapes top to bottom, left
    to right."""
    if shape.is_placeholder:
        ph = shape.placeholder_format
        rank = (
            0 if ph.type in _TITLES else 1 if ph.type == PP_PLACEHOLDER.SUBTITLE else 2
        )
        return (0, rank, ph.idx, 0)
    return (1, shape.top or 0, shape.left or 0, 0)


def _slide(slide: Slide) -> SourceSlide:
    blocks: list[Block] = []
    pictures: list[tuple[str, Image]] = []
    unplaced: list[Unplaced] = []
    for shape in sorted(slide.shapes, key=_order):
        if isinstance(shape, Picture):
            if (image := _image(shape)) is None:
                unplaced.append(Unplaced(shape.name, "other"))
            else:
                pictures.append((shape.name, image))
        elif (kind := _kind(shape)) is not None:
            item = Unplaced(shape.name, kind, _carried(shape), tuple(_nested(shape)))
            unplaced.append(item)
            if item.text:
                blocks.append(Block("unplaced", item.text))
        elif shape.has_text_frame and (text := paragraphs(shape.text_frame)):  # type: ignore[attr-defined]
            role = _role(shape)
            if role == "furniture":
                unplaced.append(Unplaced(shape.name, "other", text, furniture=True))
            else:
                blocks.append(Block(role, text))
    frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
    notes = "\n".join(paragraphs(frame)) if frame is not None else ""
    return SourceSlide(tuple(blocks), tuple(pictures), tuple(unplaced), notes)


def _role(shape: BaseShape) -> Role | Literal["furniture"]:
    if not shape.is_placeholder:
        return "body"
    kind = shape.placeholder_format.type
    if kind in _FURNITURE:
        return "furniture"
    return (
        "title"
        if kind in _TITLES
        else "subtitle"
        if kind == PP_PLACEHOLDER.SUBTITLE
        else "body"
    )


def _kind(shape: BaseShape) -> Kind | None:
    """The kind of a shape a deck cannot hold; None for a text frame or an empty shape."""
    if isinstance(shape, GroupShape):
        return "group"
    if isinstance(shape, Movie):
        return "media"
    if isinstance(shape, GraphicFrame):
        if shape.has_chart:
            return "chart"
        if shape.has_table:
            return "table"
        return "SmartArt" if shape._element.graphicData_uri == _SMARTART else "other"
    return None


def _carried(shape: BaseShape) -> tuple[str, ...]:
    """The text a shape a deck cannot hold carries, in reading order."""
    if isinstance(shape, GroupShape):
        return tuple(
            line for inner in sorted(shape.shapes, key=_order) for line in _text(inner)
        )
    if isinstance(shape, GraphicFrame) and shape.has_chart:
        plot = shape.chart
        return paragraphs(plot.chart_title.text_frame) if plot.has_title else ()
    if isinstance(shape, GraphicFrame) and shape.has_table:
        cells = (c for row in shape.table.rows for c in row.cells)
        return tuple(line for c in cells for line in paragraphs(c.text_frame))
    return ()


def _text(shape: BaseShape) -> tuple[str, ...]:
    if isinstance(shape, GroupShape | GraphicFrame):
        return _carried(shape)
    return paragraphs(shape.text_frame) if shape.has_text_frame else ()  # type: ignore[attr-defined]


def _nested(shape: BaseShape) -> Iterator[Image]:
    """The pictures inside a group, in reading order."""
    if isinstance(shape, GroupShape):
        for inner in sorted(shape.shapes, key=_order):
            if isinstance(inner, Picture) and (image := _image(inner)) is not None:
                yield image
            yield from _nested(inner)


def _image(shape: Picture) -> Image | None:
    """The picture's bytes and the extension of the part that holds them, as stored (never
    re-identified, so any format is kept); None for a picture linked to a file outside."""
    rid = shape._element.blip_rId
    if rid is None:
        return None
    part = shape.part.related_part(rid)
    ext = part.partname.ext.lower()
    return Image(part.blob, ext if re.fullmatch(r"[a-z0-9]{1,5}", ext) else "bin")


def _theme(blob: bytes) -> Theme:
    """The colour scheme and the Latin major and minor fonts of a theme part."""
    root = parse_xml(blob)
    scheme = root.find(f"{_A}themeElements/{_A}clrScheme")
    colours = {
        slot.tag.removeprefix(_A): f"#{value}"
        for slot in _children(scheme)
        if (value := _colour(slot))
    }
    fonts = root.find(f"{_A}themeElements/{_A}fontScheme")
    return Theme(colours, _font(fonts, "majorFont"), _font(fonts, "minorFont"))


def _children(element: Any) -> Iterable[Any]:
    return [] if element is None else list(element)


def _colour(slot: Any) -> str:
    for value in slot:
        if value.tag == f"{_A}srgbClr":
            return value.get("val", "")
        if value.tag == f"{_A}sysClr":
            return value.get("lastClr", "")
    return ""


def _font(scheme: Any, which: str) -> str:
    latin = None if scheme is None else scheme.find(f"{_A}{which}/{_A}latin")
    return "" if latin is None else latin.get("typeface", "")
