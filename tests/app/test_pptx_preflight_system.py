"""The preflight on real files: a missing file exits 1. The exit code from the severity table and
the file left unchanged are proved in test_pitch_verbs.py."""

from pathlib import Path

import pytest

from src.cli import main
from src.config import Settings
from src.files import FileSystem

pytestmark = pytest.mark.system


def test_a_missing_file_exits_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    path = str(tmp_path / "gone.pptx")
    assert main(["preflight", path], FileSystem(), Settings()) == 1
    printed = capsys.readouterr()
    assert "no such file" in printed.err
    assert printed.out == ""
