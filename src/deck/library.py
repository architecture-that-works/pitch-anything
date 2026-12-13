"""The slide library (src/library/): the default slides a deck uses by name (``use:
<kind>/<variant>``). Each entry is one file, ``<kind>/<variant>.yaml``, holding a one-line
``title``, a one-line ``when`` and the complete ``slide``. Files directly in the folder, such as
the default deck, are not entries; nor is any file other than YAML (a poster beside an entry).
Read through the Reader (Dependency Inversion)."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.deck.loader import read_deck
from src.deck.structure import DeckError, DefinitionError
from src.files import Reader

LIBRARY_DIR = Path(__file__).parents[1] / "library"
DEFAULT_DECK = LIBRARY_DIR / "deck.yaml"
# A kind or a variant: lowercase words joined by hyphens.
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_KEYS = ("title", "when", "slide")


@dataclass(frozen=True)
class Entry:
    """One default slide: what it is called, when to use it and the slide itself."""

    title: str
    when: str
    slide: dict[str, Any]

    @property
    def layout(self) -> str:
        return str(self.slide["pattern"])


Library = dict[str, Entry]


def load_library(reader: Reader, folder: Path = LIBRARY_DIR) -> Library:
    """Every entry under ``folder``, by ``<kind>/<variant>``. A malformed entry raises
    DefinitionError naming the entry and the cause."""
    library: Library = {}
    for kind in reader.list_folders(folder):
        for variant in reader.list_names(folder / kind, ".yaml"):
            name = f"{kind}/{variant}"
            library[name] = _entry(name, reader, folder / kind / f"{variant}.yaml")
    return library


def _entry(name: str, reader: Reader, path: Path) -> Entry:
    try:
        data = read_deck(reader, path)
    except DeckError as err:
        raise DefinitionError(f"library entry {name}: {err}") from err
    problem = _problem(name, data)
    if problem is not None:
        raise DefinitionError(f"library entry {name}: {problem}")
    return Entry(
        title=data["title"].strip(), when=data["when"].strip(), slide=data["slide"]
    )


def _problem(name: str, data: Any) -> str | None:
    """What makes ``data`` no entry, or None when it is one."""
    if not all(NAME.fullmatch(part) for part in name.split("/")):
        return "kind and variant must be lowercase words joined by hyphens"
    if not isinstance(data, dict):
        return "must be a map of title, when and slide"
    extra = [str(key) for key in data if key not in _KEYS]
    if extra:
        return f"unknown key {', '.join(extra)}; allowed: {', '.join(_KEYS)}"
    missing = [key for key in _KEYS if data.get(key) in (None, "")]
    if missing:
        return f"'{missing[0]}' is required"
    for key in ("title", "when"):
        if not isinstance(data[key], str) or "\n" in data[key].strip():
            return f"'{key}' must be one line of text"
    slide = data["slide"]
    if not isinstance(slide, dict):
        return "'slide' must be a map"
    if "use" in slide:
        return "'slide' may not carry 'use'"
    if not isinstance(slide.get("pattern"), str):
        return "'slide' must name its layout in 'pattern'"
    return None
