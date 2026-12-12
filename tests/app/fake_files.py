"""An in-memory stand-in for the file system, for tests that build a deck held in a string."""

from pathlib import Path

from src.files import FileSystem


class FakeFiles:
    """The given files in memory, writes recorded; every other file (the page's own, the
    layouts, the styles) comes from disk."""

    def __init__(self, files: dict[Path, str]) -> None:
        self.files = files
        self.writes: dict[Path, str] = {}

    def read_text(self, path: Path) -> str:
        if path in self.files:
            return self.files[path]
        return FileSystem().read_text(path)

    def read_bytes(self, path: Path) -> bytes:
        return FileSystem().read_bytes(path)

    def exists(self, path: Path) -> bool:
        return path in self.files or FileSystem().exists(path)

    def size(self, path: Path) -> int:
        return FileSystem().size(path)

    def list_names(self, folder: Path, suffix: str) -> list[str]:
        return FileSystem().list_names(folder, suffix)

    def list_folders(self, folder: Path) -> list[str]:
        return FileSystem().list_folders(folder)

    def write_text(self, path: Path, text: str) -> None:
        self.writes[path] = text
