"""The strict check on the real file system: a retired style and an unreadable deck. The verb
outcomes themselves (exit codes, a refused build writing nothing, the schema written to a file,
a check without settings) are proved once in test_pitch_verbs.py."""

from pathlib import Path

import pytest

from src.cli import main
from src.styles.retired import RETIRED_STYLES

pytestmark = pytest.mark.system


def test_check_fails_a_deck_naming_a_retired_style(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (old, new), *_ = RETIRED_STYLES.items()
    deck = tmp_path / "deck.yaml"
    deck.write_text(
        f"meta:\n  title: T\n  style: {old}\nslides:\n  - pattern: cover\n    title: A\n"
    )

    assert main(["check", str(deck)]) == 1
    assert capsys.readouterr().out == f"meta: 'style' {old} was renamed; use {new}\n"


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")
