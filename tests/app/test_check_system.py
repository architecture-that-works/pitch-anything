"""The strict check on the real file system: an unreadable deck is one line. The verb outcomes
themselves (exit codes, a refused build writing nothing, the schema written to a file, a check
without settings) are proved once in test_pitch_verbs.py; why a deck cannot be read is a unit
row of test_check.py."""

from pathlib import Path

import pytest

from src.cli import main

pytestmark = pytest.mark.system


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")
