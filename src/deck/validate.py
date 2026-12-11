"""The strict deck check (ADR-006): every slide against the common fields plus its layout's.
``validate_deck`` is pure: it reads the mapping a loader returned and the layout models."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorDetails

from src.deck.structure import DeckMeta, SlideBase, describe

Code = Literal[
    "unknown-field",
    "missing-field",
    "bad-type",
    "bad-value",
    "unknown-key",
    "unknown-pattern",
]
_TOP = ("meta", "slides")
_TEXTS: dict[Code, str] = {
    "unknown-field": "unknown field '{field}'",
    "missing-field": "'{field}' is required",
    "bad-type": "'{field}' must be {expected}",
    "bad-value": "'{field}' must be {expected}",
    "unknown-key": "unknown key {extra} in '{field}'",
    "unknown-pattern": "{extra}; known patterns: {expected}",
}
_EMPTY: tuple[Any, ...] = (None, "", [])


@dataclass(frozen=True)
class Finding:
    """One way the deck breaks its definition. ``slide`` is 1-based; 0 is the deck or meta."""

    slide: int
    field: str
    code: Code
    expected: str
    message: str


@dataclass(frozen=True)
class _At:
    """Where a finding is: the slide number (0 for the deck and meta) and its label."""

    slide: int
    label: str

    def finding(
        self, field: str, code: Code, expected: str = "", extra: Any = None
    ) -> Finding:
        text = _TEXTS[code].format(field=field, expected=expected, extra=extra)
        return Finding(self.slide, field, code, expected, f"{self.label}: {text}")


_DECK = _At(0, "deck")


def validate_deck(deck: Any, patterns: Mapping[str, type[SlideBase]]) -> list[Finding]:
    """Every finding in ``deck``; an empty list means the deck follows its definition."""
    if not isinstance(deck, Mapping):
        return [_DECK.finding("deck", "bad-type", "map")]
    findings = [_DECK.finding(str(k), "unknown-field") for k in deck if k not in _TOP]
    findings += [
        _DECK.finding(k, "missing-field") for k in _TOP if deck.get(k) in _EMPTY
    ]
    meta = deck.get("meta")
    if meta not in _EMPTY and not isinstance(meta, Mapping):
        findings.append(_DECK.finding("meta", "bad-type", "map"))
    elif isinstance(meta, Mapping):
        findings += _check(DeckMeta, meta, _At(0, "meta"))
    slides = deck.get("slides")
    if slides not in _EMPTY and not isinstance(slides, list):
        findings.append(_DECK.finding("slides", "bad-type", "list"))
    elif isinstance(slides, list):
        for number, slide in enumerate(slides, 1):
            findings += _slide(slide, number, patterns)
    return findings


def _slide(
    slide: Any, number: int, patterns: Mapping[str, type[SlideBase]]
) -> list[Finding]:
    at = _At(number, f"slide {number}")
    if not isinstance(slide, Mapping):
        return [at.finding("slide", "bad-type", "map")]
    pattern = slide.get("pattern")
    if not isinstance(pattern, str) or pattern not in patterns:
        known = ", ".join(sorted(patterns))
        problem = (
            "'pattern' is required"
            if pattern is None
            else f"unknown pattern {pattern!r}"
        )
        return [at.finding("pattern", "unknown-pattern", known, problem)]
    return _check(patterns[pattern], slide, _At(number, f"{at.label} ({pattern})"))


def _check(model: type[BaseModel], data: Mapping[Any, Any], at: _At) -> list[Finding]:
    try:
        model.model_validate(data)
    except ValidationError as err:
        by_field: dict[str, list[ErrorDetails]] = {}
        for error in err.errors():
            by_field.setdefault(str(error["loc"][0]), []).append(error)
        # A union reports one error per branch; a branch of the wrong kind says nothing.
        return [
            _classify(
                model,
                field,
                [e for e in group if not e["type"].endswith("_type")] or group,
                at,
            )
            for field, group in by_field.items()
        ]
    return []


def _classify(
    model: type[BaseModel], field: str, group: list[ErrorDetails], at: _At
) -> Finding:
    error = group[0]
    info = model.model_fields.get(field)
    if info is None:
        return at.finding(field, "unknown-field")
    expected = describe(info.annotation)
    if info.is_required() and (error["type"] == "missing" or error["input"] in _EMPTY):
        return at.finding(field, "missing-field", expected)
    if all(e["type"] == "extra_forbidden" for e in group):
        keys = ", ".join(f"'{e['loc'][-1]}'" for e in group)
        return at.finding(field, "unknown-key", extra=keys)
    if len(group) == 1 and error["type"] == "literal_error":
        return at.finding(field, "bad-value", expected)
    return at.finding(field, "bad-type", expected)
