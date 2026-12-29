"""What the rendered page looks like, slide by slide, as its reading script posts it
(src/html/page_reading.js): places and sizes in page pixels on a slide of 1600×900. It comes from
outside this process, so ``parse_reading`` takes it apart strictly. Pure."""

import base64
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

from src.deck.structure import Deck
from src.powerpoint.canvas import Crop, is_picture
from src.powerpoint.text_frame import Align
from src.styles.contract import MARK_SLOTS, Gradient

WIDTH, HEIGHT = 1600, 900


@dataclass(frozen=True)
class Place:
    """Where an item is on its slide."""

    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class FilledBox:
    place: Place
    fill: str


@dataclass(frozen=True)
class Run:
    """A run of text as the deck writes it; ``caps`` when the page shows it in capitals."""

    text: str
    font: str
    size: float
    bold: bool
    colour: str
    spacing: float
    caps: bool


@dataclass(frozen=True)
class TextBlock:
    """One paragraph; ``title`` when the layout marks it as the slide's title."""

    place: Place
    align: Align
    line_height: float
    title: bool
    runs: tuple[Run, ...]


@dataclass(frozen=True)
class ShownPicture:
    """A picture of the deck by the ``field`` that names it: the place of the part seen, and
    what the page cuts off the whole. ``png`` is the whole as the browser made it, or None when
    the page shows the file as it is stored. Not ``decoded``: no picture to the browser."""

    field: str
    place: Place
    crop: Crop
    opacity: float
    png: bytes | None
    decoded: bool = True


@dataclass(frozen=True)
class ShownMark:
    """A brand pack's mark in its ``slot``; ``png`` is None when the browser cannot decode it."""

    slot: str
    place: Place
    opacity: float
    png: bytes | None


@dataclass(frozen=True)
class SlideReading:
    """What a layout draws on one slide. A background of one colour has a single stop;
    ``backdrop`` is a PNG of it with the layers the page paints over it, None without any."""

    background: Gradient
    boxes: tuple[FilledBox, ...]
    texts: tuple[TextBlock, ...]
    marks: tuple[ShownMark, ...] = ()
    pictures: tuple[ShownPicture, ...] = ()
    backdrop: bytes | None = None


@dataclass(frozen=True)
class PageReading:
    slides: tuple[SlideReading, ...]


class PageReadError(Exception):
    """The page could not be read; the message is one line for the user."""


# A checked deck and the name of its style, read from its rendered page; or PageReadError.
PageReader = Callable[[Deck, str], PageReading]

_COLOUR = re.compile(r"#[0-9a-f]{6}")
# The least and most a number may be: past them it is no slide, and PowerPoint has limits too.
_ANYWHERE = (-100_000, 100_000)
_SIZE = (0, 100_000)
_TYPE = (2, 2_000)
_SPACING = (-1_000, 1_000)
_SHARE = (0, 1)
_PNG = b"\x89PNG\r\n\x1a\n"


def parse_reading(raw: bytes, slides: int) -> PageReading:
    """The reading in ``raw`` of a deck of ``slides`` slides; PageReadError naming the first
    thing wrong with it."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as err:
        raise malformed("it is not JSON") from err
    page = _keys(data, "the page", {"width", "height", "images", "slides"})
    if (page["width"], page["height"]) != (WIDTH, HEIGHT):
        raise malformed(f"it was not read at {WIDTH}×{HEIGHT}")
    read = _list(page["slides"], "slides")
    if len(read) != slides:
        raise malformed(f"it has {len(read)} of {slides} slides")
    images = tuple(
        _png(item, f"image {n}")
        for n, item in enumerate(_list(page["images"], "images"))
    )
    return PageReading(
        tuple(_slide(item, f"slide {n}", images) for n, item in enumerate(read, 1))
    )


def malformed(problem: str) -> PageReadError:
    """The refusal of a reading, naming its ``problem``."""
    return PageReadError(
        f"the page's reading cannot be used: {problem}; run this again, and report it if "
        "it happens twice"
    )


def _slide(data: Any, at: str, images: tuple[bytes, ...]) -> SlideReading:
    slide = _keys(
        data, at, {"background", "backdrop", "boxes", "marks", "pictures", "texts"}
    )
    background = _keys(slide["background"], f"{at} background", {"angle", "stops"})
    stops = _filled(background["stops"], f"{at} background stops")
    texts = tuple(
        _block(item, f"{at} text {n}")
        for n, item in enumerate(_list(slide["texts"], f"{at} texts"), 1)
    )
    if sum(block.title for block in texts) > 1:
        raise malformed(f"{at} has more than one title")
    return SlideReading(
        Gradient(
            tuple(_colour(stop, f"{at} background stop") for stop in stops),
            _number(background["angle"], f"{at} background angle", _ANYWHERE),
        ),
        tuple(
            _box(item, f"{at} box {n}")
            for n, item in enumerate(_list(slide["boxes"], f"{at} boxes"), 1)
        ),
        texts,
        tuple(
            _mark(item, f"{at} mark {n}", images)
            for n, item in enumerate(_list(slide["marks"], f"{at} marks"), 1)
        ),
        tuple(
            _picture(item, f"{at} picture {n}", images)
            for n, item in enumerate(_list(slide["pictures"], f"{at} pictures"), 1)
        ),
        _image(slide["backdrop"], f"{at} backdrop", images),
    )


_PLACE = {"x", "y", "w", "h"}


def _place(data: dict[str, Any], at: str) -> Place:
    return Place(
        _number(data["x"], f"{at} x", _ANYWHERE),
        _number(data["y"], f"{at} y", _ANYWHERE),
        _number(data["w"], f"{at} w", _SIZE),
        _number(data["h"], f"{at} h", _SIZE),
    )


def _box(data: Any, at: str) -> FilledBox:
    box = _keys(data, at, _PLACE | {"fill"})
    return FilledBox(_place(box, at), _colour(box["fill"], f"{at} fill"))


def _mark(data: Any, at: str, images: tuple[bytes, ...]) -> ShownMark:
    mark = _keys(data, at, _PLACE | {"slot", "opacity", "image"})
    if mark["slot"] not in MARK_SLOTS:
        raise malformed(f"{at} slot is not {', '.join(MARK_SLOTS)}")
    return ShownMark(
        mark["slot"],
        _place(mark, at),
        _number(mark["opacity"], f"{at} opacity", _SHARE),
        _image(mark["image"], f"{at} image", images),
    )


def _picture(data: Any, at: str, images: tuple[bytes, ...]) -> ShownPicture:
    keys = _PLACE | {"field", "crop", "opacity", "image", "decoded"}
    picture = _keys(data, at, keys)
    edges = _keys(picture["crop"], f"{at} crop", {"left", "top", "right", "bottom"})
    crop = Crop(**{k: _number(v, f"{at} crop {k}", _SHARE) for k, v in edges.items()})
    if crop.left + crop.right >= 1 or crop.top + crop.bottom >= 1:
        raise malformed(f"{at} crop leaves nothing")
    return ShownPicture(
        _words(picture["field"], f"{at} field"),
        _place(picture, at),
        crop,
        _number(picture["opacity"], f"{at} opacity", _SHARE),
        _image(picture["image"], f"{at} image", images),
        _flag(picture["decoded"], f"{at} decoded"),
    )


def _image(data: Any, at: str, images: tuple[bytes, ...]) -> bytes | None:
    """The one of ``images`` whose position ``data`` is, or None for no image."""
    if data is None:
        return None
    if isinstance(data, bool) or not isinstance(data, int):
        raise malformed(f"{at} is not a position")
    if not 0 <= data < len(images):
        raise malformed(f"{at} is not one of the {len(images)} images")
    return images[data]


def _png(data: Any, at: str) -> bytes:
    """A PNG written in base64."""
    try:
        png = base64.b64decode(_words(data, at), validate=True)
    except ValueError as err:
        raise malformed(f"{at} is not base64") from err
    if not png.startswith(_PNG) or not is_picture(png):
        raise malformed(f"{at} is not a PNG")
    return png


def _block(data: Any, at: str) -> TextBlock:
    block = _keys(data, at, _PLACE | {"align", "line_height", "title", "runs"})
    if block["align"] not in ("left", "center", "right"):
        raise malformed(f"{at} align is not left, center or right")
    return TextBlock(
        _place(block, at),
        cast(Align, block["align"]),
        _number(block["line_height"], f"{at} line_height", _TYPE),
        _flag(block["title"], f"{at} title"),
        tuple(
            _run(item, f"{at} run {n}")
            for n, item in enumerate(_filled(block["runs"], f"{at} runs"), 1)
        ),
    )


def _run(data: Any, at: str) -> Run:
    keys = {"text", "font", "size", "bold", "colour", "spacing", "caps"}
    run = _keys(data, at, keys)
    return Run(
        _words(run["text"], f"{at} text"),
        _words(run["font"], f"{at} font"),
        _number(run["size"], f"{at} size", _TYPE),
        _flag(run["bold"], f"{at} bold"),
        _colour(run["colour"], f"{at} colour"),
        _number(run["spacing"], f"{at} spacing", _SPACING),
        _flag(run["caps"], f"{at} caps"),
    )


def _keys(data: Any, at: str, keys: set[str]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise malformed(f"{at} is not a map")
    if data.keys() != keys:
        wrong = ", ".join(sorted(data.keys() ^ keys))
        raise malformed(f"{at} has missing or unknown keys ({wrong[:200]!r})")
    return data


def _list(data: Any, at: str) -> list[Any]:
    if not isinstance(data, list):
        raise malformed(f"{at} is not a list")
    return data


def _filled(data: Any, at: str) -> list[Any]:
    if not _list(data, at):
        raise malformed(f"{at} is empty")
    return data


def _number(data: Any, at: str, limits: tuple[float, float]) -> float:
    if isinstance(data, bool) or not isinstance(data, int | float):
        raise malformed(f"{at} is not a number")
    low, high = limits
    if not low <= data <= high:  # NaN and the infinities are in no range
        raise malformed(f"{at} is not between {low} and {high}")
    return float(data)


def _flag(data: Any, at: str) -> bool:
    if not isinstance(data, bool):
        raise malformed(f"{at} is not true or false")
    return data


def _words(data: Any, at: str) -> str:
    if not isinstance(data, str) or not data:
        raise malformed(f"{at} is not a text")
    return data


def _colour(data: Any, at: str) -> str:
    if not isinstance(data, str) or not _COLOUR.fullmatch(data):
        raise malformed(f"{at} is not a colour written #rrggbb")
    return data
