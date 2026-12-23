"""A brand pack's marks read from files in memory (src/styles/packs.py, `load_marks`): each
slot inlined, a light and a dark file per slot, an absent mapping giving none, and a bad
mark naming its slot."""

from pathlib import Path

import pytest
from test_brand_packs import PNG, SVG, SVG_DARK

from src.styles.contract import StyleError
from src.styles.packs import load_marks

pytestmark = pytest.mark.unit


class FakeMarks:
    """Mark files in memory."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = {Path("/pack") / name: data for name, data in files.items()}

    def read_bytes(self, path: Path) -> bytes:
        return self.files[path]

    def exists(self, path: Path) -> bool:
        return path in self.files


@pytest.mark.parametrize(
    ("marks", "files", "message"),
    [
        ({"tertiary": "a.svg"}, {}, "marks: unknown slot tertiary"),
        (
            {"primary": "a.svg"},
            {"a.svg": b"<html>"},
            "marks.primary: is not a SVG file",
        ),
        ({"secondary": "a.png"}, {"a.png": b"GIF89a"}, "marks.secondary: is not a PNG"),
        ({"primary": ""}, {}, "marks.primary: must name a file in the pack"),
        (["a.svg"], {}, "marks must be a mapping of slot to file"),
        (
            {"emblem": {"light": "a.svg"}},
            {"a.svg": SVG},
            "marks.emblem: must name one file, or exactly a light and a dark file",
        ),
        (
            {"primary": {"light": "a.svg", "dark": "b.svg"}},
            {"a.svg": SVG},
            "marks.primary.dark: b.svg: not found",
        ),
        (
            {"primary": "../home/me/sign.png"},
            {},
            "marks.primary: ../home/me/sign.png: is outside the pack folder",
        ),
        (
            {"primary": "/etc/sign.svg"},
            {},
            "marks.primary: /etc/sign.svg: is outside the pack folder",
        ),
    ],
    ids=[
        "unknown slot",
        "not svg",
        "not png",
        "empty name",
        "not a mapping",
        "light only",
        "missing dark file",
        "parent path",
        "absolute path",
    ],
)
def test_a_bad_mark_fails_naming_the_slot(marks, files, message: str) -> None:
    with pytest.raises(StyleError) as caught:
        load_marks(FakeMarks(files), Path("/pack"), marks)

    assert str(caught.value).startswith(message)


def test_both_slots_are_inlined_and_an_absent_mapping_gives_none() -> None:
    files = FakeMarks({"a.svg": SVG, "b.png": PNG})

    uris = load_marks(files, Path("/pack"), {"primary": "a.svg", "secondary": "b.png"})

    assert uris["primary"]["light"].startswith("data:image/svg+xml;base64,")
    assert uris["secondary"]["dark"].startswith("data:image/png;base64,")
    # One file serves both modes.
    assert uris["primary"]["light"] == uris["primary"]["dark"]
    assert load_marks(files, Path("/pack"), None) == {}


def test_a_slot_may_name_a_light_and_a_dark_file() -> None:
    files = FakeMarks({"a.svg": SVG, "b.svg": SVG_DARK, "e.png": PNG})

    uris = load_marks(
        files,
        Path("/pack"),
        {"primary": {"light": "a.svg", "dark": "b.svg"}, "emblem": "e.png"},
    )

    assert uris["primary"]["light"] != uris["primary"]["dark"]
    assert uris["emblem"]["light"].startswith("data:image/png;base64,")
