"""Brand packs loaded from files in memory (src/styles/packs.py, src/styles/faces.py): a broken
pack, a pack that dresses a family wrongly, a bad font and two packs that clash each fail with
one line per problem naming the pack; a mark's slot inlined, a light and a dark file per slot,
an absent mapping giving none, and a bad mark naming its slot."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from building import (
    BRAND_FONT,
    DARK,
    LIGHT,
    PACKS,
    PNG,
    SVG,
    SVG_DARK,
    FakeFiles,
    dressing_files,
    pack_files,
)

from src.files import FileSystem
from src.styles.contract import StyleError
from src.styles.packs import load_marks, load_packs
from src.styles.registry import load_styles

pytestmark = pytest.mark.unit

BUILT_IN = load_styles(FileSystem())
FERN, BRIGHT = PACKS / "fernhollow", PACKS / "brightwater"
OTHER = Path("/other")


def _display(file: str = "display.woff2", weight: Any = 700) -> dict:
    return {"--font-display": {"file": file, "weight": weight}}


FONT_PREFIX = "fernhollow-studio: fonts.--font-display: "
# Each pack: its files, the folders named in order, and the lines it fails with.
FAILURES: dict[str, tuple[Mapping[Path, Any], list[Path], list[str]]] = {
    "no folder": ({}, [PACKS / "nowhere"], [f"{PACKS / 'nowhere'}: brand pack folder not found"]),
    "no manifest": ({FERN / "notes.txt": "x"}, [FERN], [f"{FERN}: has no pack.yaml"]),
    "no dark": (pack_files(no_dark=True), [FERN], ["fernhollow-studio: fernhollow/dark: missing variant"]),
    "unknown key": (pack_files(unknown_key=True), [FERN], ["fernhollow-studio: pack.yaml: unknown key colours"]),
    "gif mark": (pack_files(mark="mark.gif"), [FERN], ["fernhollow-studio: marks.primary: unsupported format (.gif)"]),
    "missing mark": (pack_files(mark="logo.svg"), [FERN], ["fernhollow-studio: marks.primary: logo.svg: not found"]),
    "template": (pack_files(template="missing.pptx"), [FERN], ["fernhollow-studio: pptx_template: missing.pptx: not found"]),
    "template outside": (
        pack_files(template="../secret.pptx"), [FERN],
        ["fernhollow-studio: pptx_template: ../secret.pptx: is outside the pack folder"],
    ),
    "clash with built-in": (pack_files(family="neutral"), [FERN], ["fernhollow-studio: family neutral clashes with built-in"]),
    "two packs, one family": (
        {**pack_files(), **pack_files(OTHER)}, [FERN, OTHER / "fernhollow"],
        ["fernhollow-studio: family fernhollow clashes with fernhollow-studio"],
    ),
    "weak accent text": (
        pack_files(weak_accent=True), [FERN],
        ["fernhollow-studio: fernhollow/light: --accent-text on --bg is 3.34:1, needs 4.5:1",
         "fernhollow-studio: fernhollow/light: --accent-text on --surface is 3.07:1, needs 4.5:1",
         "fernhollow-studio: fernhollow/light: --accent-text on --card is 3.07:1, needs 4.5:1"],
    ),
    # Dressing a built-in family (#91).
    "dresses no built-in": (
        dressing_files(dresses="sepia"), [BRIGHT],
        ["brightwater-notes: dresses sepia, which is not a built-in family; built-in families: atw, neutral"],
    ),
    "neither families nor dresses": (
        dressing_files(dresses=None, marks=None), [BRIGHT],
        ["brightwater-notes: pack.yaml: families or dresses is required"],
    ),
    "families without styles": (
        dressing_files(families={"neutral": {"label": "N", "light": "a", "dark": "b"}}), [BRIGHT],
        ["brightwater-notes: pack.yaml: styles is required"],
    ),
    "a footer of two lines": (dressing_files(footer="One\nTwo"), [BRIGHT], ["brightwater-notes: footer: must be one line of text"]),
    "dresses a list": (dressing_files(dresses=["neutral"]), [BRIGHT], ["brightwater-notes: dresses: must name one built-in family"]),
    "defines the family it dresses": (
        dressing_files(
            families={"neutral": {"label": "N", "light": "n-light", "dark": "n-dark"}},
            styles={"n-light": LIGHT, "n-dark": DARK},
        ), [BRIGHT],
        ["brightwater-notes: family neutral: is the family the pack dresses; dress it or define it"],
    ),
    "two packs dress one family": (
        {**dressing_files(), **dressing_files(OTHER, name="harbour-lane")}, [BRIGHT, OTHER / "brightwater"],
        ["harbour-lane: dresses neutral, which brightwater-notes dresses too"],
    ),
    # Fonts (src/styles/faces.py): each problem one line naming the pack.
    "font missing": (pack_files(fonts=_display("missing.woff2")), [FERN], [FONT_PREFIX + "missing.woff2: not found"]),
    "font woff": (pack_files(fonts=_display("display.woff")), [FERN], [FONT_PREFIX + "display.woff: is not a WOFF2 file"]),
    "font suffix": (pack_files(fonts=_display("display.ttf")), [FERN], [FONT_PREFIX + "display.ttf: is not a WOFF2 file"]),
    "font too big": (pack_files(fonts=_display("huge.woff2")), [FERN], [FONT_PREFIX + "huge.woff2: is 129 KB, over the 128 KB limit"]),
    "font outside": (pack_files(fonts=_display("../secret.woff2")), [FERN], [FONT_PREFIX + "../secret.woff2: is outside the pack folder"]),
    "font names differ": (
        pack_files(fonts=_display(), display=BRAND_FONT, dark_display="Other, sans-serif"), [FERN],
        [FONT_PREFIX + "the light and dark styles start the stack with different names"],
    ),
    "font face key": (
        pack_files(fonts={"--font-display": {"file": "display.woff2", "style": "italic"}}), [FERN],
        [FONT_PREFIX + "must be a mapping of exactly file and weight"],
    ),
    "font token": (
        pack_files(fonts={"--font-serif": {"file": "display.woff2", "weight": 400}}), [FERN],
        ["fernhollow-studio: fonts: unknown token --font-serif; tokens: --font-display, --font-body, --font-mono"],
    ),
    "font weight word": (
        pack_files(fonts=_display(weight="bold")), [FERN],
        [FONT_PREFIX + "weight must be one from 1 to 1000 or \"<low> <high>\", got 'bold'"],
    ),
    "font weight order": (
        pack_files(fonts=_display(weight="600 400")), [FERN],
        [FONT_PREFIX + "weight must be one from 1 to 1000 or \"<low> <high>\", got '600 400'"],
    ),
    "two font problems": (
        pack_files(fonts={
            "--font-display": {"file": "missing.woff2", "weight": 700},
            "--font-mono": {"file": "display.woff", "weight": 400},
        }), [FERN],
        [FONT_PREFIX + "missing.woff2: not found",
         "fernhollow-studio: fonts.--font-mono: display.woff: is not a WOFF2 file"],
    ),
}  # fmt: skip


@pytest.mark.parametrize(("files", "folders", "lines"), FAILURES.values(), ids=FAILURES)
def test_a_broken_pack_fails_with_one_line_per_problem_naming_the_pack(
    files: Mapping[Path, Any], folders: list[Path], lines: list[str]
) -> None:
    with pytest.raises(StyleError) as caught:
        load_packs(FakeFiles(files), folders, BUILT_IN)

    assert str(caught.value).splitlines() == lines


# Marks (``load_marks``): each slot's file inlined.

MARKS = Path("/pack")
# Each bad mark: the marks mapping, the files in the pack and the message's start.
BAD_MARKS = {
    "unknown slot": ({"tertiary": "a.svg"}, {}, "marks: unknown slot tertiary"),
    "not svg": ({"primary": "a.svg"}, {"a.svg": b"<html>"}, "marks.primary: is not a SVG file"),
    "not png": ({"secondary": "a.png"}, {"a.png": b"GIF89a"}, "marks.secondary: is not a PNG"),
    "empty name": ({"primary": ""}, {}, "marks.primary: must name a file in the pack"),
    "not a mapping": (["a.svg"], {}, "marks must be a mapping of slot to file"),
    "light only": (
        {"emblem": {"light": "a.svg"}}, {"a.svg": SVG},
        "marks.emblem: must name one file, or exactly a light and a dark file",
    ),
    "missing dark file": (
        {"primary": {"light": "a.svg", "dark": "b.svg"}}, {"a.svg": SVG},
        "marks.primary.dark: b.svg: not found",
    ),
    "parent path": (
        {"primary": "../home/me/sign.png"}, {},
        "marks.primary: ../home/me/sign.png: is outside the pack folder",
    ),
    "absolute path": (
        {"primary": "/etc/sign.svg"}, {}, "marks.primary: /etc/sign.svg: is outside the pack folder",
    ),
}  # fmt: skip


def held(files: Mapping[str, bytes]) -> FakeFiles:
    return FakeFiles({MARKS / name: data for name, data in files.items()})


@pytest.mark.parametrize(
    ("marks", "files", "message"), BAD_MARKS.values(), ids=BAD_MARKS
)
def test_a_bad_mark_fails_naming_the_slot(marks, files, message: str) -> None:
    with pytest.raises(StyleError) as caught:
        load_marks(held(files), MARKS, marks)

    assert str(caught.value).startswith(message)


def test_both_slots_are_inlined_and_an_absent_mapping_gives_none() -> None:
    files = held({"a.svg": SVG, "b.png": PNG})

    uris = load_marks(files, MARKS, {"primary": "a.svg", "secondary": "b.png"})

    assert uris["primary"]["light"].startswith("data:image/svg+xml;base64,")
    assert uris["secondary"]["dark"].startswith("data:image/png;base64,")
    # One file serves both modes.
    assert uris["primary"]["light"] == uris["primary"]["dark"]
    assert load_marks(files, MARKS, None) == {}


def test_a_slot_may_name_a_light_and_a_dark_file() -> None:
    files = held({"a.svg": SVG, "b.svg": SVG_DARK, "e.png": PNG})

    uris = load_marks(
        files,
        MARKS,
        {"primary": {"light": "a.svg", "dark": "b.svg"}, "emblem": "e.png"},
    )

    assert uris["primary"]["light"] != uris["primary"]["dark"]
    assert uris["emblem"]["light"].startswith("data:image/png;base64,")
