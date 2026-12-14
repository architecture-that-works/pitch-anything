"""Importing a PowerPoint file into a deck: read it (src/ingest/powerpoint.py), place each slide
on its closest layout (src/ingest/placing.py), check the deck strictly, then write ``deck.yaml``
and one file per picture into the target folder. Every read and write goes through the file
protocols (src/files.py); nothing is written unless the whole deck passes."""

from pathlib import Path

import yaml

from src.deck.check import check_deck
from src.deck.layouts import load_layouts, models
from src.files import Reader, Writer
from src.ingest.placing import place, shape_of
from src.ingest.powerpoint import Image, IngestError, SourceSlide, read_pptx
from src.ingest.report import ImportReport, NotPlaced, SlideReport

DECK_FILE = "deck.yaml"


class WriteError(Exception):
    """The target folder could not be written; the message names it and says why."""


def import_pptx(
    source: Reader, path: Path, files: Writer, target: Path
) -> ImportReport:
    """Import the .pptx at ``path`` into ``target``. OSError when it cannot be read,
    IngestError when it cannot be imported (nothing is written), WriteError when the target
    cannot be written or already holds a file of a picture's name (then nothing is written);
    a picture never replaces an existing file."""
    deck = read_pptx(source.read_bytes(path))
    pictures: dict[str, bytes] = {}
    slides: list[dict[str, object]] = []
    reports: list[SlideReport] = []
    for number, slide in enumerate(deck.slides, 1):
        names = _picture_names(number, slide)
        pictures |= names
        loose = list(names)[: len(slide.pictures)]
        shape = shape_of(
            slide, number == 1, number == len(deck.slides), next(iter(loose), None)
        )
        lines = [line for block in slide.blocks for line in block.paragraphs]
        placed, fallback = place(shape, lines, number)
        if slide.notes:
            placed[0]["notes"] = slide.notes
        slides += placed
        shown = any("visual" in s for s in placed)
        reports.append(
            SlideReport(
                number,
                shape.title or next(iter(lines), ""),
                str(placed[0]["pattern"]),
                fallback,
                len(placed),
                _not_placed(slide, loose[1:] if shown else loose, list(names)),
            )
        )
    first = next((s.get("title") for s in slides[:1]), None)
    data = {"meta": {"title": deck.title or first or path.stem}, "slides": slides}
    findings = check_deck(data, models(load_layouts(source)))
    if findings:
        raise IngestError(f"cannot be placed: {findings[0].message}")
    taken = next((target / n for n in pictures if source.exists(target / n)), None)
    if taken is not None:
        raise WriteError(f"{taken}: already exists; nothing written")
    try:
        for name, blob in pictures.items():
            files.create_bytes(target / name, blob)
        files.write_text(
            target / DECK_FILE,
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        )
    except OSError as err:
        raise WriteError(f"{target}: cannot be written ({err.strerror})") from err
    return ImportReport(tuple(reports), deck.theme)


def _picture_names(number: int, slide: SourceSlide) -> dict[str, bytes]:
    """Each picture of the slide under its own name: loose pictures in reading order, then
    those inside shapes a deck cannot hold. Never a name from the file itself."""
    images: list[Image] = [image for _, image in slide.pictures]
    images += [image for item in slide.unplaced for image in item.images]
    return {
        f"slide{number:02d}-{k}.{image.ext}": image.data
        for k, image in enumerate(images, 1)
    }


def _not_placed(
    slide: SourceSlide, unshown: list[str], names: list[str]
) -> tuple[NotPlaced, ...]:
    """The loose pictures not shown, then the shapes a deck cannot hold, with their files."""
    loose = {
        name: shape for (shape, _), name in zip(slide.pictures, names, strict=False)
    }
    items = [NotPlaced(loose[name], "picture", files=(name,)) for name in unshown]
    nested = iter(names[len(slide.pictures) :])
    for item in slide.unplaced:
        files = tuple(next(nested) for _ in item.images)
        items.append(NotPlaced(item.name, item.kind, item.text, files))
    return tuple(items)
