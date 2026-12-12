"""A brand pack's marks: each named slot's file, read through the reader and inlined as a
``data:`` URI so the built page stays one offline file (ADR-003). SVG and PNG only."""

import base64
from pathlib import Path
from typing import Any, Protocol

from src.brand.contract import MARK_SLOTS, StyleError

_PNG = b"\x89PNG\r\n\x1a\n"


class BytesReader(Protocol):
    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...


def load_marks(reader: BytesReader, folder: Path, marks: Any) -> dict[str, str]:
    """Slot -> data URI for the ``marks`` mapping of a pack in ``folder`` (absent: none)."""
    if marks is None:
        return {}
    if not isinstance(marks, dict):
        raise StyleError("marks must be a mapping of slot to file")
    uris = {}
    for slot, name in marks.items():
        if slot not in MARK_SLOTS:
            raise StyleError(
                f"marks: unknown slot {slot}; slots: {', '.join(MARK_SLOTS)}"
            )
        where = f"marks.{slot}"
        if not isinstance(name, str) or not name:
            raise StyleError(f"{where}: must name a file in the pack")
        path = in_pack(folder, name, where)
        if not reader.exists(path):
            raise StyleError(f"{where}: {name}: not found")
        uris[slot] = _data_uri(reader.read_bytes(path), path.suffix.lower(), where)
    return uris


def in_pack(folder: Path, name: str, where: str) -> Path:
    """``folder / name``, refused when it resolves outside the pack folder (an absolute
    name or ``..``), so a pack can never inline a file from elsewhere on disk."""
    path = folder / name
    if not path.resolve().is_relative_to(folder.resolve()):
        raise StyleError(f"{where}: {name}: is outside the pack folder")
    return path


def _data_uri(data: bytes, suffix: str, where: str) -> str:
    if suffix == ".svg" and b"<svg" in data:
        kind = "image/svg+xml"
    elif suffix == ".png" and data.startswith(_PNG):
        kind = "image/png"
    elif suffix in (".svg", ".png"):
        raise StyleError(f"{where}: is not a {suffix[1:].upper()} file")
    else:
        raise StyleError(f"{where}: unsupported format ({suffix or 'no suffix'})")
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"
