"""Loading the style registry: parse the YAML safely and check every style against the contract
and the contrast check. A bad style fails here, so the build and the tests share one check."""

import re
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

import yaml

from src.styles.contract import (
    COLOR,
    FONT_METRICS,
    MODES,
    OFFICE_FONT,
    OPACITY,
    OPTIONAL_TOKENS,
    TOKENS,
    Family,
    Gradient,
    Style,
    StyleError,
    StyleRegistry,
)
from src.styles.contrast import check_contrast
from src.styles.faces import FontLoader, PackReader, TextReader, load_fonts

STYLES_PATH = Path(__file__).parent / "styles.yaml"
_TOP_KEYS = ("default", "families", "styles")
# Optional: the plain family, which travels beside a brand pack's families (src/styles/packs.py).
_PLAIN = "plain"
_FAMILY_KEYS = ("label", *MODES)
_FAMILY_OPTIONAL = ("fonts",)
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
# A font stack is inlined into CSS: nothing that could end the declaration or the block.
_FONT = re.compile(r"[^;{}<>\\]+")


def load_styles(reader: PackReader, path: Path = STYLES_PATH) -> StyleRegistry:
    """The checked registry at ``path``, or StyleError naming what fails. A family's font
    files are read beside it. Its optional ``plain`` key names the family that travels beside
    a brand pack's families."""
    data = read_yaml(reader, path)
    plain = data.pop(_PLAIN, None) if isinstance(data, dict) else None
    _check_keys(data, _TOP_KEYS, "the style registry")
    registry = parse_registry(
        data["families"],
        data["styles"],
        partial(load_fonts, reader, path.parent),
        data["default"],
    )
    if plain is not None and plain not in {f.name for f in registry.families}:
        known = ", ".join(f.name for f in registry.families)
        raise StyleError(f"plain {plain!r} is not a family; families: {known}")
    return replace(registry, plain=plain)


def read_yaml(reader: TextReader, path: Path) -> Any:
    """The YAML at ``path``, parsed safely, or StyleError naming the file."""
    try:
        return yaml.safe_load(reader.read_text(path))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as err:
        raise StyleError(f"{path.name}: cannot be loaded ({err})") from err


def parse_registry(
    families: Any,
    styles: Any,
    fonts: FontLoader,
    default: str | None = None,
    by_variant: bool = False,
) -> StyleRegistry:
    """The checked registry of ``families`` and ``styles`` in the shape of styles.yaml, the
    one check every style passes, each family's ``fonts`` read by ``fonts``. It starts in
    ``default``, or the first family's light style. A finding names the style, or with
    ``by_variant`` its ``<family>/<variant>`` as a brand pack's findings do; every contrast
    failure and every font problem is one line."""
    families = _mapping(families, "families")
    styles = _mapping(styles, "styles")
    checked = _families(families, styles)
    label = {
        getattr(f, mode): f"{f.name}/{mode}" if by_variant else getattr(f, mode)
        for f in checked
        for mode in MODES
    }
    registry = StyleRegistry(
        families=checked,
        styles={
            str(name): _style(str(name), tokens, label[name])
            for name, tokens in styles.items()
        },
        default=default or checked[0].light,
    )
    if registry.default not in registry.styles:
        known = ", ".join(registry.names())
        raise StyleError(
            f"default {registry.default!r} is unknown; known styles: {known}"
        )
    lines = [
        f"{label[style.name]}: {failure}"
        for style in registry.styles.values()
        for failure in check_contrast(style)
    ]
    with_fonts = []
    for family in checked:
        light, dark = registry.get(family.light), registry.get(family.dark)
        faces, problems = fonts(families[family.name].get("fonts"), light, dark)
        lines += problems
        with_fonts.append(replace(family, fonts=faces))
    if lines:
        raise StyleError("\n".join(lines))
    return replace(registry, families=tuple(with_fonts))


def _mapping(data: Any, where: str) -> dict[Any, Any]:
    if not isinstance(data, dict) or not data:
        raise StyleError(f"{where} must be a non-empty mapping")
    return data


def _check_keys(
    data: Any, keys: tuple[str, ...], where: str, optional: tuple[str, ...] = ()
) -> None:
    if not isinstance(data, dict):
        raise StyleError(f"{where} must be a mapping")
    unknown = sorted(str(k) for k in data if k not in keys and k not in optional)
    if unknown:
        raise StyleError(f"{where}: unknown key {unknown[0]}")
    for key in keys:
        if data.get(key) in (None, ""):
            raise StyleError(f"{where}: {key} is required")


def _families(data: dict[Any, Any], styles: dict[Any, Any]) -> tuple[Family, ...]:
    owner: dict[str, str] = {}
    families = []
    for name, body in data.items():
        _check_name(name, "family")
        for mode in MODES:
            if isinstance(body, dict) and body.get(mode) in (None, ""):
                raise StyleError(f"{name}/{mode}: missing variant")
        _check_keys(body, _FAMILY_KEYS, f"family {name}", _FAMILY_OPTIONAL)
        for mode in MODES:
            style = body[mode]
            if not isinstance(style, str) or style not in styles:
                raise StyleError(
                    f"family {name}: {mode} style {style!r} is not defined"
                )
            if style in owner:
                raise StyleError(
                    f"{style}: is in two families ({owner[style]} and {name})"
                )
            owner[style] = str(name)
        families.append(
            Family(str(name), str(body["label"]), body["light"], body["dark"])
        )
    for style in styles:
        _check_name(style, "style")
        if style not in owner:
            raise StyleError(f"{style}: is in no family")
    return tuple(families)


def _check_name(name: Any, kind: str) -> None:
    # A name becomes a CSS selector and an HTML attribute value, so it is kept plain.
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise StyleError(
            f"{kind} {name!r}: a name is lowercase letters, digits and hyphens"
        )


def _style(name: str, data: Any, label: str) -> Style:
    """The style ``name``; every finding is prefixed with ``label``."""
    if not isinstance(data, dict):
        raise StyleError(f"{label}: must be a mapping of tokens")
    unknown = sorted(
        str(k) for k in data if k not in TOKENS and k not in OPTIONAL_TOKENS
    )
    if unknown:
        raise StyleError(f"{label}: token {unknown[0]} is not in the contract")
    for token, kind in TOKENS.items():
        if token not in data:
            raise StyleError(f"{label}: token {token} is missing")
        value = data[token]
        pattern = _HEX if kind == COLOR else _FONT
        if not isinstance(value, str) or not pattern.fullmatch(value.strip()):
            expected = "a #rrggbb colour" if kind == COLOR else "a font-family stack"
            raise StyleError(
                f"{label}: token {token} must be {expected}, got {value!r}"
            )
    optional = {
        token: _optional(label, token, kind, data[token])
        for token, kind in OPTIONAL_TOKENS.items()
        if token in data
    }
    return Style(name, {token: data[token].strip() for token in TOKENS}, optional)


def _optional(name: str, token: str, kind: str, value: Any) -> str | float | Gradient:
    """An optional token's value, checked strictly by its kind (ADR-006)."""
    where = f"{name}: token {token}"
    if kind == COLOR:
        return _colour(value, where)
    if kind == OPACITY:
        return _number(value, 1, f"{where} must be a number from 0 to 1, got {value!r}")
    if kind == OFFICE_FONT:
        if not isinstance(value, str) or value.strip() not in FONT_METRICS:
            known = ", ".join(FONT_METRICS)
            raise StyleError(f"{where} must be one of {known}, got {value!r}")
        return value.strip()
    if not isinstance(value, dict) or set(value) != {"stops", "angle"}:
        raise StyleError(f"{where} must be a mapping of exactly stops and angle")
    stops = value["stops"]
    if not isinstance(stops, list) or len(stops) < 2:
        raise StyleError(f"{where}: stops must be a list of two or more colours")
    angle = value["angle"]
    message = f"{where}: angle must be a number from 0 to 360, got {angle!r}"
    return Gradient(
        tuple(_colour(stop, f"{where}: stop") for stop in stops),
        _number(angle, 360, message),
    )


def _colour(value: Any, where: str) -> str:
    if not isinstance(value, str) or not _HEX.fullmatch(value.strip()):
        raise StyleError(f"{where} must be a #rrggbb colour, got {value!r}")
    return value.strip()


def _number(value: Any, high: float, message: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StyleError(message)
    if not 0 <= value <= high:
        raise StyleError(message)
    return float(value)
