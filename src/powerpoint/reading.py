"""The check of a page's reading as its script posts it (src/html/page_reading.js). It comes from
outside this process, so ``parse_reading`` takes it apart strictly, into the items of
src/powerpoint/reading_items.py. Pure."""

import base64
import json
from collections.abc import Callable
from functools import partial
from typing import Any

from src.powerpoint import reading_fields as read
from src.powerpoint.picture_format import Crop, is_picture
from src.powerpoint.reading_items import (
    HEIGHT,
    SIDES,
    TITLE,
    WIDTH,
    Item,
    MarkItem,
    PageReading,
    PathItem,
    PictureItem,
    Place,
    Run,
    ShapeItem,
    SlideReading,
    TextBlock,
)
from src.powerpoint.shape_format import (
    COMMANDS,
    LINE_STYLES,
    Command,
    Fill,
    Line,
    Step,
    Stop,
)
from src.powerpoint.text_frame import Align
from src.styles.contract import MARK_SLOTS, Gradient

# The least and most a number may be: past them it is no slide, and PowerPoint has limits too.
_ANYWHERE = (-100_000, 100_000)
_SIZE = (0, 100_000)
_TYPE = (2, 2_000)
_SPACING = (-1_000, 1_000)
_SHARE = (0, 1)
# How the images start: a PNG keeps transparency, a JPEG makes a backdrop small.
_PNG, _JPEG = b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"
_FORMATS = {_PNG: "a PNG", _JPEG: "a JPEG"}


def parse_reading(raw: bytes, slides: int) -> PageReading:
    """The reading in ``raw`` of a deck of ``slides`` slides; PageReadError naming the first
    thing wrong with it."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as err:
        raise read.malformed("it is not JSON") from err
    page = read.keys(data, "the page", {"width", "height", "images", "slides"})
    if (page["width"], page["height"]) != (WIDTH, HEIGHT):
        raise read.malformed(f"it was not read at {WIDTH}×{HEIGHT}")
    shown = read.items(page["slides"], "slides")
    if len(shown) != slides:
        raise read.malformed(f"it has {len(shown)} of {slides} slides")
    images = read.each(_raster, read.items(page["images"], "images"), "image")
    return PageReading(read.each(partial(_slide, images=images), shown, "slide"))


def _slide(data: Any, at: str, images: tuple[bytes, ...]) -> SlideReading:
    slide = read.keys(data, at, {"background", "backdrop", "items"})
    background = read.keys(slide["background"], f"{at} background", {"angle", "stops"})
    stops = read.filled(background["stops"], f"{at} background stops")
    item_of = partial(_item, images=images)
    drawn = read.each(item_of, read.items(slide["items"], f"{at} items"), f"{at} item")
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
            read.number(background["angle"], f"{at} background angle", _ANYWHERE),
        ),
        drawn,
        _image(slide["backdrop"], f"{at} backdrop", images, _JPEG),
    )


def _item(data: Any, at: str, images: tuple[bytes, ...]) -> Item:
    kind = data.get("kind") if isinstance(data, dict) else None
    kinds = _kinds(images)
    return kinds[read.one_of(kind, f"{at} kind", kinds)](data, at)


def _place(data: Any, at: str) -> Place:
    place = read.keys(data, at, {"x", "y", "w", "h", "rotation"})
    return Place(
        read.number(place["x"], f"{at} x", _ANYWHERE),
        read.number(place["y"], f"{at} y", _ANYWHERE),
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
        read.number(run["opacity"], f"{at} opacity", _SHARE),
        None if run["link"] is None else read.link(run["link"], f"{at} link"),
        read.number(run["gap"], f"{at} gap", _SPACING),
    )


def _shape(data: Any, at: str) -> ShapeItem:
    shape = read.keys(data, at, _COMMON | {"fill", "border", "radius", "oval"})
    border = read.keys(shape["border"], f"{at} border", set(SIDES))
    return ShapeItem(
        read.words(shape["name"], f"{at} name"),
        _place(shape["place"], f"{at} place"),
        _fill(shape["fill"], f"{at} fill"),
        tuple(_line(border[side], f"{at} border {side}") for side in SIDES),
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
        _fill(path["fill"], f"{at} fill"),
        _line(path["stroke"], f"{at} stroke"),
    )


def _picture(data: Any, at: str, images: tuple[bytes, ...]) -> PictureItem:
    known = _COMMON | {"field", "crop", "opacity", "image", "decoded"}
    picture = read.keys(data, at, known)
    edges = read.keys(picture["crop"], f"{at} crop", {"left", "top", "right", "bottom"})
    crop = Crop(
        **{k: read.number(v, f"{at} crop {k}", _SHARE) for k, v in edges.items()}
    )
    if crop.left + crop.right >= 1 or crop.top + crop.bottom >= 1:
        raise read.malformed(f"{at} crop leaves nothing")
    return PictureItem(
        read.words(picture["name"], f"{at} name"),
        _place(picture["place"], f"{at} place"),
        read.words(picture["field"], f"{at} field"),
        crop,
        read.number(picture["opacity"], f"{at} opacity", _SHARE),
        _image(picture["image"], f"{at} image", images),
        read.flag(picture["decoded"], f"{at} decoded"),
    )


def _mark(data: Any, at: str, images: tuple[bytes, ...]) -> MarkItem:
    mark = read.keys(data, at, _COMMON | {"slot", "opacity", "image"})
    return MarkItem(
        read.words(mark["name"], f"{at} name"),
        _place(mark["place"], f"{at} place"),
        read.one_of(mark["slot"], f"{at} slot", MARK_SLOTS),
        read.number(mark["opacity"], f"{at} opacity", _SHARE),
        _image(mark["image"], f"{at} image", images),
    )


def _image(
    data: Any, at: str, images: tuple[bytes, ...], start: bytes = _PNG
) -> bytes | None:
    """The one of ``images`` whose position ``data`` is, in the format that begins with
    ``start``, or None for no image."""
    if data is None:
        return None
    if isinstance(data, bool) or not isinstance(data, int):
        raise read.malformed(f"{at} is not a position")
    if not 0 <= data < len(images):
        raise read.malformed(f"{at} is not one of the {len(images)} images")
    if not images[data].startswith(start):
        raise read.malformed(f"{at} is not {_FORMATS[start]}")
    return images[data]


def _raster(data: Any, at: str) -> bytes:
    """A PNG or a JPEG written in base64."""
    try:
        raster = base64.b64decode(read.words(data, at), validate=True)
    except ValueError as err:
        raise read.malformed(f"{at} is not base64") from err
    if not raster.startswith(tuple(_FORMATS)) or not is_picture(raster):
        raise read.malformed(f"{at} is not {' or '.join(_FORMATS.values())}")
    return raster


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
        read.number(point["x"], f"{at} x", _ANYWHERE),
        read.number(point["y"], f"{at} y", _ANYWHERE),
    )


def _fill(data: Any, at: str) -> Fill | None:
    if data is None:
        return None
    fill = read.keys(data, at, {"angle", "stops"})
    return Fill(
        read.each(_stop, read.filled(fill["stops"], f"{at} stops"), f"{at} stop"),
        read.number(fill["angle"], f"{at} angle", _ANYWHERE),
    )


def _stop(data: Any, at: str) -> Stop:
    stop = read.keys(data, at, {"colour", "at", "opacity"})
    return Stop(
        read.colour(stop["colour"], f"{at} colour"),
        read.number(stop["at"], f"{at} at", _SHARE),
        read.number(stop["opacity"], f"{at} opacity", _SHARE),
    )


def _line(data: Any, at: str) -> Line | None:
    if data is None:
        return None
    line = read.keys(data, at, {"width", "colour", "opacity", "style"})
    return Line(
        read.number(line["width"], f"{at} width", (0, 2_000)),
        read.colour(line["colour"], f"{at} colour"),
        read.number(line["opacity"], f"{at} opacity", _SHARE),
        read.one_of(line["style"], f"{at} style", LINE_STYLES),
    )


_COMMON = {"kind", "name", "place"}
_ALIGNS: tuple[Align, ...] = ("left", "center", "right")


def _kinds(images: tuple[bytes, ...]) -> dict[str, Callable[[Any, str], Item]]:
    """The one list of item kinds, each with what reads it; ``images`` are the reading's."""
    return {
        "text": _text,
        "shape": _shape,
        "path": _path,
        "picture": partial(_picture, images=images),
        "mark": partial(_mark, images=images),
    }
