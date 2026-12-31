"""A checked deck written as an editable PowerPoint file from its rendered page (``export_page``,
ADR-003): refused where the page does not show a text whole, with one notice per slide whose
closed panels stay out of the file.

The rest is the drawing it replaced, each layout drawn a second time from the deck model
(``export``, ``draw_deck``, ``DRAWINGS``, ``drawings/``). No command calls it any more; it leaves
with the next issue of #174."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.deck.structure import Deck, DeckError
from src.files import Reader
from src.powerpoint.canvas import Document
from src.powerpoint.drawings import (
    beside,
    boards,
    charts,
    grids,
    items,
    layers,
    story,
    words,
)
from src.powerpoint.from_page import draw_reading
from src.powerpoint.look import Look, look_of
from src.powerpoint.paint import Painter
from src.powerpoint.picture_format import Raster, is_picture
from src.powerpoint.reading_items import PageReading, Problem
from src.styles.tokens import ResolvedTokens

Drawing = Callable[[Any, Painter], None]

# The PowerPoint drawing of each layout, by the layout's name.
DRAWINGS: dict[str, Drawing] = {
    "agenda": words.agenda,
    "bignum": story.bignum,
    "bricks": boards.bricks,
    "brief": words.brief,
    "canvas": grids.canvas,
    "cards": items.cards,
    "chapter": words.chapter,
    "checklist": boards.checklist,
    "closing": words.closing,
    "compare": items.compare,
    "cover": words.cover,
    "cycle": beside.cycle,
    "decision": story.decision,
    "demo": beside.demo,
    "execsummary": story.execsummary,
    "hook": story.hook,
    "issuetree": boards.issuetree,
    "journey": beside.journey,
    "layers": layers.layers,
    "objections": boards.objections,
    "options": grids.options,
    "pipeline": boards.pipeline,
    "profile": story.profile,
    "question": story.question,
    "quote": words.quote,
    "roadmap": grids.roadmap,
    "scorecard": charts.scorecard,
    "scr": boards.scr,
    "split": beside.split,
    "statement": words.statement,
    "stats": items.stats,
    "tabs": items.tabs,
    "terminal": grids.terminal,
    "timeline": items.timeline,
    "trend": charts.trend,
}
# The fields that name a picture beside the deck file, and the formats a slide can hold.
PICTURE_FIELDS = ("poster",)
_RASTER = (".png", ".jpg", ".jpeg", ".gif", ".bmp")
# How a finding says what the page found wrong with a text.
_UNFIT: dict[Problem, str] = {
    "outside its slide": "lies outside its slide",
    "cut off by its box": "is cut off by its box",
}


@dataclass(frozen=True)
class Drawn:
    """The file's bytes, or None when the deck cannot be drawn: one line per slide whose
    layout has no drawing, or else per fit finding. ``notices`` name what was drawn in place
    of a picture the file cannot hold, or count the closed panels it leaves out."""

    data: bytes | None
    findings: list[str]
    notices: list[str] = field(default_factory=list)

    def summary(self, out: Path, slides: int) -> str:
        """The line a successful export prints: the path, the slide count and the size."""
        size = len(self.data or b"")
        return f"wrote {out} ({slides} slide{'s' * (slides != 1)}, {size_text(size)})"


def export(files: Reader, deck_path: Path, deck: Deck, tokens: ResolvedTokens) -> Drawn:
    """The checked ``deck`` drawn in the style of ``tokens``: refused when a layout has no
    drawing, its pictures read beside ``deck_path``. DeckError when a poster or image is not a
    picture."""
    missing = undrawn(deck)
    if missing:
        return Drawn(None, missing)
    pictures, notices = read_pictures(files, deck_path, deck)
    drawn = draw_deck(deck, look_of(tokens), pictures)
    return Drawn(drawn.data, drawn.findings, notices)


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


def undrawn(deck: Deck) -> list[str]:
    """One line per slide whose layout has no PowerPoint drawing, naming the layouts that
    have one."""
    known = ", ".join(sorted(DRAWINGS))
    return [
        f"slide {n} ({slide.pattern}): layout '{slide.pattern}' has no PowerPoint "
        f"drawing; layouts with one: {known}"
        for n, slide in enumerate(deck.slides, 1)
        if slide.pattern not in DRAWINGS
    ]


def read_pictures(
    files: Reader, deck_path: Path, deck: Deck
) -> tuple[dict[str, bytes], list[str]]:
    """The raster pictures the deck's slides name, by the path as written, read beside the
    deck file; and one notice per picture a slide cannot hold (an SVG), drawn as a frame in
    its place. A file that is not a picture raises DeckError naming the slide and field; one
    that cannot be read was refused before (``Handed.check_media`` of the command)."""
    pictures: dict[str, bytes] = {}
    notices: list[str] = []
    for n, slide in enumerate(deck.slides, 1):
        for key, name in picture_names(slide):
            where = f"slide {n} ({slide.pattern})"
            if Path(name).suffix.lower() not in _RASTER:
                notices.append(
                    f"{where}: '{key}' {name} is not a raster picture; drawn as a frame"
                )
                continue
            data = files.read_bytes(deck_path.parent / name)
            if not is_picture(data):
                raise DeckError(
                    f"{deck_path.name}: {where}: '{key}' {name} is not a picture"
                )
            pictures[name] = data
    return pictures, notices


def picture_names(slide: Any) -> list[tuple[str, str]]:
    """The pictures a slide names beside the deck file, each with the field that names it:
    the ``PICTURE_FIELDS`` and the ``src`` of an image visual."""
    named = [(key, getattr(slide, key, None)) for key in PICTURE_FIELDS]
    visual = getattr(slide, "visual", None)
    if getattr(visual, "kind", None) == "image":
        named.append(("visual.src", getattr(visual, "src", None)))
    return [(key, name) for key, name in named if name is not None]


def draw_deck(deck: Deck, look: Look, pictures: Mapping[str, bytes]) -> Drawn:
    """Every slide of ``deck`` drawn in ``look``; call it once ``undrawn`` is empty. The
    bytes are None when any text does not fit its box."""
    document = Document()
    findings: list[str] = []
    for n, slide in enumerate(deck.slides, 1):
        canvas = document.add_slide()
        canvas.background(look.background)
        painter = Painter(canvas, look, deck.meta, pictures)
        DRAWINGS[slide.pattern](slide, painter)
        if slide.notes:
            canvas.notes(slide.notes)
        findings += [f.message(n, slide.pattern) for f in painter.findings]
    return Drawn(None if findings else document.to_bytes(), findings)


def size_text(size: int) -> str:
    """A file size as a person reads it: bytes, KB or MB."""
    if size < 1024:
        return f"{size} bytes"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / 1024 / 1024:.1f} MB"
