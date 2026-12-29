"""The pictures of a slide drawn from its page (src/powerpoint/from_page.py): the brand pack's
marks and the deck's own pictures, the only slide content that is a picture (ADR-003). Decided
here are the bytes each is written with, its name and alternative text, and the refusal of one
the browser cannot decode. Pure but for the reads of the pictures, which go through the Reader."""

from dataclasses import dataclass
from pathlib import Path

from src.deck.emphasis import plain
from src.deck.structure import Deck, DeckError, SlideBase
from src.files import Reader
from src.powerpoint.canvas import Crop, Raster, is_picture
from src.powerpoint.export import picture_names
from src.powerpoint.paint import field_of
from src.powerpoint.reading import PageReading, Place, ShownMark, malformed

# What a mark slot shows, for a reader who cannot see it.
_KINDS = {"primary": "logo", "secondary": "second logo", "emblem": "emblem"}


@dataclass(frozen=True)
class SlidePicture:
    """A picture ready to be written, and its place on the page."""

    raster: Raster
    place: Place


def slide_pictures(
    files: Reader, deck_path: Path, deck: Deck, reading: PageReading, pack: str
) -> list[list[SlidePicture]]:
    """The pictures of each slide of ``reading``, its marks first, in the order drawn. A deck
    picture the page shows as it is stored keeps the bytes of its file beside ``deck_path``; any
    other is the browser's PNG. ``pack`` is the source of the style's family. DeckError when a
    picture cannot be read or decoded."""
    slides = []
    for n, (slide, read) in enumerate(zip(deck.slides, reading.slides, strict=True), 1):
        shown = [_mark(mark, pack) for mark in read.marks]
        paths = dict(picture_names(slide))
        for picture in read.pictures:
            name = paths.get(picture.field)
            if name is None:
                raise malformed(f"slide {n} names no picture '{picture.field}'")
            where = f"{deck_path.name}: slide {n} ({slide.pattern}): '{picture.field}'"
            data = picture.png
            if data is None and picture.decoded:
                try:
                    data = files.read_bytes(deck_path.parent / name)
                except OSError as err:
                    raise DeckError(f"{where} cannot be read ({err.strerror})") from err
            if data is None or not picture.decoded or not is_picture(data):
                raise DeckError(f"{where} {name} is not a picture")
            key, _, sub = picture.field.partition(".")
            label = field_of(key, sub=sub or None).name
            raster = Raster(
                label, _alt(slide, key), data, picture.crop, picture.opacity
            )
            shown.append(SlidePicture(raster, picture.place))
        slides.append(shown)
    return slides


def _mark(mark: ShownMark, pack: str) -> SlidePicture:
    if mark.png is None:
        raise DeckError(f"{pack}: marks.{mark.slot} is not a picture")
    alt = f"{pack} {_KINDS[mark.slot]}"
    raster = Raster(field_of(mark.slot).name, alt, mark.png, Crop(), mark.opacity)
    return SlidePicture(raster, mark.place)


def _alt(slide: SlideBase, key: str) -> str:
    """The caption beside the picture in the map field ``key``, else the slide's title."""
    caption = getattr(getattr(slide, key), "caption", None)
    return caption or plain(getattr(slide, "title", ""))
