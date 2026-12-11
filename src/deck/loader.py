"""Loading a deck: parse the YAML safely and check it against the one schema. No rendering."""

from pathlib import Path
from typing import Any

import yaml

from src.brand.contract import StyleRegistry
from src.deck.files import DeckSource
from src.deck.schema import (
    DECK_FIELDS,
    KNOWN_PATTERNS,
    META_FIELDS,
    PATTERN_FIELDS,
    CoverSlide,
    Deck,
    DeckError,
    Fields,
    Meta,
)


class _Invalid(Exception):
    """A field that fails the schema; load_deck prefixes the deck's name."""


def load_deck(source: DeckSource, path: Path, styles: StyleRegistry) -> Deck:
    """The typed deck at ``path``, or DeckError naming the file and the failing field.

    ``styles`` is the registry ``meta.style`` must name a style of."""
    try:
        data = yaml.safe_load(source.read_text(path))
    except OSError as err:
        raise DeckError(f"{path.name}: cannot be read ({err.strerror})") from err
    except UnicodeDecodeError as err:
        raise DeckError(f"{path.name}: is not UTF-8 text") from err
    except yaml.YAMLError as err:
        raise DeckError(f"{path.name}: not valid YAML ({_first_line(err)})") from err
    try:
        return _deck(data, styles)
    except _Invalid as err:
        raise DeckError(f"{path.name}: {err}") from err


def _first_line(err: yaml.YAMLError) -> str:
    return str(err).strip().splitlines()[0]


def _deck(data: Any, styles: StyleRegistry) -> Deck:
    if not isinstance(data, dict):
        raise _Invalid("the deck must be a mapping with meta and slides")
    _check_keys(data, DECK_FIELDS, "")
    slides = data["slides"]
    if not isinstance(slides, list):
        raise _Invalid("slides must be a list")
    return Deck(
        meta=_meta(data["meta"], styles),
        slides=tuple(_slide(s, f"slides[{i}]") for i, s in enumerate(slides, 1)),
    )


def _meta(data: Any, styles: StyleRegistry) -> Meta:
    if not isinstance(data, dict):
        raise _Invalid("meta must be a mapping")
    _check_keys(data, META_FIELDS, "meta.")
    style = _text(data, "style", "meta.") if "style" in data else styles.default
    if style not in styles.styles:
        known = ", ".join(styles.names())
        raise _Invalid(f"meta.style {style!r} is unknown; known styles: {known}")
    return Meta(title=_text(data, "title", "meta."), style=style)


def _slide(data: Any, where: str) -> CoverSlide:
    if not isinstance(data, dict):
        raise _Invalid(f"{where} must be a mapping")
    pattern = data.get("pattern")
    if pattern is None:
        raise _Invalid(f"{where}.pattern is required")
    if not isinstance(pattern, str) or pattern not in PATTERN_FIELDS:
        known = ", ".join(KNOWN_PATTERNS)
        raise _Invalid(
            f"{where}.pattern {pattern!r} is unknown; known patterns: {known}"
        )
    fields = PATTERN_FIELDS[pattern]
    body = {k: v for k, v in data.items() if k != "pattern"}
    _check_keys(body, fields, f"{where}.")
    values = {k: _text(body, k, f"{where}.") for k in body}
    return CoverSlide(**values)


def _check_keys(data: dict[Any, Any], fields: Fields, prefix: str) -> None:
    unknown = sorted(str(k) for k in data if k not in fields.allowed)
    if unknown:
        raise _Invalid(f"unknown field {prefix}{unknown[0]}")
    for key in sorted(fields.required):
        if data.get(key) in (None, "", []):
            raise _Invalid(f"{prefix}{key} is required")


def _text(data: dict[Any, Any], key: str, prefix: str) -> str:
    value = data[key]
    if not isinstance(value, str):
        raise _Invalid(f"{prefix}{key} must be a string")
    return value
