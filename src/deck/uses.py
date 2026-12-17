"""Resolving ``use:`` slides: a deck slide that names a library entry becomes that entry's slide
with each of its own other fields replacing the entry's field of the same name, whole (a list
or map is never merged item by item). Runs before the strict check, which then judges every
resolved slide as an ordinary one. Pure."""

import copy
import difflib
from collections.abc import Mapping
from typing import Any

from src.deck.check import check_deck
from src.deck.findings import At, Finding
from src.deck.library import NAME, Library
from src.deck.structure import SlideBase

KEY = "use"
_FORM = "a library entry as '<kind>/<variant>'"


def resolve_uses(deck: Any, library: Library) -> tuple[Any, list[Finding]]:
    """The deck with every ``use`` slide resolved, and a finding per ``use`` that names no
    entry. Findings keep the deck's own slide numbers; a deck or slide of the wrong shape is
    passed through for the strict check to report."""
    if not isinstance(deck, Mapping) or not isinstance(deck.get("slides"), list):
        return deck, []
    slides: list[Any] = []
    findings: list[Finding] = []
    for number, slide in enumerate(deck["slides"], 1):
        if not isinstance(slide, Mapping) or KEY not in slide:
            slides.append(slide)
            continue
        problem = _problem(slide[KEY], At(number, f"slide {number}"), library)
        if problem is not None:
            findings.append(problem)
            slides.append(slide)
            continue
        own = {key: value for key, value in slide.items() if key != KEY}
        slides.append({**copy.deepcopy(library[slide[KEY]].slide), **own})
    return {**deck, "slides": slides}, findings


def resolve_and_check(
    deck: Any, library: Library, layouts: Mapping[str, type[SlideBase]]
) -> tuple[Any, list[Finding]]:
    """The deck with its ``use`` slides resolved, and its findings: those of resolving, or
    else those of the strict check of the resolved deck."""
    deck, findings = resolve_uses(deck, library)
    return deck, findings or check_deck(deck, layouts)


def _problem(name: Any, at: At, library: Library) -> Finding | None:
    """What is wrong with the ``use`` value ``name``, or None when it names an entry."""
    parts = name.split("/") if isinstance(name, str) else []
    if len(parts) != 2 or not all(NAME.fullmatch(part) for part in parts):
        return at.finding(KEY, "bad-value", _FORM)
    if name in library:
        return None
    kind = parts[0]
    same_kind = sorted(entry for entry in library if entry.startswith(f"{kind}/"))
    if same_kind:
        known = f"known entries of '{kind}': {', '.join(same_kind)}"
    else:
        nearest = difflib.get_close_matches(name, sorted(library), n=3, cutoff=0)
        known = f"nearest entries: {', '.join(nearest)}"
    return at.finding(KEY, "unknown-use", known, repr(name))
