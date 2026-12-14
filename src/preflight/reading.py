"""What the preflight check needs from a .pptx, read through the PowerPoint import's reader
(src/ingest/powerpoint.py): its guarded opening and each slide's text by role are reused, and
this module adds what the import has no use for — the hidden flag, the footer label of the
slide's master, the pictures' alternative text, the typefaces named and the embedded media.
Pure: bytes in, data out; nothing is written."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.shapes.base import BaseShape
from pptx.shapes.group import GroupShape
from pptx.shapes.picture import Picture
from pptx.slide import Slide, SlideMaster

from src.deck.titles import word_count
from src.ingest.powerpoint import (
    UNREADABLE,
    SourceSlide,
    open_pptx,
    paragraphs,
    slide_content,
    theme_of,
    unreadable,
)
from src.ingest.theme import Theme

# Folders of a .pptx that hold embedded pictures, clips and objects.
_MEDIA = ("/ppt/media/", "/ppt/embeddings/")
_TYPEFACES = ".//a:latin/@typeface | .//a:ea/@typeface | .//a:cs/@typeface"


@dataclass(frozen=True)
class PictureInfo:
    """A picture's shape name and its alternative text ('' when none)."""

    name: str
    alt: str


@dataclass(frozen=True)
class SlideInfo:
    """One slide in presentation order (``number`` from 1): whether it is hidden, its title
    and subtitle (None when it has none), the words it shows, its master's footer label ('' when
    none) and its pictures."""

    number: int
    hidden: bool
    title: str | None
    subtitle: str | None
    words: int
    label: str
    pictures: tuple[PictureInfo, ...]


@dataclass(frozen=True)
class Presentation:
    """The slides, the embedded media (part name and size in bytes), every typeface named on
    a slide, layout or master (sorted, once each) and the theme."""

    slides: tuple[SlideInfo, ...]
    media: tuple[tuple[str, int], ...]
    fonts: tuple[str, ...]
    theme: Theme


def read_presentation(data: bytes) -> Presentation:
    """The facts of a .pptx; IngestError when it is not one or a part cannot be read."""
    prs = open_pptx(data)
    try:
        slides = tuple(_slide(n, s) for n, s in enumerate(prs.slides, 1))
        media = tuple(
            (str(part.partname).lstrip("/"), len(part.blob))
            for part in prs.part.package.iter_parts()
            if str(part.partname).startswith(_MEDIA)
        )
        return Presentation(slides, media, _fonts(prs.slides), theme_of(prs))
    except UNREADABLE as err:
        raise unreadable(err) from err


def _slide(number: int, slide: Slide) -> SlideInfo:
    content = slide_content(slide)
    words = sum(word_count(p) for b in content.blocks for p in b.paragraphs)
    return SlideInfo(
        number=number,
        hidden=slide._element.get("show") in ("0", "false"),
        title=_text(content, "title"),
        subtitle=_text(content, "subtitle"),
        words=words,
        label=_label(slide.slide_layout.slide_master),
        pictures=tuple(PictureInfo(p.name, _alt(p)) for p in _pictures(slide.shapes)),
    )


def _text(content: SourceSlide, role: str) -> str | None:
    lines = [p for b in content.blocks if b.role == role for p in b.paragraphs]
    return " ".join(lines) if lines else None


def _label(master: SlideMaster) -> str:
    """The text of the master's footer placeholder; '' when it has none."""
    for shape in master.placeholders:
        if shape.placeholder_format.type == PP_PLACEHOLDER.FOOTER:
            return " ".join(paragraphs(shape.text_frame))
    return ""


def _pictures(shapes: Any) -> Iterator[Picture]:
    """The pictures among ``shapes``, inside groups too, in document order."""
    for shape in shapes:
        if isinstance(shape, Picture):
            yield shape
        elif isinstance(shape, GroupShape):
            yield from _pictures(shape.shapes)


def _alt(shape: BaseShape) -> str:
    """The picture's alternative text: the description of its non-visual properties."""
    properties: Any = shape._element._nvXxPr.cNvPr  # pyright: ignore[reportAttributeAccessIssue]
    return " ".join((properties.get("descr") or "").split())


def _fonts(slides: Any) -> tuple[str, ...]:
    """Every typeface named on a slide, its layout or its master, once each, sorted."""
    parts: dict[int, Any] = {}
    for slide in slides:
        layout = slide.slide_layout
        for owner in (slide, layout, layout.slide_master):
            parts.setdefault(id(owner.part), owner._element)
    names = {str(n) for e in parts.values() for n in e.xpath(_TYPEFACES)}
    return tuple(sorted(name for name in names if name))
