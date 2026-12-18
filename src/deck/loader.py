"""Loading a deck: parse the YAML safely, turn a checked deck into typed models and resolve
its starting style against the style registry."""

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from src.deck.structure import Deck, DeckError, DeckMeta, SlideBase
from src.files import Reader
from src.styles.contract import StyleRegistry


class _DeckLoader(yaml.SafeLoader):
    """Safe YAML that keeps dates and clock times as written (``updated: 2026-12-01`` and
    ``duration: 1:42`` are text, not YAML 1.1 base-60 numbers), as an editor validating
    against the JSON Schema (YAML 1.2) sees them."""


_CLOCK = (
    "tag:yaml.org,2002:str",
    re.compile(r"^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\.[0-9_]*)?$"),
)
_DeckLoader.yaml_implicit_resolvers = {
    first: ([_CLOCK] if first in "-+0123456789" else [])
    + [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def read_deck(source: Reader, path: Path) -> Any:
    """The parsed YAML at ``path``, or DeckError naming the file and why it cannot be read."""
    try:
        return yaml.load(source.read_text(path), Loader=_DeckLoader)
    except OSError as err:
        raise DeckError(f"{path.name}: cannot be read ({err.strerror})") from err
    except UnicodeDecodeError as err:
        raise DeckError(f"{path.name}: is not UTF-8 text") from err
    except yaml.YAMLError as err:
        first = str(err).strip().splitlines()[0]
        raise DeckError(f"{path.name}: not valid YAML ({first})") from err


def to_deck(data: Mapping[str, Any], layouts: Mapping[str, type[SlideBase]]) -> Deck:
    """The typed deck; call it once ``check_deck`` has no findings for ``data``."""
    return Deck(
        meta=DeckMeta.model_validate(data["meta"]),
        slides=tuple(layouts[s["pattern"]].model_validate(s) for s in data["slides"]),
    )


def start_style(
    deck: Deck, styles: StyleRegistry, path: Path, setting: str | None = None
) -> str:
    """The style the page starts in, the one order every command follows: ``meta.style``, else
    the ``start_style`` setting, else the registry's default. The setting is checked whether
    or not the deck names a style; an unknown setting or ``meta.style`` raises DeckError
    naming it and the known style names."""
    check_setting(styles, setting)
    style = deck.meta.style
    if style is None:
        style = setting or styles.default
    if style not in styles.styles:
        known = ", ".join(styles.names())
        raise DeckError(
            f"{path.name}: meta.style {style!r} is unknown; known styles: {known}"
        )
    return style


def check_setting(styles: StyleRegistry, setting: str | None) -> None:
    """DeckError when the ``start_style`` setting names no style of ``styles``."""
    if setting is not None and setting not in styles.styles:
        known = ", ".join(styles.names())
        raise DeckError(f"start_style {setting!r} is unknown; known styles: {known}")
