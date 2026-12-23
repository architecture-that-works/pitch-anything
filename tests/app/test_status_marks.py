"""Status marks (#33, ADR-008): the scorecard, options, decision and bricks layouts show a
measure's health (on track, at risk, off track), an option's mark, an adoption ring and the execsummary's proof signal in the style's status tokens (--positive,
--warning, --danger), always with a glyph and a word beside the colour, so the meaning never
rests on colour alone. Checked on the built HTML text (ADR-012)."""

import re
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections

pytestmark = pytest.mark.integration


def _page(slide: dict) -> tuple[str, str]:
    """The slide's section and the whole page."""
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    page = files.writes[OUT]
    return sections(page)[0], page


def _rule(page: str, selector: str) -> str:
    """The declarations of the first CSS rule whose selector list holds ``selector``."""
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", page):
        if selector in selectors:
            return body
    raise AssertionError(selector)


def test_a_scorecard_health_is_a_glyph_a_word_and_one_status_token() -> None:
    health = {
        "on-track": ("on track", "--positive"),
        "at-risk": ("at risk", "--warning"),
        "off-track": ("off track", "--danger"),
    }
    metrics = [
        {"name": "Up", "value": "1", "delta": "+1", "health": "on-track"},
        {"name": "Down", "value": "2", "direction": "down", "health": "at-risk"},
        {"name": "Late", "value": "3", "health": "off-track"},
        {"name": "Unsaid", "value": "4"},  # on track when left out
    ]
    section, page = _page({"pattern": "scorecard", "title": "T", "metrics": metrics})

    cards = section.split('<li class="scorecard-card"')[1:]
    glyph = '<i class="scorecard-glyph" aria-hidden="true">{}</i>'
    for card, state, arrow in zip(cards, [*health, "on-track"], "▲▼▲▲", strict=True):
        word, _ = health[state]
        assert f'data-health="{state}"' in card
        assert glyph.format(arrow) in card
        assert f'<span class="scorecard-health">{word}</span>' in card
    status = {"--positive", "--warning", "--danger"}
    for state, (_, token) in health.items():
        for selector in (
            f'.scorecard-card[data-health="{state}"]',
            f'.scorecard-card[data-health="{state}"] :is(',
        ):
            used = set(re.findall(r"var\((--[\w-]+)", _rule(page, selector)))
            assert used & status == {token}, (state, used)


def test_a_brick_shows_its_ring_word_beside_a_status_border_of_its_own_style() -> None:
    # adopt, trial, assess, hold: the prototype's mapping. Trial and assess are told apart by
    # their colour, their glyph and their word, never by colour alone.
    rings = {
        "adopt": ("✓", "Adopt", "solid", "--positive"),
        "trial": ("◐", "Trial", "dashed", "--accent"),
        "assess": ("?", "Assess", "dashed", "--warning"),
        "hold": ("⊘", "Hold", "dotted", "--danger"),
    }
    bricks = [{"name": f"Block {ring}", "ring": ring} for ring in rings]
    section, page = _page({"pattern": "bricks", "title": "T", "bricks": bricks})

    for ring, (glyph, word, line, token) in rings.items():
        assert f'<span aria-hidden="true">{glyph} </span>{word}</i>' in section
        assert f"border-left: 4px {line} var({token})" in _rule(page, f".ring-{ring}")
        assert f"var({token})" in _rule(page, f".ring-{ring} .brick-ring span")
    assert 'class="brick"' not in section  # every brick carries its ring


def test_an_option_mark_is_a_shape_and_a_word_in_its_status_colour() -> None:
    slide = {
        "pattern": "options",
        "title": "T",
        "options": [{"name": "A"}, {"name": "B"}],
        "criteria": ["C1", "C2"],
        "cells": [
            [{"mark": "positive"}, {"mark": "warning"}],
            [{"mark": "danger", "text": "slow"}, None],
        ],
        "trade_off": "T",
    }
    section, page = _page(slide)

    for mark in ("positive", "warning", "danger"):
        assert (
            f'options-{mark}" aria-hidden="true"></span><span class="options-word">{mark}</span>'
            in section
        )
        assert f"var(--{mark})" in _rule(page, f".options-{mark}")
    assert "danger</span> · slow" in section


def test_the_decision_outcomes_carry_a_glyph_and_a_word() -> None:
    slide = {"pattern": "decision", "ask": "A", "if_yes": "Good", "if_no": "Bad"}
    section, page = _page(slide)

    assert '<span aria-hidden="true">✓ </span>If yes</i>Good' in section
    assert '<span aria-hidden="true">✕ </span>If no</i>Bad' in section
    assert "var(--positive)" in _rule(page, ".decision-out.yes i span")
    assert "var(--danger)" in _rule(page, ".decision-out.no i span")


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


def test_each_proof_signal_shows_a_glyph_and_a_word_in_its_status_token() -> None:
    section, page = _page(execsummary())

    marks = {
        "positive": ("✓", "On track"),
        "warning": ("▲", "At risk"),
        "danger": ("✕", "Blocked"),
    }
    for signal, (glyph, word) in marks.items():
        assert (
            f'<p class="execsum-signal {signal}"><span aria-hidden="true">{glyph} '
            f"</span>{word}</p>"
        ) in section
        assert f".execsum-signal.{signal} span {{ color: var(--{signal}); }}" in page


def test_a_proof_without_a_signal_shows_no_mark() -> None:
    section, _ = _page(execsummary(proofs=[{"label": "A", "text": "a"}] * 2))

    assert "execsum-signal" not in section
