"""A checked deck written as an editable PowerPoint file from its rendered page (``export_page``,
ADR-003): refused where the page does not show a text whole, with one notice per slide whose
closed panels stay out of the file."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.deck.structure import Deck
from src.powerpoint.from_page import draw_reading
from src.powerpoint.picture_format import Raster
from src.powerpoint.reading_items import PageReading, Problem

# The fields that name a picture beside the deck file.
PICTURE_FIELDS = ("poster",)
# How a finding says what the page found wrong with a text.
_UNFIT: dict[Problem, str] = {
    "outside its slide": "lies outside its slide",
    "cut off by its box": "is cut off by its box",
}


@dataclass(frozen=True)
class Drawn:
    """The file's bytes, or None when the page does not show a text whole: one finding per such
    text. ``notices`` count the closed panels the file leaves out."""

    data: bytes | None
    findings: list[str]
    notices: list[str] = field(default_factory=list)

    def summary(self, out: Path, slides: int) -> str:
        """The line a successful export prints: the path, the slide count and the size."""
        size = len(self.data or b"")
        return f"wrote {out} ({slides} slide{'s' * (slides != 1)}, {size_text(size)})"


def export_page(
    deck: Deck, reading: PageReading, pictures: Sequence[Mapping[str, Raster]]
) -> Drawn:
    """The checked ``deck`` drawn from the ``reading`` of its page with each slide's
    ``pictures`` (pictures.py): refused when the page does not show a text whole, one finding
    each; one notice per slide with closed panels."""
    slides = [
        (f"slide {n} ({slide.pattern})", read)
        for n, (slide, read) in enumerate(
            zip(deck.slides, reading.slides, strict=True), 1
        )
    ]
    findings = [
        f'{where}: "{unfit.text}" {_UNFIT[unfit.problem]}'
        for where, read in slides
        for unfit in read.unfit_texts
    ]
    if findings:
        return Drawn(None, findings)
    notices = [
        f"{where}: {closed} closed panel{'s are' if closed != 1 else ' is'} not in the file"
        for where, read in slides
        if (closed := read.closed_panels)
    ]
    data = draw_reading(reading, [slide.notes for slide in deck.slides], pictures)
    return Drawn(data, [], notices)


def picture_names(slide: Any) -> list[tuple[str, str]]:
    """The pictures a slide names beside the deck file, each with the field that names it:
    the ``PICTURE_FIELDS`` and the ``src`` of an image visual."""
    named = [(key, getattr(slide, key, None)) for key in PICTURE_FIELDS]
    visual = getattr(slide, "visual", None)
    if getattr(visual, "kind", None) == "image":
        named.append(("visual.src", getattr(visual, "src", None)))
    return [(key, name) for key, name in named if name is not None]


def size_text(size: int) -> str:
    """A file size as a person reads it: bytes, KB or MB."""
    if size < 1024:
        return f"{size} bytes"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / 1024 / 1024:.1f} MB"
