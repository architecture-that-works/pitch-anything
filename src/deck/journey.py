"""The deck-wide journey check: every slide's ``station`` and every lesson of a ``journey``
slide names a station of ``meta.journey``. Pure; it runs once the deck passed the model check,
because a slide's model cannot know the stations of its deck."""

from collections.abc import Mapping, Sequence
from typing import Any

from src.deck.findings import At, Finding
from src.deck.structure import Journey

LAYOUT = "journey"
_NONE = "no journey in meta"


def check_journey(
    meta: Mapping[str, Any], slides: Sequence[Mapping[str, Any]]
) -> list[Finding]:
    """A finding per unknown station, per ``journey`` slide in a deck without a journey, per
    lesson that is not text and, on a mirrored close, per station without a lesson."""
    raw = meta.get("journey")
    journey = None if raw is None else Journey.model_validate(raw)
    known = _NONE if journey is None else "known stations: " + ", ".join(journey.names)
    names = [] if journey is None else journey.names
    findings: list[Finding] = []
    for number, slide in enumerate(slides, 1):
        at = At(number, f"slide {number} ({slide['pattern']})")
        station = slide.get("station")
        if station is not None and str(station) not in names:
            problem = repr(str(station))
            findings.append(at.finding("station", "unknown-station", known, problem))
        if slide["pattern"] == LAYOUT:
            findings += _lessons(slide, journey, at, known)
    return findings


def _lessons(
    slide: Mapping[str, Any], journey: Journey | None, at: At, known: str
) -> list[Finding]:
    if journey is None:
        return [at.finding("pattern", "no-journey", extra=f"the '{LAYOUT}' layout")]
    # YAML reads a bare year key as a number; a station name is text, so the keys are too.
    lessons = {str(key): value for key, value in (slide.get("lessons") or {}).items()}
    findings = [
        at.finding("lessons", "unknown-station", known, f"{key!r} in 'lessons'")
        for key in lessons
        if key not in journey.names
    ]
    findings += [
        at.finding(f"lessons.{key}", "bad-type", "string")
        for key, lesson in lessons.items()
        if isinstance(lesson, bool) or not isinstance(lesson, str | int | float | None)
    ]
    if slide.get("mirror"):
        findings += [
            at.finding("lessons", "missing-lesson", extra=repr(name))
            for name in journey.names
            if lessons.get(name) in (None, "")
        ]
    return findings
