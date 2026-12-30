"""What the rendered page looks like, slide by slide, as its reading script posts it
(src/html/page_reading.js): one list of items per slide, in the page's paint order from back to
front, their places and sizes in page pixels on a slide of 1600×900. An opacity is final: the
page's transparency of the item and of all it lies in is already in it. Beside them are the
texts that do not fit, as the page judges them (src/html/text_fit.js), and the number of panels
the page keeps closed. It comes from outside this process, so ``parse_reading`` takes it apart strictly. Pure."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from src.deck.structure import Deck
from src.powerpoint import reading_fields as read
from src.powerpoint import reading_paint as paint
from src.powerpoint.shape_format import (
    COMMANDS,
    Command,
    Fill,
    Line,
    Step,
)
from src.powerpoint.text_frame import Align
from src.styles.contract import Gradient

WIDTH, HEIGHT = 1600, 900
TITLE = "Title"  # the name of a slide's title, and of nothing else


@dataclass(frozen=True)
class Place:
    """Where an item is on its slide: its box before it is turned, and the degrees it is
    turned clockwise about the box's centre."""

    x: float
    y: float
    w: float
    h: float
    rotation: float = 0


@dataclass(frozen=True)
class Run:
    """A run of text as the deck writes it; ``caps`` when the page shows it in capitals. A line
    feed is a break the author wrote and the page keeps, never one the browser made.
    ``gap`` is the page pixels that CSS margins add between this run and the next on its line."""

    text: str
    font: str
    size: float
    bold: bool
    colour: str
    spacing: float
    caps: bool
    italic: bool = False
    opacity: float = 1
    link: str | None = None
    gap: float = 0


@dataclass(frozen=True)
class TextBlock:
    """One paragraph; ``title`` when the layout marks it as the slide's title."""

    name: str
    place: Place
    align: Align
    line_height: float
    title: bool
    runs: tuple[Run, ...]


# The sides of a border, in the order CSS and ``ShapeItem.border`` have them.
SIDES = ("top", "right", "bottom", "left")


@dataclass(frozen=True)
class ShapeItem:
    """A box or an oval; a side without a border is None."""

    name: str
    place: Place
    fill: Fill | None
    border: tuple[Line | None, ...]
    radius: float
    oval: bool


@dataclass(frozen=True)
class PathItem:
    """A line or a curve, its points on the slide; its place is the box around them."""

    name: str
    place: Place
    steps: tuple[Step, ...]
    fill: Fill | None
    stroke: Line | None


Item = TextBlock | ShapeItem | PathItem


Problem = Literal["outside its slide", "cut off by its box"]
PROBLEMS: tuple[Problem, ...] = ("outside its slide", "cut off by its box")


@dataclass(frozen=True)
class UnfitText:
    """A text the page does not show whole, its start as the page has it, and why."""

    text: str
    problem: Problem


@dataclass(frozen=True)
class SlideReading:
    """What a layout draws on one slide, back to front. A background of one colour has a
    single stop. ``closed_panels`` counts the panels the page does not show, which are not
    among the items."""

    background: Gradient
    items: tuple[Item, ...]
    unfit_texts: tuple[UnfitText, ...] = ()
    closed_panels: int = 0


@dataclass(frozen=True)
class PageReading:
    slides: tuple[SlideReading, ...]


# A checked deck and the name of its style, read from its rendered page; or PageReadError.
PageReader = Callable[[Deck, str], PageReading]

# More of the least and most a number may be (reading_fields.py); PowerPoint has limits too.
_SIZE = (0, 100_000)
_TYPE = (2, 2_000)
_SPACING = (-1_000, 1_000)


def parse_reading(raw: bytes, slides: int) -> PageReading:
    """The reading in ``raw`` of a deck of ``slides`` slides; PageReadError naming the first
    thing wrong with it."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as err:
        raise read.malformed("it is not JSON") from err
    page = read.keys(data, "the page", {"width", "height", "slides"})
    if (page["width"], page["height"]) != (WIDTH, HEIGHT):
        raise read.malformed(f"it was not read at {WIDTH}×{HEIGHT}")
    shown = read.items(page["slides"], "slides")
    if len(shown) != slides:
        raise read.malformed(f"it has {len(shown)} of {slides} slides")
    return PageReading(read.each(_slide, shown, "slide"))


def _slide(data: Any, at: str) -> SlideReading:
    slide = read.keys(data, at, set(SlideReading.__dataclass_fields__))
    background = read.keys(slide["background"], f"{at} background", {"angle", "stops"})
    stops = read.filled(background["stops"], f"{at} background stops")
    drawn = read.each(_item, read.items(slide["items"], f"{at} items"), f"{at} item")
    taken: set[str] = set()
    for n, item in enumerate(drawn, 1):
        if item.name in taken:
            raise read.malformed(
                f"{at} item {n} has a name used before ({item.name!r:.60})"
            )
        taken.add(item.name)
    return SlideReading(
        Gradient(
            tuple(read.colour(stop, f"{at} background stop") for stop in stops),
            read.number(background["angle"], f"{at} background angle", read.ANYWHERE),
        ),
        drawn,
        read.each(
            _unfit,
            read.items(slide["unfit_texts"], f"{at} unfit_texts"),
            f"{at} unfit text",
        ),
        read.count(slide["closed_panels"], f"{at} closed_panels"),
    )


def _unfit(data: Any, at: str) -> UnfitText:
    unfit = read.keys(data, at, {"text", "problem"})
    return UnfitText(
        read.words(unfit["text"], f"{at} text"),
        read.one_of(unfit["problem"], f"{at} problem", PROBLEMS),
    )


def _item(data: Any, at: str) -> Item:
    kind = data.get("kind") if isinstance(data, dict) else None
    return _KINDS[read.one_of(kind, f"{at} kind", _KINDS)](data, at)


def _place(data: Any, at: str) -> Place:
    place = read.keys(data, at, {"x", "y", "w", "h", "rotation"})
    return Place(
        read.number(place["x"], f"{at} x", read.ANYWHERE),
        read.number(place["y"], f"{at} y", read.ANYWHERE),
        read.number(place["w"], f"{at} w", _SIZE),
        read.number(place["h"], f"{at} h", _SIZE),
        read.number(place["rotation"], f"{at} rotation", (-360, 360)),
    )


def _text(data: Any, at: str) -> TextBlock:
    block = read.keys(data, at, _COMMON | {"align", "line_height", "title", "runs"})
    name, title = (
        read.words(block["name"], f"{at} name"),
        read.flag(block["title"], f"{at} title"),
    )
    if title != (name == TITLE):
        raise read.malformed(
            f"{at} is the title and not named {TITLE}, or the other way round"
        )
    return TextBlock(
        name,
        _place(block["place"], f"{at} place"),
        read.one_of(block["align"], f"{at} align", _ALIGNS),
        read.number(block["line_height"], f"{at} line_height", _TYPE),
        title,
        read.each(_run, read.filled(block["runs"], f"{at} runs"), f"{at} run"),
    )


def _run(data: Any, at: str) -> Run:
    run = read.keys(data, at, set(Run.__dataclass_fields__))
    return Run(
        read.words(run["text"], f"{at} text"),
        read.words(run["font"], f"{at} font"),
        read.number(run["size"], f"{at} size", _TYPE),
        read.flag(run["bold"], f"{at} bold"),
        read.colour(run["colour"], f"{at} colour"),
        read.number(run["spacing"], f"{at} spacing", _SPACING),
        read.flag(run["caps"], f"{at} caps"),
        read.flag(run["italic"], f"{at} italic"),
        read.number(run["opacity"], f"{at} opacity", read.SHARE),
        None if run["link"] is None else read.link(run["link"], f"{at} link"),
        read.number(run["gap"], f"{at} gap", _SPACING),
    )


def _shape(data: Any, at: str) -> ShapeItem:
    shape = read.keys(data, at, _COMMON | {"fill", "border", "radius", "oval"})
    border = read.keys(shape["border"], f"{at} border", set(SIDES))
    return ShapeItem(
        read.words(shape["name"], f"{at} name"),
        _place(shape["place"], f"{at} place"),
        paint.fill(shape["fill"], f"{at} fill"),
        tuple(paint.line(border[side], f"{at} border {side}") for side in SIDES),
        read.number(shape["radius"], f"{at} radius", _SIZE),
        read.flag(shape["oval"], f"{at} oval"),
    )


def _path(data: Any, at: str) -> PathItem:
    path = read.keys(data, at, _COMMON | {"steps", "fill", "stroke"})
    steps = read.each(_step, read.filled(path["steps"], f"{at} steps"), f"{at} step")
    if steps[0].command != "move":
        raise read.malformed(f"{at} does not start with a move")
    return PathItem(
        read.words(path["name"], f"{at} name"),
        _place(path["place"], f"{at} place"),
        steps,
        paint.fill(path["fill"], f"{at} fill"),
        paint.line(path["stroke"], f"{at} stroke"),
    )


def _step(data: Any, at: str) -> Step:
    step = read.keys(data, at, {"command", "points"})
    command: Command = read.one_of(step["command"], f"{at} command", COMMANDS)
    points = read.items(step["points"], f"{at} points")
    if len(points) != COMMANDS[command][1]:
        raise read.malformed(f"{at} has not the number of points a {command} takes")
    return Step(command, read.each(_point, points, f"{at} point"))


def _point(data: Any, at: str) -> tuple[float, float]:
    point = read.keys(data, at, {"x", "y"})
    return (
        read.number(point["x"], f"{at} x", read.ANYWHERE),
        read.number(point["y"], f"{at} y", read.ANYWHERE),
    )


_COMMON = {"kind", "name", "place"}
_ALIGNS: tuple[Align, ...] = ("left", "center", "right")
# The one list of item kinds, each with what reads it.
_KINDS: dict[str, Callable[[Any, str], Item]] = {
    "text": _text,
    "shape": _shape,
    "path": _path,
}
