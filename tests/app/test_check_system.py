"""The strict check on the real file system and in a process of its own: a retired style, an
unreadable deck, the schema written to a file, a check without settings, and the builds that
fail writing nothing."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from test_check import FIXTURES, LAYOUTS, LIBRARY, ROOT, TOO_LONG, _hook_entries

from src.cli import main
from src.deck.schema import build_deck_schema
from src.styles.retired import RETIRED_STYLES

pytestmark = pytest.mark.system


def test_a_check_runs_where_the_settings_cannot_be_read() -> None:
    """Only build, pptx and preflight read the settings (src/config.py): a broken one stops no
    check. Takes over a second: PORT comes from the environment, so the check runs in a process
    of its own."""
    run = subprocess.run(
        [sys.executable, "-m", "src.cli", "check", str(FIXTURES / "valid.yaml")],
        cwd=ROOT,
        env={**os.environ, "PORT": "not a number"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert (run.returncode, run.stdout, run.stderr) == (0, "", "")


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


def test_a_bignum_value_too_long_to_fit_fails_the_build_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.html"

    assert main(["build", str(TOO_LONG), "-o", str(out)]) == 1

    assert "slide 1 (bignum): 'value' shows 20" in capsys.readouterr().err
    assert not out.exists()


def test_check_reports_an_unreadable_deck(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "missing.yaml")]) == 1
    assert capsys.readouterr().out.startswith("missing.yaml: cannot be read")


def test_schema_writes_the_deck_schema_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "deck.schema.json"

    assert main(["schema", "-o", str(out)]) == 0

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert schema == build_deck_schema(LAYOUTS, LIBRARY)
    Draft202012Validator.check_schema(schema)


def test_an_unknown_use_fails_the_build_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.html"

    assert main(["build", str(FIXTURES / "unknown_use.yaml"), "-o", str(out)]) == 1
    assert capsys.readouterr().err == (
        f"unknown_use.yaml: slide 1: unknown use 'hook/nowhere'; known entries of "
        f"'hook': {_hook_entries()}\n"
    )
    assert not out.exists()
