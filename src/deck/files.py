"""The filesystem behind an interface (Dependency Inversion): the deck code reads and writes
through these protocols, and tests pass in-memory fakes."""

from pathlib import Path
from typing import Protocol


class Reader(Protocol):
    def read_text(self, path: Path) -> str: ...


class Writer(Protocol):
    def write_text(self, path: Path, text: str) -> None: ...


class Files(Reader, Writer, Protocol):
    """Both directions, as the build command needs them."""


# The loader reads a deck from any Reader.
DeckSource = Reader


class FileSystem:
    """The real filesystem, UTF-8 text; a write creates the parent folders."""

    def read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
