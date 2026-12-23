"""Status marks (#33, ADR-008): the scorecard, options, decision and bricks layouts show a
measure's health (on track, at risk, off track), an option's mark, an adoption ring and the
execsummary's proof signal in the style's status tokens (--positive, --warning, --danger),
always with a glyph and a word beside the colour, so the meaning never rests on colour alone.
One deck of every marked slide is built once and read as HTML text (ADR-012)."""

import re
from dataclasses import dataclass
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections

pytestmark = pytest.mark.integration

PROOFS = [
    {"label": "Why", "text": "It holds", "signal": "positive"},
    {"label": "Risk", "text": "It wobbles", "signal": "warning"},
    {"label": "Block", "text": "It stops", "signal": "danger"},
]


def execsummary(**fields: Any) -> dict[str, Any]:
    """An execsummary slide of three signalled proofs, with ``fields`` added."""
    return {
        "pattern": "execsummary",
        "title": "The governing thought",
        "proofs": PROOFS,
        "ask": "Approve the plan",
        **fields,
    }


SLIDES = [
    {
        "pattern": "scorecard",
        "title": "T",
        "metrics": [
            {"name": "Up", "value": "1", "delta": "+1", "health": "on-track"},
            {"name": "Down", "value": "2", "direction": "down", "health": "at-risk"},
            {"name": "Late", "value": "3", "health": "off-track"},
            {"name": "Unsaid", "value": "4"},  # on track when left out
        ],
    },
    {
        "pattern": "bricks",
        "title": "T",
        "bricks": [
            {"name": f"Block {r}", "ring": r}
            for r in ("adopt", "trial", "assess", "hold")
        ],
    },
    {
        "pattern": "options",
        "title": "T",
        "options": [{"name": "A"}, {"name": "B"}],
        "criteria": ["C1", "C2"],
        "cells": [
            [{"mark": "positive"}, {"mark": "warning"}],
            [{"mark": "danger", "text": "slow"}, None],
        ],
        "trade_off": "T",
    },
    {"pattern": "decision", "ask": "A", "if_yes": "Good", "if_no": "Bad"},
    execsummary(),
    execsummary(proofs=[{"label": "A", "text": "a"}] * 2),
]
# The colour tokens a mark may take: a rule names exactly the one of its meaning.
MARK_TOKENS = {"--positive", "--warning", "--danger", "--accent"}


Rules = list[tuple[str, str]]


@pytest.fixture(scope="module")
def built() -> tuple[list[str], str, Rules]:
    """The slides, the page and its CSS rules: each selector list and its declarations."""
    code, files = build_text(yaml.safe_dump({"meta": {"title": "T"}, "slides": SLIDES}))
    assert code == 0
    page = files.writes[OUT]
    return sections(page), page, re.findall(r"([^{}]+)\{([^{}]*)\}", page)


def _rule(rules: Rules, selector: str) -> str:
    """The declarations of the first CSS rule whose selector list holds ``selector``."""
    for selectors, body in rules:
        if selector in selectors:
            return body
    raise AssertionError(selector)


@dataclass(frozen=True)
class Marked:
    """What one slide shows: text in its section, text in the page's CSS, the one token each
    rule colours its mark in, and what the section never holds."""

    slide: int
    shown: tuple[str, ...] = ()
    styled: tuple[str, ...] = ()
    rules: tuple[tuple[str, str], ...] = ()
    absent: tuple[str, ...] = ()


def _health(arrow: str, word: str, delta: str = "") -> str:
    """A metric's glyph and its health word, its delta between them."""
    return f'aria-hidden="true">{arrow}</i> {delta}<span class="scorecard-health">{word}</span>'


def _signal(signal: str, glyph: str, word: str) -> str:
    return (
        f'<p class="execsum-signal {signal}"><span aria-hidden="true">{glyph} '
        f"</span>{word}</p>"
    )


def _ring(ring: str, glyph: str, word: str) -> str:
    return f'<span aria-hidden="true">{glyph} </span>{word}</i>'


def _option(mark: str) -> str:
    return f'options-{mark}" aria-hidden="true"></span><span class="options-word">{mark}</span>'


HEALTH = {"on-track": "--positive", "at-risk": "--warning", "off-track": "--danger"}
RINGS = {
    "adopt": "--positive",
    "trial": "--accent",
    "assess": "--warning",
    "hold": "--danger",
}
MARKS = {
    "a scorecard health": Marked(
        0,
        shown=(
            # The fourth metric sets no health: on track, as the first.
            *['data-health="on-track"'] * 2, 'data-health="at-risk"', 'data-health="off-track"',
            _health("▲", "on track", "+1 · "), _health("▼", "at risk"),
            _health("▲", "off track"), _health("▲", "on track"),
        ),
        rules=tuple(
            (f'.scorecard-card[data-health="{state}"]{tail}', token)
            for state, token in HEALTH.items()
            for tail in ("", " :is(")
        ),
    ),
    "a brick's ring, trial and assess told apart by glyph and word": Marked(
        1,
        shown=(
            _ring("adopt", "✓", "Adopt"), _ring("trial", "◐", "Trial"),
            _ring("assess", "?", "Assess"), _ring("hold", "⊘", "Hold"),
        ),
        styled=(
            "border-left: 4px solid var(--positive)", "border-left: 4px dashed var(--accent)",
            "border-left: 4px dashed var(--warning)", "border-left: 4px dotted var(--danger)",
        ),
        rules=tuple(
            (selector, token)
            for ring, token in RINGS.items()
            for selector in (f".ring-{ring}", f".ring-{ring} .brick-ring span")
        ),
        absent=('class="brick"',),
    ),
    "an option's mark": Marked(
        2,
        shown=(*(_option(m) for m in ("positive", "warning", "danger")), "danger</span> · slow"),
        rules=tuple((f".options-{m}", f"--{m}") for m in ("positive", "warning", "danger")),
    ),
    "a decision's outcomes": Marked(
        3,
        shown=(
            '<span aria-hidden="true">✓ </span>If yes</i>Good',
            '<span aria-hidden="true">✕ </span>If no</i>Bad',
        ),
        rules=((".decision-out.yes i span", "--positive"), (".decision-out.no i span", "--danger")),
    ),
    "a proof's signal": Marked(
        4,
        shown=(
            _signal("positive", "✓", "On track"), _signal("warning", "▲", "At risk"),
            _signal("danger", "✕", "Blocked"),
        ),
        rules=tuple((f".execsum-signal.{s} span", f"--{s}") for s in ("positive", "warning", "danger")),
    ),
    "a proof without a signal": Marked(5, absent=("execsum-signal",)),
}  # fmt: skip


@pytest.mark.parametrize("case", MARKS.values(), ids=MARKS)
def test_a_status_mark_is_a_glyph_and_a_word_beside_one_status_token(
    case: Marked, built: tuple[list[str], str, Rules]
) -> None:
    slides, page, rules = built
    section = slides[case.slide]

    for text in case.shown:  # a text given twice is shown twice
        assert section.count(text) >= case.shown.count(text), text
    for text in case.absent:
        assert text not in section, text
    for text in case.styled:
        assert text in page, text
    for selector, token in case.rules:
        used = set(re.findall(r"var\((--[\w-]+)", _rule(rules, selector)))
        assert used & MARK_TOKENS == {token}, (selector, used)
