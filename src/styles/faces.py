"""A family's font files (ADR-003): the ``fonts`` key of a family, in the built-in registry and a
brand pack's manifest alike, names one WOFF2 file per font token. Each file is read once, through
the reader, and inlined as a ``data:`` URI, so the page carries the font and stays one offline
file; nothing is ever linked from a font service. A file is relative to its registry's folder and
never resolves outside it (ADR-001). Also the readers a registry reads through."""

import base64
import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from src.styles.contract import (
    FONT,
    TOKENS,
    FontFace,
    Style,
    StyleError,
)

# The one font file format a family may inline, and its size limit.
FONT_SUFFIX = ".woff2"
FONT_MIME = "font/woff2"
FONT_SIGNATURE = b"wOF2"
FONT_MAX_KB = 128
FONT_TOKENS: tuple[str, ...] = tuple(t for t, kind in TOKENS.items() if kind == FONT)
_FACE_KEYS = {"file", "weight"}
_RANGE = re.compile(r"\d+ \d+")
# load_fonts with its reader and folder bound: a family's fonts mapping, light and dark style.
type FontLoader = Callable[[Any, Style, Style], tuple[dict[str, FontFace], list[str]]]


class TextReader(Protocol):
    def read_text(self, path: Path) -> str: ...


class BytesReader(Protocol):
    def read_bytes(self, path: Path) -> bytes: ...

    def exists(self, path: Path) -> bool: ...


class PackReader(TextReader, BytesReader, Protocol):
    """Text for a registry or a manifest, bytes for its marks and fonts."""


def in_pack(folder: Path, name: str, where: str) -> Path:
    """``folder / name``, refused when it resolves outside the pack folder (an absolute
    name or ``..``), so a pack can never inline a file from elsewhere on disk."""
    path = folder / name
    if not path.resolve().is_relative_to(folder.resolve()):
        raise StyleError(f"{where}: {name}: is outside the pack folder")
    return path


def load_fonts(
    reader: BytesReader, folder: Path, fonts: Any, light: Style, dark: Style
) -> tuple[dict[str, FontFace], list[str]]:
    """Token -> FontFace for a family's ``fonts`` mapping (absent: none), with every problem
    as one line, each font token checked on its own. A face takes the name its family's
    stack for that token starts with, the same in the light and the dark style."""
    if fonts is None:
        return {}, []
    if not isinstance(fonts, dict):
        return {}, ["fonts must be a mapping of font token to file and weight"]
    faces, lines = {}, []
    for token, face in fonts.items():
        try:
            faces[str(token)] = _face(reader, folder, token, face, (light, dark))
        except StyleError as err:
            lines.append(str(err))
    return faces, lines


def _face(
    reader: BytesReader, folder: Path, token: Any, face: Any, styles: tuple[Style, ...]
) -> FontFace:
    where = f"fonts.{token}"
    if token not in FONT_TOKENS:
        raise StyleError(
            f"fonts: unknown token {token}; tokens: {', '.join(FONT_TOKENS)}"
        )
    if not isinstance(face, dict) or set(face) != _FACE_KEYS:
        raise StyleError(f"{where}: must be a mapping of exactly file and weight")
    names = {_first_name(style.tokens[token]) for style in styles}
    if len(names) > 1:
        raise StyleError(
            f"{where}: the light and dark styles start the stack with different names"
        )
    if "" in names or any('"' in n for n in names):
        raise StyleError(f"{where}: the stack must start with a font name")
    weight = _weight(face["weight"], where)
    name = face["file"]
    if not isinstance(name, str) or not name:
        raise StyleError(f"{where}: must name a file")
    path = in_pack(folder, name, where)
    if not reader.exists(path):
        raise StyleError(f"{where}: {name}: not found")
    data = reader.read_bytes(path)
    if path.suffix.lower() != FONT_SUFFIX or not data.startswith(FONT_SIGNATURE):
        raise StyleError(f"{where}: {name}: is not a WOFF2 file")
    if len(data) > FONT_MAX_KB * 1024:
        size = math.ceil(len(data) / 1024)
        raise StyleError(
            f"{where}: {name}: is {size} KB, over the {FONT_MAX_KB} KB limit"
        )
    uri = f"data:{FONT_MIME};base64,{base64.b64encode(data).decode('ascii')}"
    return FontFace(names.pop(), weight, uri)


def _first_name(stack: str) -> str:
    """The first font name of a stack, its quotes removed: ``"Space Grotesk", ...`` gives
    ``Space Grotesk``."""
    return stack.split(",")[0].strip().strip("\"'")


def _weight(value: Any, where: str) -> str:
    """The CSS font-weight of a face: one weight, or ``"<low> <high>"`` for a variable font,
    each from 1 to 1000."""
    numbers: list[int] = []
    if isinstance(value, int) and not isinstance(value, bool):
        numbers = [value]
    elif isinstance(value, str) and _RANGE.fullmatch(value.strip()):
        numbers = [int(part) for part in value.split()]
    if (
        not numbers
        or numbers != sorted(numbers)
        or not all(1 <= n <= 1000 for n in numbers)
    ):
        raise StyleError(
            f'{where}: weight must be one from 1 to 1000 or "<low> <high>", got {value!r}'
        )
    return " ".join(str(n) for n in numbers)
