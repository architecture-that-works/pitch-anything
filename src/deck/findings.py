"""What a deck check reports: one ``Finding`` per way a deck breaks its definition, worded
from one table of codes. Pure."""

from dataclasses import dataclass
from typing import Any, Literal

Code = Literal[
    "unknown-field",
    "missing-field",
    "bad-type",
    "bad-value",
    "unknown-key",
    "unknown-pattern",
    "unknown-use",
    "bad-count",
    "unknown-ref",
    "out-of-range",
    "over-budget",
    "too-long",
    "title-too-long",
    "unknown-station",
    "missing-lesson",
    "no-journey",
    "renamed-style",
]
_TEXTS: dict[Code, str] = {
    "unknown-field": "unknown field '{field}'",
    "missing-field": "'{field}' is required",
    "bad-type": "'{field}' must be {expected}",
    "bad-value": "'{field}' must be {expected}",
    "unknown-key": "unknown key {extra} in '{field}'",
    "unknown-pattern": "{extra}; known patterns: {expected}",
    "unknown-use": "unknown use {extra}; {expected}",
    "bad-count": "'{field}' must have {expected}",
    "unknown-ref": "{extra} in '{field}' is not in '{expected}'",
    "out-of-range": "'{field}' {expected}",
    "over-budget": "{extra} words; the budget is {expected}",
    "too-long": "'{field}' shows {extra} characters; at most {expected}",
    "title-too-long": "'{field}' has {extra} words; at most {expected}",
    "unknown-station": "unknown station {extra}; {expected}",
    "missing-lesson": "'{field}' needs a lesson for station {extra}",
    "no-journey": "{extra} needs 'journey' in meta",
    "renamed-style": "'{field}' {extra} was renamed; use {expected}",
}


@dataclass(frozen=True)
class Finding:
    """One way the deck breaks its definition. ``slide`` is 1-based; 0 is the deck or meta.
    ``field`` names a nested place by its path, items counted from 1: ``cards[2].title``."""

    slide: int
    field: str
    code: Code
    expected: str
    message: str


@dataclass(frozen=True)
class At:
    """Where a finding is: the slide number (0 for the deck and meta) and its label."""

    slide: int
    label: str

    def finding(
        self, field: str, code: Code, expected: str = "", extra: Any = None
    ) -> Finding:
        text = _TEXTS[code].format(field=field, expected=expected, extra=extra)
        return Finding(self.slide, field, code, expected, f"{self.label}: {text}")
