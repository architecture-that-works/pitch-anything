"""The execsummary's proof signals on the built page: a glyph and a word in the status
token, and no mark without a signal."""

import pytest
from test_execsummary import _build, _slide

pytestmark = pytest.mark.integration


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
