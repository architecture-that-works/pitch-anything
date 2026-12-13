"""Status marks (#33, ADR-008): the scorecard, options, decision and bricks layouts show a
measure's health (on track, at risk, off track), an option's mark and an adoption ring in the style's status tokens (--positive,
--warning, --danger), always with a glyph and a word beside the colour, so the meaning never
rests on colour alone. Checked on the built HTML text (ADR-012)."""

import re

import yaml
from building import OUT, build_text, sections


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
    match = re.search(rf"[^{{}}]*{re.escape(selector)}[^{{}}]*\{{([^}}]*)\}}", page)
    assert match, selector
    return match[1]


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


def test_a_brick_shows_its_ring_as_a_glyph_and_a_word_in_the_ring_s_colour() -> None:
    rings = {
        "adopt": ("✓", "--positive"),
        "trial": ("◐", "--warning"),
        "hold": ("⊘", "--danger"),
    }
    bricks = [{"name": ring.title(), "ring": ring} for ring in rings]
    section, page = _page({"pattern": "bricks", "title": "T", "bricks": bricks})

    for ring, (glyph, token) in rings.items():
        assert f'<span aria-hidden="true">{glyph} </span>{ring}</i>' in section
        assert f"var({token})" in _rule(page, f".ring-{ring} .brick-ring span")
    assert 'class="brick"' not in section  # every brick here carries its ring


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
