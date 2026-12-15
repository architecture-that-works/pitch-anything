"""The slide library (src/library/): the default slides a deck uses by name (``use:
<kind>/<variant>``). Each entry is one file, ``<kind>/<variant>.yaml``, holding a one-line
``title``, a one-line ``when`` and the complete ``slide``. Files directly in the folder, such as
the default deck, are not entries; nor is any file other than YAML (a poster beside an entry).
Read through the Reader (Dependency Inversion). A slide of a deck becomes a new entry through
``entry_text`` and ``with_use_line`` (``pitch library add``), which are pure: the command line
does the reading and writing."""

import copy
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from src.deck.loader import read_deck
from src.deck.open_slides import BRIEF, OPEN_STATUSES
from src.deck.structure import DeckError, DefinitionError
from src.files import Reader

LIBRARY_DIR = Path(__file__).parents[1] / "library"
DEFAULT_DECK = LIBRARY_DIR / "deck.yaml"
# A kind or a variant: lowercase words joined by hyphens.
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_KEYS = ("title", "when", "slide")
_ONLINE = ("http://", "https://")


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
    problem = entry_problem(name, data)
    if problem is not None:
        raise DefinitionError(f"library entry {name}: {problem}")
    return Entry(
        title=data["title"].strip(), when=data["when"].strip(), slide=data["slide"]
    )


def entry_problem(name: str, data: Any) -> str | None:
    """What makes ``data`` no entry, or None when it is one."""
    problem = name_problem(name)
    if problem is not None:
        return problem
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


def name_problem(name: str) -> str | None:
    """What makes ``name`` no ``<kind>/<variant>``, or None when it is one."""
    parts = name.split("/")
    if len(parts) != 2 or not all(NAME.fullmatch(part) for part in parts):
        return "kind and variant must be lowercase words joined by hyphens"
    return None


def entry_path(name: str, folder: Path = LIBRARY_DIR) -> Path:
    """The file of the entry ``<kind>/<variant>``."""
    kind, variant = name.split("/")
    return folder / kind / f"{variant}.yaml"


def lift_problem(number: int, slide: dict[str, Any]) -> str | None:
    """Why the resolved deck slide ``number`` (from 1) cannot become a default slide, or None:
    an open slide is not finished, and a local file is named relative to its own deck."""
    reason = BRIEF if slide.get("pattern") == BRIEF else slide.get("status")
    if reason == BRIEF or reason in OPEN_STATUSES:
        return f"slide {number} is open ({reason}); finish it before it becomes a default slide"
    visual = slide.get("visual")
    named = {
        "poster": slide.get("poster"),
        "visual.src": visual.get("src") if isinstance(visual, dict) else None,
        "clip": slide.get("clip"),
    }
    for field, value in named.items():
        if field == "clip" and isinstance(value, str) and value.startswith(_ONLINE):
            continue
        if value:
            return (
                f"slide {number}: {field} names a local file; lift a slide without local "
                "files, or add the file beside the entry by hand"
            )
    return None


def entry_text(title: str, when: str, slide: dict[str, Any]) -> str:
    """The YAML of a new entry: ``title``, ``when`` and the slide without ``use``."""
    own = {key: value for key, value in copy.deepcopy(slide).items() if key != "use"}
    return yaml.safe_dump(
        {"title": title.strip(), "when": when.strip(), "slide": own},
        sort_keys=False,
        allow_unicode=True,
        width=100,
    )


def with_use_line(deck_text: str, name: str) -> str:
    """The default deck's text with one ``- use: <name>`` line, after the last line of the
    same kind, or else after the last ``use`` line. Every other line stays as it was: a re-dump
    would lose the comments (ADR-014)."""
    lines = deck_text.splitlines(keepends=True)
    uses = [
        (i, match)
        for i, line in enumerate(lines)
        if (match := _USE_LINE.match(line)) is not None
    ]
    kind = name.split("/")[0]
    same = [(i, m) for i, m in uses if m["name"].startswith(f"{kind}/")]
    if not (same or uses):
        end = "" if deck_text.endswith("\n") or not deck_text else "\n"
        return f"{deck_text}{end}  - use: {name}\n"
    at, match = (same or uses)[-1]
    if not lines[at].endswith("\n"):
        lines[at] += "\n"
    lines.insert(at + 1, f"{match['indent']}- use: {name}\n")
    return "".join(lines)


_USE_LINE = re.compile(r"^(?P<indent>\s*)- use: (?P<name>\S+)\s*$")
