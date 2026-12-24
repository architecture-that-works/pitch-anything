"""The strict check on the real file system: an unreadable deck is one line. The verb outcomes
themselves (exit codes, a refused build writing nothing, the schema written to a file, settings
that stop a check as they stop a build) are proved once in test_pitch_verbs.py; why a deck cannot be read is a unit
row of test_check.py. One deck whose poster is missing proves that ``pitch check`` and
``pitch build`` refuse it for the same reason, in the same words."""

from pathlib import Path

import pytest
import yaml
from building import example

from src.cli import main

pytestmark = pytest.mark.system


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("missing.yaml: cannot be read")


def test_check_and_build_refuse_a_deck_whose_poster_cannot_be_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_text(yaml.safe_dump(example("demo"), sort_keys=False), encoding="utf-8")
    line = (
        "deck.yaml: slide 1 (demo): 'poster' cannot be read (No such file or directory)"
    )

    assert main(["check", str(deck)]) == 1
    assert capsys.readouterr().out == line + "\n"

    assert main(["build", str(deck)]) == 1
    assert not (tmp_path / "build" / "deck.html").exists()
    assert line in capsys.readouterr().err
