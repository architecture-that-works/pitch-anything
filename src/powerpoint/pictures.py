"""The pictures of a slide drawn from its page (src/powerpoint/from_page.py): the brand pack's
marks and the deck's own pictures, the only slide content that is a picture (ADR-003). Decided
here are the bytes each is written with, its alternative text, and the refusal of one the
browser cannot decode. Pure, but for ``read_stored``, which reads files through the Reader."""

from collections.abc import Mapping
from pathlib import Path

from src.deck.emphasis import plain
from src.deck.structure import Deck, DeckError, SlideBase
from src.files import Reader
from src.powerpoint.export import picture_names
from src.powerpoint.picture_format import Crop, Raster, is_picture
from src.powerpoint.reading_fields import malformed
from src.powerpoint.reading_items import MarkItem, PageReading, PictureItem

# What a mark slot shows, for a reader who cannot see it.
_KINDS = {"primary": "logo", "secondary": "second logo", "emblem": "emblem"}


def read_stored(
    files: Reader, deck_path: Path, deck: Deck, reading: PageReading
) -> dict[str, bytes]:
    """The files of ``shown_as_stored``, beside ``deck_path``, by the path the deck gives;
    DeckError when one cannot be read."""
    stored = {}
    for name, where in shown_as_stored(deck_path.name, deck, reading):
        try:
            stored[name] = files.read_bytes(deck_path.parent / name)
        except OSError as err:
            raise DeckError(f"{where} cannot be read ({err.strerror})") from err
    return stored


def shown_as_stored(
    deck_name: str, deck: Deck, reading: PageReading
) -> list[tuple[str, str]]:
    """The deck pictures whose own file is written, as the page shows them as they are stored:
    each the path the deck gives and where the deck gives it."""
    return [
        (_path(n, slide, item), _where(deck_name, n, slide, item))
        for n, (slide, read) in enumerate(
            zip(deck.slides, reading.slides, strict=True), 1
        )
        for item in read.items
        if isinstance(item, PictureItem) and item.decoded and item.png is None
    ]


def slide_pictures(
    deck_name: str,
    deck: Deck,
    reading: PageReading,
    stored: Mapping[str, bytes],
    pack: str,
) -> list[dict[str, Raster]]:
    """The marks and deck pictures of each slide of ``reading``, by item name. A deck picture is
    the browser's PNG, or else its file in ``stored``. ``pack`` is the source of the style's
    family. DeckError when one is not a picture."""
    slides = []
    for n, (slide, read) in enumerate(zip(deck.slides, reading.slides, strict=True), 1):
        shown = {}
        for item in read.items:
            if isinstance(item, MarkItem):
                shown[item.name] = _mark(item, pack)
            elif isinstance(item, PictureItem):
                path = _path(n, slide, item)
                data = stored.get(path) if item.png is None else item.png
                if data is None or not item.decoded or not is_picture(data):
                    where = _where(deck_name, n, slide, item)
                    raise DeckError(f"{where} {path} is not a picture")
                alt = _alt(slide, item.field)
                shown[item.name] = Raster(item.name, alt, data, item.crop, item.opacity)
        slides.append(shown)
    return slides


def _path(n: int, slide: SlideBase, item: PictureItem) -> str:
    path = dict(picture_names(slide)).get(item.field)
    if path is None:
        raise malformed(f"slide {n} names no picture '{item.field}'")
    return path


def _where(deck_name: str, n: int, slide: SlideBase, item: PictureItem) -> str:
    return f"{deck_name}: slide {n} ({slide.pattern}): '{item.field}'"


def _mark(mark: MarkItem, pack: str) -> Raster:
    if mark.png is None:
        raise DeckError(f"{pack}: marks.{mark.slot} is not a picture")
    alt = f"{pack} {_KINDS[mark.slot]}"
    return Raster(mark.name, alt, mark.png, Crop(), mark.opacity)


def _alt(slide: SlideBase, field: str) -> str:
    """The caption beside the picture in its map field, else the slide's title."""
    caption = getattr(getattr(slide, field.partition(".")[0]), "caption", None)
    return caption or plain(getattr(slide, "title", ""))
