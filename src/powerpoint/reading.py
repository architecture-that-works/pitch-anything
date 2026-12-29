"""What the rendered page looks like, slide by slide, as its reading script posts it
(src/html/page_reading.js): places and sizes in page pixels on a slide of 1600×900. It comes from
outside this process, so ``parse_reading`` takes it apart strictly. Pure."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

from src.deck.structure import Deck
from src.powerpoint.text_frame import Align
from src.styles.contract import Gradient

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
class SlideReading:
    """What a layout draws on one slide. A background of one colour has a single stop."""

    background: Gradient
    boxes: tuple[FilledBox, ...]
    texts: tuple[TextBlock, ...]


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


def parse_reading(raw: bytes, slides: int) -> PageReading:
    """The reading in ``raw`` of a deck of ``slides`` slides; PageReadError naming the first
    thing wrong with it."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as err:
        raise _malformed("it is not JSON") from err
    # What the reading script posts when it fails (src/html/page_reading.js).
    match data:
        case {"error": str(reason)} if len(data) == 1:
            shown = " ".join(reason.split())[:200]
            raise _malformed(f"its script stopped with {shown!r}")
    page = _keys(data, "the page", {"width", "height", "slides"})
    if (page["width"], page["height"]) != (WIDTH, HEIGHT):
        raise _malformed(f"it was not read at {WIDTH}×{HEIGHT}")
    read = _list(page["slides"], "slides")
    if len(read) != slides:
        raise _malformed(f"it has {len(read)} of {slides} slides")
    return PageReading(
        tuple(_slide(item, f"slide {n}") for n, item in enumerate(read, 1))
    )


def _malformed(problem: str) -> PageReadError:
    return PageReadError(
        f"the page's reading cannot be used: {problem}; run this again, and report it if "
        "it happens twice"
    )


def _slide(data: Any, at: str) -> SlideReading:
    slide = _keys(data, at, {"background", "boxes", "texts"})
    background = _keys(slide["background"], f"{at} background", {"angle", "stops"})
    stops = _filled(background["stops"], f"{at} background stops")
    texts = tuple(
        _block(item, f"{at} text {n}")
        for n, item in enumerate(_list(slide["texts"], f"{at} texts"), 1)
    )
    if sum(block.title for block in texts) > 1:
        raise _malformed(f"{at} has more than one title")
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


def _block(data: Any, at: str) -> TextBlock:
    block = _keys(data, at, _PLACE | {"align", "line_height", "title", "runs"})
    if block["align"] not in ("left", "center", "right"):
        raise _malformed(f"{at} align is not left, center or right")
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
        raise _malformed(f"{at} is not a map")
    if data.keys() != keys:
        wrong = ", ".join(sorted(data.keys() ^ keys))
        raise _malformed(f"{at} has missing or unknown keys ({wrong[:200]!r})")
    return data


def _list(data: Any, at: str) -> list[Any]:
    if not isinstance(data, list):
        raise _malformed(f"{at} is not a list")
    return data


def _filled(data: Any, at: str) -> list[Any]:
    if not _list(data, at):
        raise _malformed(f"{at} is empty")
    return data


def _number(data: Any, at: str, limits: tuple[float, float]) -> float:
    if isinstance(data, bool) or not isinstance(data, int | float):
        raise _malformed(f"{at} is not a number")
    low, high = limits
    if not low <= data <= high:  # NaN and the infinities are in no range
        raise _malformed(f"{at} is not between {low} and {high}")
    return float(data)


def _flag(data: Any, at: str) -> bool:
    if not isinstance(data, bool):
        raise _malformed(f"{at} is not true or false")
    return data


def _words(data: Any, at: str) -> str:
    if not isinstance(data, str) or not data:
        raise _malformed(f"{at} is not a text")
    return data


def _colour(data: Any, at: str) -> str:
    if not isinstance(data, str) or not _COLOUR.fullmatch(data):
        raise _malformed(f"{at} is not a colour written #rrggbb")
    return data
