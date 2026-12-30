"""The fills and lines of a page's reading (src/powerpoint/reading.py), each checked strictly field
by field. Pure."""

from typing import Any

from src.powerpoint import reading_fields as read
from src.powerpoint.shape_format import LINE_STYLES, Fill, Line, Stop


def fill(data: Any, at: str) -> Fill | None:
    if data is None:
        return None
    held = read.keys(data, at, {"angle", "stops"})
    return Fill(
        read.each(_stop, read.filled(held["stops"], f"{at} stops"), f"{at} stop"),
        read.number(held["angle"], f"{at} angle", read.ANYWHERE),
    )


def _stop(data: Any, at: str) -> Stop:
    stop = read.keys(data, at, {"colour", "at", "opacity"})
    return Stop(
        read.colour(stop["colour"], f"{at} colour"),
        read.number(stop["at"], f"{at} at", read.SHARE),
        read.number(stop["opacity"], f"{at} opacity", read.SHARE),
    )


def line(data: Any, at: str) -> Line | None:
    if data is None:
        return None
    held = read.keys(data, at, {"width", "colour", "opacity", "style"})
    return Line(
        read.number(held["width"], f"{at} width", (0, 2_000)),
        read.colour(held["colour"], f"{at} colour"),
        read.number(held["opacity"], f"{at} opacity", read.SHARE),
        read.one_of(held["style"], f"{at} style", LINE_STYLES),
    )
