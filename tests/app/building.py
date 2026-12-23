"""What the application's tests share: a deck built through the command line, held in memory (at
its own path or a made-up one) or written into a temporary folder, the library's default deck,
and the slides of the page it builds."""

import copy
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from src.cli import main
from src.deck.layouts import LAYOUTS_DIR
from src.deck.library import DEFAULT_DECK, load_library
from src.deck.loader import read_deck
from src.deck.uses import resolve_uses
from src.files import FileSystem

DECK = Path("/decks/deck.yaml")
OUT = Path("/decks/build/deck.html")
# The canvas's example and the boxes its tests place by hand: a shape and an arrow.
CANVAS_EXAMPLE = LAYOUTS_DIR / "canvas" / "example.yaml"
CANVAS_BOX = {"x": 10, "y": 20, "w": 30, "h": 40}
CANVAS_ARROW = {"kind": "arrow", "x": 10, "y": 20, "w": 30, "h": 10}


class FakeFiles:
    """The given files in memory, reads of media and writes (text and binary) recorded; every
    other file (the page's own, the layouts, the styles) comes from disk."""

    def __init__(self, files: Mapping[Path, str | bytes]) -> None:
        self.files = files
        self.sizes: dict[Path, int] = {}
        self.read: list[Path] = []
        self.writes: dict[Path, str] = {}
        self.binary: dict[Path, bytes] = {}

    def read_text(self, path: Path) -> str:
        value = self.files.get(path)
        return value if isinstance(value, str) else FileSystem().read_text(path)

    def read_bytes(self, path: Path) -> bytes:
        self.read.append(path)
        value = self.files.get(path)
        return value if isinstance(value, bytes) else FileSystem().read_bytes(path)

    def exists(self, path: Path) -> bool:
        return path in self.files or FileSystem().exists(path)

    def size(self, path: Path) -> int:
        return self.sizes[path] if path in self.sizes else len(self.read_bytes(path))

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        held = {p.name.removesuffix(suffix) for p in self._held(folder, suffix)}
        return sorted(held | set(_on_disk(FileSystem().list_names, folder, suffix)))

    def list_folders(self, folder: Path) -> list[str]:
        held = {p.parent.name for p in self.files if p.parent.parent == folder}
        return sorted(held | set(_on_disk(FileSystem().list_folders, folder)))

    def _held(self, folder: Path, suffix: str) -> list[Path]:
        return [p for p in self.files if p.parent == folder and p.name.endswith(suffix)]

    def write_text(self, path: Path, text: str) -> None:
        self.writes[path] = text

    def create_bytes(self, path: Path, data: bytes) -> None:
        if self.exists(path) or path in self.binary:
            raise FileExistsError(path)
        self.binary[path] = data


def _on_disk(listing: Any, folder: Path, *args: str) -> list[str]:
    """A folder's listing on disk; a folder that is only in memory lists nothing."""
    return listing(folder, *args) if folder.is_dir() else []


def build_text(deck_text: str, *flags: str) -> tuple[int, FakeFiles]:
    """Build a deck held in memory; the page is ``files.writes[OUT]``."""
    files = FakeFiles({DECK: deck_text})
    return main(["build", str(DECK), *flags], files), files


def build_at(path: Path, deck: dict[str, Any], *flags: str) -> tuple[int, FakeFiles]:
    """Build ``deck`` held in memory at ``path``, so the files it names (a poster, a library
    entry's picture) are read beside ``path`` on disk; the page is ``files.writes[OUT]``."""
    files = FakeFiles({path: yaml.safe_dump(deck, sort_keys=False)})
    return main(["build", str(path), "-o", str(OUT), *flags], files), files


def default_deck() -> dict[str, Any]:
    """The library's default deck with its ``use`` slides resolved: every layout but the
    brief at least once."""
    files = FileSystem()
    deck, findings = resolve_uses(read_deck(files, DEFAULT_DECK), load_library(files))
    assert findings == []
    return deck


def build_deck(folder: Path, deck: dict[str, Any], *flags: str) -> tuple[int, str]:
    """Build a deck written into ``folder`` with ``pitch build`` and ``flags``; the page is
    empty when the build fails."""
    source = folder / "deck.yaml"
    source.write_text(yaml.safe_dump(deck, sort_keys=False), encoding="utf-8")
    out = folder / "deck.html"
    code = main(["build", str(source), "-o", str(out), *flags])
    return code, out.read_text(encoding="utf-8") if out.exists() else ""


def example(name: str) -> dict[str, Any]:
    """The example of layout ``name``: a deck of one slide."""
    return read_deck(FileSystem(), LAYOUTS_DIR / name / "example.yaml")


def example_text(name: str) -> str:
    """The example of layout ``name`` as it is written."""
    return (LAYOUTS_DIR / name / "example.yaml").read_text(encoding="utf-8")


def single(name: str, slide: dict[str, Any] | None = None) -> dict[str, Any]:
    """The example deck of layout ``name``, or the same deck with ``slide`` in its place."""
    held = example(name)
    return held if slide is None else {**held, "slides": [slide]}


def sections(page: str) -> list[str]:
    return [s.split("</section>")[0] for s in page.split('<section class="slide"')[1:]]


def changed(data: dict[str, Any], path: str, value: Any) -> dict[str, Any]:
    """A copy of ``data`` with ``value`` at ``path`` (``cards.1.tag``, positions from 0);
    ``None`` leaves the key out."""
    data = copy.deepcopy(data)
    *parents, last = path.split(".")
    target: Any = data
    for part in parents:
        target = target[int(part) if part.isdigit() else part]
    key: Any = int(last) if last.isdigit() else last
    if value is None:
        del target[key]
    else:
        target[key] = value
    return data
