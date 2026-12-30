"""A page's reading (src/powerpoint/reading.py) decoded, and its fields taken out one by one: each
function returns the value it names, or raises PageReadError naming the field and what is wrong. Pure."""

import json
import re
from collections.abc import Callable, Collection
from typing import Any

from pydantic import TypeAdapter, ValidationError

from src.deck.structure import Url


class PageReadError(Exception):
    """The page could not be read; the message is one line for the user."""


# The least and most a number may be: past them it is no slide, and a share is 0 to 1.
ANYWHERE = (-100_000, 100_000)
SHARE = (0, 1)

_COLOUR = re.compile(r"#[0-9a-f]{6}")
_URL = TypeAdapter(Url)


def malformed(problem: str) -> PageReadError:
    return PageReadError(
        f"the page's reading cannot be used: {problem}; run this again, and report it if "
        "it happens twice"
    )


def posted(raw: bytes) -> Any:
    """The JSON in ``raw``; PageReadError quoting the reading script's own reason when it posts
    that it failed (src/html/page_reading.js)."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as err:
        raise malformed("it is not JSON") from err
    match data:
        case {"error": str(reason)} if len(data) == 1:
            shown = " ".join(reason.split())[:200]
            raise malformed(f"its script stopped with {shown!r}")
    return data


def keys(data: Any, at: str, known: set[str]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise malformed(f"{at} is not a map")
    if data.keys() != known:
        wrong = ", ".join(sorted(data.keys() ^ known))
        raise malformed(f"{at} has missing or unknown keys ({wrong[:200]!r})")
    return data


def items(data: Any, at: str) -> list[Any]:
    if not isinstance(data, list):
        raise malformed(f"{at} is not a list")
    return data


def filled(data: Any, at: str) -> list[Any]:
    if not items(data, at):
        raise malformed(f"{at} is empty")
    return data


def each[T](read: Callable[[Any, str], T], data: list[Any], at: str) -> tuple[T, ...]:
    """What ``read`` makes of each entry, which ``at`` and its number name."""
    return tuple(read(entry, f"{at} {n}") for n, entry in enumerate(data, 1))


def number(data: Any, at: str, limits: tuple[float, float]) -> float:
    if isinstance(data, bool) or not isinstance(data, int | float):
        raise malformed(f"{at} is not a number")
    low, high = limits
    if not low <= data <= high:  # NaN and the infinities are in no range
        raise malformed(f"{at} is not between {low} and {high}")
    return float(data)


def count(data: Any, at: str) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or data < 0:
        raise malformed(f"{at} is not a whole number of 0 or more")
    return data


def flag(data: Any, at: str) -> bool:
    if not isinstance(data, bool):
        raise malformed(f"{at} is not true or false")
    return data


def words(data: Any, at: str) -> str:
    if not isinstance(data, str) or not data:
        raise malformed(f"{at} is not a text")
    return data


def colour(data: Any, at: str) -> str:
    if not isinstance(data, str) or not _COLOUR.fullmatch(data):
        raise malformed(f"{at} is not a colour written #rrggbb")
    return data


def one_of[T: str](data: Any, at: str, known: Collection[T]) -> T:
    for name in known:
        if data == name:
            return name
    raise malformed(f"{at} is not {', '.join(known)}")


def link(data: Any, at: str) -> str:
    """A link target the deck itself may hold (src/deck/structure.py, Url)."""
    try:
        return _URL.validate_python(data)
    except ValidationError as err:
        raise malformed(f"{at} is not a link a deck may hold") from err
