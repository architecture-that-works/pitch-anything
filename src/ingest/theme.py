"""A PowerPoint theme part read into plain data: its colour scheme and its major and minor
Latin fonts. Parsed without resolving entities. Pure: bytes in, data out."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from pptx.oxml import parse_xml

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


@dataclass(frozen=True)
class Theme:
    """The theme's colour scheme (slot name to hex value) and its major and minor Latin
    fonts."""

    colours: dict[str, str] = field(default_factory=dict)
    major: str = ""
    minor: str = ""


def read_theme(blob: bytes) -> Theme:
    """The colour scheme and the Latin major and minor fonts of a theme part."""
    root = parse_xml(blob)
    scheme = root.find(f"{_A}themeElements/{_A}clrScheme")
    colours = {
        slot.tag.removeprefix(_A): f"#{value}"
        for slot in _children(scheme)
        if (value := _colour(slot))
    }
    fonts = root.find(f"{_A}themeElements/{_A}fontScheme")
    return Theme(colours, _font(fonts, "majorFont"), _font(fonts, "minorFont"))


def _children(element: Any) -> Iterable[Any]:
    return [] if element is None else list(element)


def _colour(slot: Any) -> str:
    for value in slot:
        if value.tag == f"{_A}srgbClr":
            return value.get("val", "")
        if value.tag == f"{_A}sysClr":
            return value.get("lastClr", "")
    return ""


def _font(scheme: Any, which: str) -> str:
    latin = None if scheme is None else scheme.find(f"{_A}{which}/{_A}latin")
    return "" if latin is None else latin.get("typeface", "")
