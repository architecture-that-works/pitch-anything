"""The filesystem behind an interface (Dependency Inversion): the deck code reads and writes
through these protocols, and tests pass in-memory fakes."""

from pathlib import Path
from typing import Protocol


class Reader(Protocol):
    def read_text(self, path: Path) -> str: ...

    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...

    def size(self, path: Path) -> int:
        """The file's size in bytes, without reading it."""
        ...

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        """The sorted names (without ``suffix``) of the files in ``folder`` ending in it."""
        ...

    def list_folders(self, folder: Path) -> list[str]:
        """The sorted names of the folders directly in ``folder``."""
        ...


class Writer(Protocol):
    def write_text(self, path: Path, text: str) -> None: ...

    def write_bytes(self, path: Path, data: bytes) -> None: ...

    def create_bytes(self, path: Path, data: bytes) -> None:
        """Write a new file; raise ``FileExistsError``, writing nothing, if ``path`` exists."""
        ...


class Files(Reader, Writer, Protocol):
    """Both directions, as the build and export commands need them."""


class FileSystem:
    """The real filesystem, UTF-8 text; a write creates the parent folders."""

    def read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def read_bytes(self, path: Path) -> bytes:
        return path.read_bytes()

    def exists(self, path: Path) -> bool:
        return path.exists()

    def size(self, path: Path) -> int:
        return path.stat().st_size

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return sorted(p.name.removesuffix(suffix) for p in folder.glob(f"*{suffix}"))

    def list_folders(self, folder: Path) -> list[str]:
        return sorted(p.name for p in folder.iterdir() if p.is_dir())

    def write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def write_bytes(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def create_bytes(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive: the existence check and the write are one step.
        with path.open("xb") as file:
            file.write(data)
