"""Loading the style registry: parse the YAML safely and check every style against the contract
and the contrast check. A bad style fails here, so the build and the tests share one check."""

import re
from pathlib import Path
from typing import Any

import yaml

from src.brand.contract import (
    COLOR,
    MODES,
    OPACITY,
    OPTIONAL_TOKENS,
    TOKENS,
    Family,
    Gradient,
    Reader,
    Style,
    StyleError,
    StyleRegistry,
)
from src.brand.contrast import check_contrast

STYLES_PATH = Path(__file__).parent / "styles.yaml"
_TOP_KEYS = ("default", "families", "styles")
_FAMILY_KEYS = ("label", *MODES)
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
# A font stack is inlined into CSS: nothing that could end the declaration or the block.
_FONT = re.compile(r"[^;{}<>\\]+")


def load_styles(reader: Reader, path: Path = STYLES_PATH) -> StyleRegistry:
    """The checked registry at ``path``, or StyleError naming what fails."""
    try:
        data = yaml.safe_load(reader.read_text(path))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as err:
        raise StyleError(f"{path.name}: cannot be loaded ({err})") from err
    _check_keys(data, _TOP_KEYS, "the style registry")
    styles = _mapping(data["styles"], "styles")
    registry = StyleRegistry(
        families=_families(_mapping(data["families"], "families"), styles),
        styles={name: _style(str(name), tokens) for name, tokens in styles.items()},
        default=data["default"],
    )
    if registry.default not in registry.styles:
        known = ", ".join(registry.names())
        raise StyleError(
            f"default {registry.default!r} is unknown; known styles: {known}"
        )
    for style in registry.styles.values():
        failures = check_contrast(style)
        if failures:
            raise StyleError(f"{style.name}: {'; '.join(map(str, failures))}")
    return registry


def _mapping(data: Any, where: str) -> dict[Any, Any]:
    if not isinstance(data, dict) or not data:
        raise StyleError(f"{where} must be a non-empty mapping")
    return data


def _check_keys(data: Any, keys: tuple[str, ...], where: str) -> None:
    if not isinstance(data, dict):
        raise StyleError(f"{where} must be a mapping")
    unknown = sorted(str(k) for k in data if k not in keys)
    if unknown:
        raise StyleError(f"{where}: unknown key {unknown[0]}")
    for key in keys:
        if data.get(key) in (None, ""):
            raise StyleError(f"{where}: {key} is required")


def _families(data: dict[Any, Any], styles: dict[Any, Any]) -> tuple[Family, ...]:
    owner: dict[str, str] = {}
    families = []
    for name, body in data.items():
        _check_keys(body, _FAMILY_KEYS, f"family {name}")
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
        if style not in owner:
            raise StyleError(f"{style}: is in no family")
    return tuple(families)


def _style(name: str, data: Any) -> Style:
    if not isinstance(data, dict):
        raise StyleError(f"{name}: must be a mapping of tokens")
    unknown = sorted(
        str(k) for k in data if k not in TOKENS and k not in OPTIONAL_TOKENS
    )
    if unknown:
        raise StyleError(f"{name}: token {unknown[0]} is not in the contract")
    for token, kind in TOKENS.items():
        if token not in data:
            raise StyleError(f"{name}: token {token} is missing")
        value = data[token]
        pattern = _HEX if kind == COLOR else _FONT
        if not isinstance(value, str) or not pattern.fullmatch(value.strip()):
            expected = "a #rrggbb colour" if kind == COLOR else "a font-family stack"
            raise StyleError(f"{name}: token {token} must be {expected}, got {value!r}")
    optional = {
        token: _optional(name, token, kind, data[token])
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
