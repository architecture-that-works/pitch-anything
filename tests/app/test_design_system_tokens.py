"""The atw styles take their values from the design system (ADR-001): every colour and backdrop
opacity an atw style sets equals the committed snapshot's resolved value, through the one mapping
beside it, and the snapshot is the design system version the mapping was written against."""

import copy
import json
import math
import re
from pathlib import Path

import pytest
import yaml

from src.styles.contract import COLOR, GRADIENT, OPACITY, OPTIONAL_TOKENS, TOKENS
from src.styles.registry import STYLES_PATH

pytestmark = pytest.mark.unit

DESIGN_SYSTEM = STYLES_PATH.parent / "design-system"
SNAPSHOT_PATH = DESIGN_SYSTEM / "tokens.json"
MAPPING_PATH = DESIGN_SYSTEM / "mapping.yaml"

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_RGBA = re.compile(
    r"rgba\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*([0-9.]+)\s*\)"
)
_REF = re.compile(r"\{([^{}]+)\}")
# The token kinds a design system value must back: a colour, a gradient (its stops are colours)
# or an opacity, never a font.
_MAPPED_KINDS = (COLOR, GRADIENT, OPACITY)


class DesignSystemError(ValueError):
    """A design system token that is unknown or does not resolve to a literal value."""


def snapshot() -> dict:
    return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))


def mapping() -> dict:
    return yaml.safe_load(MAPPING_PATH.read_text(encoding="utf-8"))


def registry() -> dict:
    return yaml.safe_load(STYLES_PATH.read_text(encoding="utf-8"))


def resolve(tokens: dict, name: str, mode: str) -> str | tuple[str, float]:
    """The literal value of a design system colour token in a theme: ``#RRGGBB``, or the colour
    and the opacity of an rgba value. References such as ``{navy-950}`` are followed."""
    by_name = {t["name"]: t["value"] for t in tokens["color"]["tokens"]}
    seen: list[str] = []
    current = name
    while True:
        if current in seen:
            raise DesignSystemError(f"{name}: reference loop {' -> '.join(seen)}")
        seen.append(current)
        if current not in by_name:
            where = (
                "is not a design system token"
                if current == name
                else "does not resolve"
            )
            raise DesignSystemError(f"{name}: {' -> '.join(seen)} {where}")
        value = by_name[current]
        if isinstance(value, dict):
            if mode not in value:
                raise DesignSystemError(f"{name}: no {mode} value")
            value = value[mode]
        if not isinstance(value, str):
            raise DesignSystemError(f"{name}: {value!r} is not a colour")
        value = value.strip()
        if ref := _REF.fullmatch(value):
            current = ref.group(1)
            continue
        if _HEX.fullmatch(value):
            return value.upper()
        if rgba := _RGBA.fullmatch(value):
            r, g, b, a = rgba.groups()
            return f"#{int(r):02X}{int(g):02X}{int(b):02X}", float(a)
        raise DesignSystemError(f"{name}: {value!r} is not a colour")


def _expected(tokens: dict, entry: dict, mode: str) -> str | float:
    value = resolve(tokens, entry["design_token"], mode)
    colour, alpha = value if isinstance(value, tuple) else (value, 1.0)
    if entry["part"] == "colour":
        if alpha != 1.0:
            raise DesignSystemError(f"{entry['design_token']}: is translucent")
        return colour
    return colour if entry["part"] == "rgb" else alpha


def _entries(mapped: dict, style: str) -> list[dict]:
    return [e for e in mapped["tokens"] if style in e.get("styles", mapped["styles"])]


def version_problems(tokens: dict, mapped: dict) -> list[str]:
    found = tokens.get("meta", {}).get("brandVersion")
    wanted = mapped["design_system_version"]
    if found == wanted:
        return []
    if found is None:
        return [
            f"the snapshot names no design system version; the mapping needs {wanted}"
        ]
    return [f"the snapshot is design system {found}; the mapping needs {wanted}"]


def drift(styles: dict, tokens: dict, mapped: dict) -> list[str]:
    """One line per mapped value the registry holds differently from the snapshot."""
    version = mapped["design_system_version"]
    lines = []
    for style, mode in mapped["styles"].items():
        values = styles["styles"][style]
        for entry in _entries(mapped, style):
            token, design = entry["token"], entry["design_token"]
            want = _expected(tokens, entry, mode)
            have = values.get(token)
            if isinstance(want, str):
                same = isinstance(have, str) and have.upper() == want
            else:
                same = isinstance(have, int | float) and math.isclose(have, want)
            if not same:
                shown = "not set" if have is None else have
                lines.append(
                    f"{style} {token} ← {design}: styles.yaml {shown}, "
                    f"design system {version} {want}"
                )
    return lines


def unmapped(styles: dict, mapped: dict) -> list[str]:
    """One line per colour or backdrop opacity an atw style sets with no mapping entry."""
    kinds = {**TOKENS, **OPTIONAL_TOKENS}
    lines = []
    for style in mapped["styles"]:
        covered = {e["token"] for e in _entries(mapped, style)}
        for token in styles["styles"][style]:
            if kinds.get(token) in _MAPPED_KINDS and token not in covered:
                lines.append(
                    f"{style} {token} has no design system token in the mapping"
                )
    return lines


def test_the_snapshot_is_the_design_system_version_the_mapping_names() -> None:
    assert version_problems(snapshot(), mapping()) == []


@pytest.mark.parametrize(
    ("meta", "message"),
    [
        ({}, "the snapshot names no design system version; the mapping needs 1.8.0"),
        (
            {"brandVersion": "1.5.0"},
            "the snapshot is design system 1.5.0; the mapping needs 1.8.0",
        ),
    ],
    ids=["missing", "older"],
)
def test_a_snapshot_of_another_version_fails(meta: dict, message: str) -> None:
    tokens = {**snapshot(), "meta": meta}

    assert version_problems(tokens, mapping()) == [message]


def test_every_mapped_atw_value_equals_the_design_system_snapshot() -> None:
    assert drift(registry(), snapshot(), mapping()) == []


@pytest.mark.parametrize(
    ("style", "token", "value", "message"),
    [
        (
            "atw-deep-water",
            "--surface",
            "#071528",
            (
                "atw-deep-water --surface ← surface-sunken: styles.yaml #071528, "
                "design system 1.8.0 #071529"
            ),
        ),
        (
            "atw-chart-room",
            "--glow-opacity",
            0.2,
            (
                "atw-chart-room --glow-opacity ← slide-glow: styles.yaml 0.2, "
                "design system 1.8.0 0.18"
            ),
        ),
    ],
    ids=["colour", "opacity"],
)
def test_a_value_changed_by_hand_fails_naming_both_values(
    style: str, token: str, value: object, message: str
) -> None:
    styles = registry()
    styles["styles"][style][token] = value

    assert drift(styles, snapshot(), mapping()) == [message]


def test_case_is_not_drift() -> None:
    styles = registry()
    styles["styles"]["atw-deep-water"]["--bg"] = "#0b1f3a"

    assert drift(styles, snapshot(), mapping()) == []


def test_every_colour_an_atw_style_sets_is_mapped() -> None:
    assert unmapped(registry(), mapping()) == []


def test_an_unmapped_colour_fails_naming_the_token() -> None:
    styles = registry()
    styles["styles"]["atw-chart-room"]["--title"] = "#0B1F3A"
    styles["styles"]["atw-deep-water"]["--card-opacity"] = 0.9
    styles["styles"]["atw-deep-water"]["--bg-gradient"] = {
        "stops": ["#123456", "#654321"],
        "angle": 90,
    }

    assert unmapped(styles, mapping()) == [
        "atw-deep-water --card-opacity has no design system token in the mapping",
        "atw-deep-water --bg-gradient has no design system token in the mapping",
        "atw-chart-room --title has no design system token in the mapping",
    ]


def test_scrim_accent_is_mapped_only_in_the_light_style() -> None:
    styles = registry()
    styles["styles"]["atw-deep-water"]["--scrim-accent"] = "#14B8A6"

    assert unmapped(styles, mapping()) == [
        "atw-deep-water --scrim-accent has no design system token in the mapping"
    ]


def test_references_resolve_to_a_literal_and_rgba_splits_colour_and_opacity() -> None:
    tokens = snapshot()

    assert resolve(tokens, "surface-sunken", "dark") == "#071529"
    assert resolve(tokens, "surface", "light") == "#FDFCF9"
    assert resolve(tokens, "slide-grid-line", "dark") == ("#78BEE6", 0.07)


def test_an_unknown_design_system_token_fails_naming_it() -> None:
    mapped = copy.deepcopy(mapping())
    mapped["tokens"][0]["design_token"] = "bg-deepest"

    with pytest.raises(
        DesignSystemError, match="bg-deepest: bg-deepest is not a design"
    ):
        drift(registry(), snapshot(), mapped)


def test_a_reference_that_does_not_resolve_fails_naming_the_token() -> None:
    tokens = copy.deepcopy(snapshot())
    for token in tokens["color"]["tokens"]:
        if token["name"] == "bg":
            token["value"]["dark"] = "{navy-990}"

    with pytest.raises(DesignSystemError, match="bg: bg -> navy-990 does not resolve"):
        resolve(tokens, "bg", "dark")


def test_only_the_atw_family_is_taken_from_the_design_system() -> None:
    atw = registry()["families"]["atw"]

    assert mapping()["styles"] == {atw["dark"]: "dark", atw["light"]: "light"}


def test_nothing_in_src_reads_the_design_system_folder() -> None:
    # ADR-001: the snapshot is an offline test fixture, never read at build or run time.
    sources = Path(STYLES_PATH.parents[1]).rglob("*.py")

    assert [
        p for p in sources if "design-system" in p.read_text(encoding="utf-8")
    ] == []
