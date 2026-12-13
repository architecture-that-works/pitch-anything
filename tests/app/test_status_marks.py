"""Status marks (#33, ADR-008): the scorecard, options, decision and bricks layouts show on
track and off track, a rating and an adoption ring in the style's status tokens (--positive,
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


def test_a_scorecard_measure_says_on_or_off_track_beside_its_coloured_arrow() -> None:
    metrics = [
        {"name": "Up", "value": "1", "delta": "+1"},
        {"name": "Down", "value": "2", "direction": "down", "good": False},
    ]
    section, page = _page({"pattern": "scorecard", "title": "T", "metrics": metrics})

    on, off = section.split('<li class="scorecard-card')[1:]
    assert "▲" in on and "on track" in on and "good" in on
    assert "▼" in off and "off track" in off and "bad" in off
    assert "var(--positive)" in _rule(page, ".scorecard-delta.good i")
    assert "var(--danger)" in _rule(page, ".scorecard-delta.bad i")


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


def test_an_option_rating_is_a_mark_and_a_word() -> None:
    slide = {
        "pattern": "options",
        "title": "T",
        "options": [{"name": "A"}, {"name": "B"}],
        "criteria": ["C1", "C2"],
        "cells": [
            [{"rating": "good"}, {"rating": "fair"}],
            [{"rating": "poor", "text": "slow"}, None],
        ],
        "trade_off": "T",
    }
    section, page = _page(slide)

    for rating, token in (
        ("good", "--positive"),
        ("fair", "--warning"),
        ("poor", "--danger"),
    ):
        assert (
            f'options-{rating}" aria-hidden="true"></span><span class="options-rating">{rating}</span>'
            in section
        )
        assert f"var({token})" in _rule(page, f".options-{rating}")
    assert "poor</span> · slow" in section


def test_the_decision_outcomes_carry_a_glyph_and_a_word() -> None:
    slide = {"pattern": "decision", "ask": "A", "if_yes": "Good", "if_no": "Bad"}
    section, page = _page(slide)

    assert '<span aria-hidden="true">✓ </span>If yes</i>Good' in section
    assert '<span aria-hidden="true">✕ </span>If no</i>Bad' in section
    assert "var(--positive)" in _rule(page, ".decision-out.yes i span")
    assert "var(--danger)" in _rule(page, ".decision-out.no i span")
