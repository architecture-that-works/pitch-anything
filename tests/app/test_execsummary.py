"""The execsummary layout (#51, ADR-004, ADR-008): the whole argument on one page carries its
own word budget of 90, names who decides as `decider` so a slide's common `owner` stays
metadata, and marks each proof's `signal` with a glyph and a word in its status token, never
colour alone. Checked on the built HTML text (ADR-012)."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from building import OUT, build_text, sections

from src.cli import main
from src.deck.layouts import load_layouts, models
from src.files import FileSystem

PROOFS = [
    {"label": "Why", "text": "It holds", "signal": "positive"},
    {"label": "Risk", "text": "It wobbles", "signal": "warning"},
    {"label": "Block", "text": "It stops", "signal": "danger"},
]


def _slide(**fields: Any) -> dict[str, Any]:
    return {
        "pattern": "execsummary",
        "title": "The governing thought",
        "proofs": PROOFS,
        "ask": "Approve the plan",
        **fields,
    }


def _build(slide: dict[str, Any]) -> tuple[str, str]:
    code, files = build_text(
        yaml.safe_dump({"meta": {"title": "T"}, "slides": [slide]})
    )
    assert code == 0
    page = files.writes[OUT]
    return sections(page)[0], page


def _check(
    tmp_path: Path, slide: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    source = tmp_path / "deck.yaml"
    deck = {"meta": {"title": "T"}, "slides": [slide]}
    source.write_text(yaml.safe_dump(deck), encoding="utf-8")
    code = main(["check", str(source)])
    return code, capsys.readouterr().out


def test_the_loaded_execsummary_layout_carries_a_word_budget_of_90() -> None:
    assert models(load_layouts(FileSystem()))["execsummary"].word_budget == 90


def test_a_slide_with_the_common_owner_and_a_decider_passes_and_shows_the_decider(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    slide = _slide(owner="Avery Content", decider="The review board")

    assert _check(tmp_path, slide, capsys) == (0, "")
    section, _ = _build({**slide, "status": "final"})
    assert "The review board" in section
    assert "Avery Content" not in section


def test_a_slide_over_90_words_reports_the_over_budget_finding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    slide = _slide(situation=" ".join(["word"] * 90))

    code, out = _check(tmp_path, slide, capsys)

    assert code == 1
    assert out.startswith("slide 1 (execsummary): ")
    assert out.endswith("; the budget is 90\n")


def test_each_proof_signal_shows_a_glyph_and_a_word_in_its_status_token() -> None:
    section, page = _build(_slide())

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
    section, _ = _build(_slide(proofs=[{"label": "A", "text": "a"}] * 2))

    assert "execsum-signal" not in section
