"""Loading a deck: parse the YAML safely, turn a checked deck into typed models and resolve
its starting style against the brand registry."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from src.brand.contract import StyleRegistry
from src.deck.files import DeckSource
from src.deck.structure import Deck, DeckError, DeckMeta, SlideBase


class _DeckLoader(yaml.SafeLoader):
    """Safe YAML that keeps dates as written (``updated: 2026-12-01`` is text), as an editor
    validating against the JSON Schema sees them."""


_DeckLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def read_deck(source: DeckSource, path: Path) -> Any:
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


def to_deck(
    data: Mapping[str, Any],
    patterns: Mapping[str, type[SlideBase]],
    meta_model: type[DeckMeta],
) -> Deck:
    """The typed deck; call it once ``validate_deck`` has no findings for ``data``."""
    return Deck(
        meta=meta_model.model_validate(data["meta"]),
        slides=tuple(patterns[s["pattern"]].model_validate(s) for s in data["slides"]),
    )


def start_style(deck: Deck, styles: StyleRegistry, path: Path) -> str:
    """The style the page starts in: ``meta.style``, or the registry's default when absent.
    An unknown name raises DeckError naming the deck file and the known style names."""
    style = styles.default if deck.meta.style is None else deck.meta.style
    if style not in styles.styles:
        known = ", ".join(styles.names())
        raise DeckError(
            f"{path.name}: meta.style {style!r} is unknown; known styles: {known}"
        )
    return style
